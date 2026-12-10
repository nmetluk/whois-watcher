"""Strict IDs at HTTP and repository boundaries, before any business SQL."""

from contextlib import asynccontextmanager
from unittest.mock import create_autospec

import pytest
from aiogram import Bot, Dispatcher
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot import webhook
from src.bot.webapp import api
from src.bot.webapp.dependencies import WEBAPP_USER
from src.config.limits import Limits
from src.config.settings import Settings
from src.db.repositories import DomainRepository, GroupRepository
from src.utils.database_ids import MAX_ID, parse_id, valid_id
from tests.unit.test_webapp_settings import make_domain, make_user

BAD_PATHS = [
    "0",
    "9223372036854775808",
    "9999999999999999999",
    "10000000000000000000",
    "9" * 80,
    "00000000000000000001",
    "-1",
    "+1",
    "1.0",
    "1e1",
    "١",
    "１",
    "abc",
    " 1",
]
BAD_JSON = [0, -1, MAX_ID + 1, True, False, 1.0, "1", None, {}, []]


def test_shared_id_format_and_positive_bigint_boundaries():
    for value in BAD_PATHS:
        assert parse_id(value) is None
    for value in BAD_JSON:
        assert not valid_id(value)
    for value in [1, MAX_ID]:
        assert parse_id(str(value)) == value and valid_id(value)
    assert parse_id("0000000000000000001") == 1
    assert parse_id("") is None


@pytest.mark.parametrize("value", BAD_JSON)
async def test_repository_id_guards_never_execute_sql(value):
    session = create_autospec(AsyncSession, instance=True)
    repo = DomainRepository(session)
    assert await repo.get_by_id(17, value) is None
    assert await repo.update_owned_settings(17, value, {"is_muted": True}) is False
    assert await repo.remove_by_id(17, value) is False
    session.execute.assert_not_awaited()
    session.scalar.assert_not_awaited()


@pytest.fixture
async def boundary(monkeypatch, request):
    options = request.param if isinstance(request.param, dict) else {"mounted": request.param}
    mounted = options["mounted"]
    app_limits = Limits(webapp_bulk_max_ids=options.get("app_cap", 200))
    global_limits = Limits(webapp_bulk_max_ids=options.get("global_cap", 200))
    monkeypatch.setattr(
        api, "get_limits", create_autospec(api.get_limits, return_value=global_limits)
    )
    user = make_user()
    domains = create_autospec(DomainRepository, instance=True)
    groups = create_autospec(GroupRepository, instance=True)
    sql = create_autospec(AsyncSession, instance=True)

    @asynccontextmanager
    async def transaction():
        yield sql

    tx = create_autospec(api.get_session, side_effect=transaction)
    monkeypatch.setattr(api, "get_session", tx)
    for name, cls, value in [
        ("DomainRepository", DomainRepository, domains),
        ("GroupRepository", GroupRepository, groups),
    ]:
        monkeypatch.setattr(api, name, create_autospec(cls, return_value=value))
    monkeypatch.setattr(api, "audit", create_autospec(api.audit))

    @web.middleware
    async def identity(req, handler):
        req[WEBAPP_USER] = user
        return await handler(req)

    monkeypatch.setattr(api, "create_webapp_auth_middleware", lambda settings: identity)
    settings = Settings(
        bot_token="123:TEST", webhook_base_url="https://local.example", webhook_secret="synthetic"
    )
    bot = Bot("123:TEST")
    if mounted:
        public_factory = api.create_webapp_app

        def configured_app(*, settings, limits=None):
            # Keep the real webhook root; configure its subapp via the public argument.
            return public_factory(
                settings=settings, limits=app_limits if limits is None else limits
            )

        monkeypatch.setattr(
            api, "create_webapp_app", create_autospec(public_factory, side_effect=configured_app)
        )
        app = webhook.create_app(
            bot=bot, dp=Dispatcher(), settings=settings, redis=create_autospec(Redis, instance=True)
        )
        app.on_startup.clear()
        app.on_shutdown.clear()
        app.on_cleanup.clear()
        prefix = "/api/webapp"
    else:
        app = api.create_webapp_app(settings=settings, limits=app_limits)
        prefix = ""
    try:
        async with TestClient(TestServer(app)) as client:
            yield client, prefix, tx, domains, groups, sql
    finally:
        await bot.session.close()


