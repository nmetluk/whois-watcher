"""Real HTTP/subapp/DomainService/WhoisFacade contract, mocked repositories only."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import get_args
from unittest.mock import create_autospec

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from arq import ArqRedis
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.webapp import api
from src.bot.webapp.dependencies import WEBAPP_ARQ_REDIS, WEBAPP_USER
from src.config.limits import Limits
from src.config.settings import Settings
from src.db.models import User, UserDomain, WhoisCache
from src.db.repositories import DomainRepository, WhoisCacheRepository
from src.db.repositories.whois_intents import WhoisIntentRepository
from src.services.results import AddStatus
from src.utils.domains import registrable_domain
from tests.webapp_helpers import admitted_limiter


@pytest.fixture
def repositories(monkeypatch: pytest.MonkeyPatch):
    domain = create_autospec(DomainRepository, instance=True)
    domain.count_by_user.return_value = 0
    domain.get_for_user.return_value = None
    domain.add_created.side_effect = lambda uid, name: UserDomain(id=1, user_id=uid, domain=name)
    domain.bulk_existing_for_user.side_effect = lambda uid, names: {
        name for name in names if domain.get_for_user.return_value is not None
    }
    domain.bulk_add_created.side_effect = lambda uid, names: [
        UserDomain(id=i + 1, user_id=uid, domain=name, registrable_domain=registrable_domain(name))
        for i, name in enumerate(names)
    ]
    cache = create_autospec(WhoisCacheRepository, instance=True)
    cache.get.return_value = None
    cache.warm_targets.return_value = set()
    queue = create_autospec(ArqRedis, instance=True)

    @asynccontextmanager
    async def session() -> AsyncIterator[AsyncSession]:
        yield create_autospec(AsyncSession, instance=True)

    monkeypatch.setattr(api, "get_session", session)
    monkeypatch.setattr(api, "get_whois_mutation_session", session)
    intents = create_autospec(WhoisIntentRepository, instance=True)
    monkeypatch.setattr(
        api, "WhoisIntentRepository", create_autospec(WhoisIntentRepository, return_value=intents)
    )
    monkeypatch.setattr(
        api, "DomainRepository", create_autospec(DomainRepository, return_value=domain)
    )
    monkeypatch.setattr(
        api, "WhoisCacheRepository", create_autospec(WhoisCacheRepository, return_value=cache)
    )
    monkeypatch.setattr(api, "audit", create_autospec(api.audit))
    monkeypatch.setattr(api, "get_limits", lambda: Limits(max_domains_per_user=10))
    return domain, cache, queue


@asynccontextmanager
async def client_for(queue: ArqRedis | None) -> AsyncIterator[TestClient]:
    @web.middleware
    async def test_user(request, handler):
        request[WEBAPP_USER] = User(id=17, notify_days=[30, 7, 1])
        return await handler(request)

    root = web.Application()
    if queue is not None:
        root[WEBAPP_ARQ_REDIS] = queue
    sub = web.Application(middlewares=[test_user])
    sub.add_routes(api.routes)
    root.add_subapp("/api/webapp", sub)
    async with TestClient(TestServer(root)) as client:
        yield client


@pytest.mark.parametrize(
    "name,normalized,parent",
    [
        ("EXAMPLE.COM", "example.com", "example.com"),
        ("пример.рф", "xn--e1afmkfd.xn--p1ai", "xn--e1afmkfd.xn--p1ai"),
        ("www.example.com", "www.example.com", "example.com"),
    ],
)
async def test_cold_add_persists_normalized_domain_and_queues_parent(
    repositories, name, normalized, parent
):
    domain, cache, queue = repositories
    async with client_for(queue) as client:
        response = await client.post("/api/webapp/add", json={"domain": name})
        assert response.status == 201
        assert await response.json() == {
            "ok": True,
            "status": "added_pending",
            "domain": normalized,
        }
    domain.add_created.assert_awaited_once_with(17, normalized)
    cache.upsert.assert_awaited_once_with(parent)
    queue.enqueue_job.assert_not_awaited()
    staged = api.WhoisIntentRepository.return_value.stage_created.await_args
    assert staged.args[0].domain == normalized and staged.args[1] == "webapp_add"


async def test_cached_add_is_successful_without_unnecessary_lookup(repositories):
    domain, cache, queue = repositories
    cache.get.return_value = WhoisCache(
        domain="example.com", expires_at=datetime(2030, 1, 1, tzinfo=UTC)
    )
    async with client_for(queue) as client:
        response = await client.post("/api/webapp/add", json={"domain": "example.com"})
        assert response.status == 201
        assert (await response.json())["status"] == "added"
    domain.add_created.assert_awaited_once()
    queue.enqueue_job.assert_not_awaited()


@pytest.mark.parametrize("count", [0, 10, 11])
async def test_duplicate_is_idempotent_success_even_at_limit(repositories, count):
    domain, _, queue = repositories
    domain.count_by_user.return_value = count
    domain.get_for_user.return_value = UserDomain(domain="example.com")
    async with client_for(queue) as client:
        response = await client.post("/api/webapp/add", json={"domain": "example.com"})
        assert response.status == 200
        assert (await response.json())["status"] == "already_tracked"
    domain.add_created.assert_not_awaited()
    domain.count_by_user.assert_not_awaited()
    queue.enqueue_job.assert_not_awaited()


@pytest.mark.parametrize(
    "body", [{"domain": 123}, {"domain": ""}, {"domain": "..invalid.."}, [], None]
)
async def test_invalid_input_never_writes_or_queues(repositories, body):
    domain, _, queue = repositories
    async with client_for(queue) as client:
        response = await client.post("/api/webapp/add", json=body)
        assert response.status == 400
        assert (await response.json())["error"] == "invalid_domain"
    domain.add_created.assert_not_awaited()
    queue.enqueue_job.assert_not_awaited()


async def test_limit_has_distinct_error_without_insert(repositories):
    domain, _, queue = repositories
    domain.count_by_user.return_value = 10
    async with client_for(queue) as client:
        response = await client.post("/api/webapp/add", json={"domain": "example.com"})
        assert response.status == 409
        assert await response.json() == {"error": "limit_reached"}
    domain.add_created.assert_not_awaited()


@pytest.mark.parametrize(
    "path,body", [("/add", {"domain": "example.com"}), ("/import", {"text": "example.com"})]
)
async def test_unavailable_queue_returns_503_before_any_write(repositories, path, body):
    domain, cache, _ = repositories
    async with client_for(None) as client:
        response = await client.post("/api/webapp" + path, json=body)
        assert response.status == 503
        assert await response.json() == {"error": "queue_unavailable"}
    domain.add_created.assert_not_awaited()
    cache.upsert.assert_not_awaited()


async def test_import_counts_added_pending_as_success(repositories):
    domain, _, queue = repositories
    async with client_for(queue) as client:
        response = await client.post(
            "/api/webapp/import", json={"text": "example.com\nexample.net"}
        )
        assert response.status == 200
        result = await response.json()
        assert result["imported"] == 2
        assert result["errors"] == []
    domain.bulk_add_created.assert_awaited_once_with(17, ["example.com", "example.net"])
    api.WhoisIntentRepository.return_value.stage_tracked_many.assert_awaited_once()
    queue.enqueue_job.assert_not_awaited()


async def test_production_auth_still_rejects_unsigned_add(repositories):
    domain, _, queue = repositories
    root = web.Application()
    root[WEBAPP_ARQ_REDIS] = queue
    api.setup_webapp_on_main(root, rate_limiter=admitted_limiter(), settings=Settings())
    async with TestClient(TestServer(root)) as client:
        response = await client.post("/api/webapp/add", json={"domain": "example.com"})
        assert response.status == 401
    domain.add_created.assert_not_awaited()


def test_every_service_status_is_classified_explicitly():
    assert set(get_args(AddStatus)) == api._ADD_SUCCESS_STATUSES | {
        "invalid_domain",
        "limit_reached",
    }


async def test_bot_startup_shares_existing_queue_with_webapp(monkeypatch: pytest.MonkeyPatch):
    from aiogram import Bot, Dispatcher
    from redis.asyncio import Redis

    from src.bot import webhook

    queue = create_autospec(ArqRedis, instance=True)
    monkeypatch.setattr(
        webhook, "create_pool", create_autospec(webhook.create_pool, return_value=queue)
    )
    monkeypatch.setattr(webhook, "_try_send_info", create_autospec(webhook._try_send_info))
    bot = Bot("123456:synthetic-lifecycle-test-token")
    monkeypatch.setattr(bot, "set_webhook", create_autospec(bot.set_webhook))
    monkeypatch.setattr(bot, "set_my_commands", create_autospec(bot.set_my_commands))
    dp = Dispatcher()
    app = webhook.create_app(
        rate_limiter=admitted_limiter(),
        bot=bot,
        dp=dp,
        settings=Settings(),
        redis=create_autospec(Redis, instance=True),
    )
    try:
        await app.on_startup[-1](app)
        assert app[WEBAPP_ARQ_REDIS] is queue
        assert dp["arq_redis"] is queue
    finally:
        await bot.session.close()
        await dp.storage.close()


async def test_import_duplicate_at_limit_is_success_without_writes(repositories):
    domain, _, queue = repositories
    domain.count_by_user.return_value = 10
    domain.get_for_user.return_value = UserDomain(user_id=17, domain="example.com")
    async with client_for(queue) as client:
        response = await client.post("/api/webapp/import", json={"text": "example.com"})
        assert response.status == 200
        result = await response.json()
        assert result["imported"] == 1
        assert result["errors"] == []
    domain.add_created.assert_not_awaited()
    queue.enqueue_job.assert_not_awaited()