@pytest.mark.parametrize("boundary", [False, True], indirect=True)
async def test_all_invalid_path_entries_stop_before_business_session(boundary):
    client, prefix, tx, domains, groups, sql = boundary
    entries = [
        ("GET", "", None, "not found"),
        ("DELETE", "", None, "not found or no permission"),
        ("GET", "/settings", None, "not_found"),
        ("PATCH", "/settings", {"is_muted": True}, "not_found"),
        ("POST", "/toggle", {"enabled": False}, "not_found"),
        ("POST", "/groups", {"group_id": 1}, "not found"),
        ("DELETE", "/groups/1", None, "not found"),
    ]
    for raw in BAD_PATHS:
        for method, suffix, payload, error in entries:
            response = await client.request(
                method, prefix + "/domain/" + raw + suffix, json=payload
            )
            assert response.status == 404, (raw, method, suffix)
            assert await response.json() == {"error": error}
    for raw in BAD_PATHS:
        response = await client.delete(prefix + "/domain/1/groups/" + raw)
        assert response.status == 404 and await response.json() == {"error": "not found"}
    tx.assert_not_called()
    sql.execute.assert_not_awaited()
    domains.get_by_id.assert_not_awaited()
    groups.get.assert_not_awaited()


@pytest.mark.parametrize("boundary", [False, True], indirect=True)
async def test_json_ids_reject_without_coercion_or_skipping(boundary):
    client, prefix, tx, domains, groups, sql = boundary
    for payload, code in [
        (None, "invalid_payload"),
        ([], "invalid_payload"),
        ("bad", "invalid_payload"),
        ({}, "invalid_action"),
    ]:
        response = await client.post(prefix + "/bulk", json=payload)
        assert response.status == 400 and await response.json() == {"error": code}
    payloads = [{"action": "delete", "ids": None}, {"action": "delete", "ids": "1"}]
    payloads += [{"action": "delete", "ids": [1, value]} for value in BAD_JSON]
    payloads += [{"action": "add_to_group", "ids": [value], "group_id": 1} for value in BAD_JSON]
    for payload in payloads:
        response = await client.post(prefix + "/bulk", json=payload)
        assert response.status == 400 and await response.json() == {"error": "invalid_ids"}
    tx.assert_not_called()
    for value in BAD_JSON:
        response = await client.post(prefix + "/domain/1/groups", json={"group_id": value})
        assert response.status == 400
        response = await client.post(
            prefix + "/bulk", json={"action": "add_to_group", "ids": [1], "group_id": value}
        )
        assert response.status == 400
    domains.get_by_id.assert_not_awaited()
    groups.attach.assert_not_awaited()
    sql.execute.assert_not_awaited()


@pytest.mark.parametrize("boundary", [False, True], indirect=True)
async def test_valid_max_and_failed_delete_preserve_scoped_repository_contract(boundary):
    client, prefix, _, domains, _, sql = boundary
    domains.get_by_id.return_value = None
    response = await client.get(prefix + f"/domain/{MAX_ID}")
    assert response.status == 404
    domains.get_by_id.assert_awaited_once_with(17, MAX_ID)
    domains.get_by_id.return_value = make_domain()
    domains.remove_by_id.return_value = False
    response = await client.delete(prefix + f"/domain/{MAX_ID}")
    assert response.status == 404
    domains.remove_by_id.assert_awaited_once_with(17, MAX_ID)
    domains.remove_by_id.side_effect = RuntimeError("synthetic database failure")
    assert (await client.delete(prefix + "/domain/23")).status == 500
    sql.execute.assert_not_awaited()


@pytest.mark.parametrize("boundary", [False, True], indirect=True)
async def test_commit_failure_cannot_return_delete_success(boundary):
    client, prefix, tx, domains, _, _ = boundary
    domains.get_by_id.return_value = make_domain()
    domains.remove_by_id.return_value = True

    @asynccontextmanager
    async def failed_commit():
        yield create_autospec(AsyncSession, instance=True)
        raise RuntimeError("synthetic commit failure")

    tx.side_effect = failed_commit
    response = await client.delete(prefix + "/domain/23")
    assert response.status == 500
