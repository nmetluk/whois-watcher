"""Wishlist HTTP contracts, real ORM objects and autospec internal boundaries."""

from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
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
from src.db.models import User, WhoisCache, Wishlist
from src.db.repositories import WhoisCacheRepository, WishlistRepository
from src.db.repositories.whois_intents import WhoisIntentRepository
from src.services.webapp_wishlist import wishlist_dto
from src.utils.domains import registrable_domain
from tests.webapp_helpers import admitted_limiter


@pytest.fixture
def store(monkeypatch):
    repo = create_autospec(WishlistRepository, instance=True)
    cache = create_autospec(WhoisCacheRepository, instance=True)
    session = create_autospec(AsyncSession, instance=True)
    queue = create_autospec(ArqRedis, instance=True)
    queue.enqueue_job.return_value = None
    rows, caches = {}, {}
    count = [0]
    conflict = [False]
    repo.exists.side_effect = lambda uid, name: (uid, name) in rows
    repo.count_by_user.side_effect = lambda uid: count[0]

    async def add(uid, name):
        if conflict[0] or (uid, name) in rows:
            return None
        row = Wishlist(
            id=len(rows) + 1,
            user_id=uid,
            domain=name,
            registrable_domain=registrable_domain(name),
            is_subdomain=name != registrable_domain(name),
            added_at=datetime.now(UTC),
        )
        rows[uid, name] = row
        return row

    async def remove(uid, name):
        return rows.pop((uid, name), None) is not None

    async def ensure(name, **fields):
        caches.setdefault(name, WhoisCache(domain=name))
        return caches[name]

    async def listing(uid, *, limit=50, offset=0, q="", sort="added"):
        own = [r for (owner, _), r in rows.items() if owner == uid]
        return [(r, caches.get(r.registrable_domain)) for r in own[offset : offset + limit]], len(
            own
        )

    repo.add.side_effect = add
    repo.remove.side_effect = remove
    repo.list_with_whois.side_effect = listing
    cache.upsert.side_effect = ensure

    @asynccontextmanager
    async def transaction():
        before_rows, before_cache = dict(rows), dict(caches)
        try:
            yield session
            await session.commit()
        except Exception:
            rows.clear()
            rows.update(before_rows)
            caches.clear()
            caches.update(before_cache)
            await session.rollback()
            raise

    monkeypatch.setattr(api, "get_session", transaction)
    monkeypatch.setattr(api, "get_whois_mutation_session", transaction)
    intents = create_autospec(WhoisIntentRepository, instance=True)
    monkeypatch.setattr(
        api, "WhoisIntentRepository", create_autospec(WhoisIntentRepository, return_value=intents)
    )
    monkeypatch.setattr(
        api, "WishlistRepository", create_autospec(WishlistRepository, return_value=repo)
    )
    monkeypatch.setattr(
        api, "WhoisCacheRepository", create_autospec(WhoisCacheRepository, return_value=cache)
    )
    monkeypatch.setattr(api, "get_limits", lambda: Limits(max_domains_per_user=2))
    return repo, cache, session, queue, rows, caches, count, conflict


@asynccontextmanager
async def client_for(queue):
    @web.middleware
    async def auth(request, handler):
        request[WEBAPP_USER] = User(id=17, telegram_id=1700)
        return await handler(request)

    app = web.Application(middlewares=[auth])
    if queue is not None:
        app[WEBAPP_ARQ_REDIS] = queue
    app.add_routes(api.routes)
    async with TestClient(TestServer(app)) as client:
        yield client


async def test_http_lifecycle_and_shared_portfolio_dto(store):
    repo, cache, session, queue, rows, caches, _, _ = store
    async with client_for(queue) as c:
        assert (await (await c.get("/wishlist")).json())["total"] == 0
        response = await c.post("/wishlist", json={"domain": "HTTPS://WWW.ПРИМЕР.РФ./path"})
        assert response.status == 201
        name = "www.xn--e1afmkfd.xn--p1ai"
        assert await response.json() == {"ok": True, "domain": name, "status": "added"}
        cache.upsert.assert_awaited_once_with("xn--e1afmkfd.xn--p1ai")
        queue.enqueue_job.assert_not_awaited()
        staged = api.WhoisIntentRepository.return_value.stage_created.await_args
        assert staged.args[0].registrable_domain == "xn--e1afmkfd.xn--p1ai"
        body = await (await c.get("/wishlist")).json()
        assert body["total"] == 1 and body["items"][0]["isRegistered"] is None
        assert body["items"][0]["id"] < 0 and body["items"][0]["isSubdomain"] is True
        assert body == await (await c.get("/portfolio?filter=wish")).json()
        session.commit.assert_awaited()
        for removed in [True, False]:
            response = await c.delete("/wishlist/" + name)
            assert await response.json() == {"ok": True, "domain": name, "removed": removed}
        assert (await (await c.get("/wishlist")).json())["total"] == 0


@pytest.mark.parametrize("count", [0, 2, 3])
async def test_duplicate_before_limit_and_queue(store, count):
    store[6][0] = count
    await store[0].add(17, "example.com")
    store[0].add.reset_mock()
    async with client_for(None) as c:
        response = await c.post("/wishlist", json={"domain": "EXAMPLE.COM."})
        assert response.status == 200
        assert (await response.json())["status"] == "already_wishlist"
    store[0].count_by_user.assert_not_awaited()
    store[0].add.assert_not_awaited()
    store[1].upsert.assert_not_awaited()


@pytest.mark.parametrize("count", [2, 3])
async def test_limit_no_writes(store, count):
    store[6][0] = count
    async with client_for(store[3]) as c:
        response = await c.post("/wishlist", json={"domain": "new.example.com"})
        assert response.status == 409 and (await response.json())["error"] == "limit_reached"
    store[0].add.assert_not_awaited()
    store[1].upsert.assert_not_awaited()
    store[3].enqueue_job.assert_not_awaited()


@pytest.mark.parametrize("missing", [True, False])
async def test_missing_dependency_rolls_back_but_publisher_outage_is_stored(store, missing):
    store[3].enqueue_job.side_effect = RuntimeError("publisher unavailable")
    async with client_for(None if missing else store[3]) as c:
        response = await c.post("/wishlist", json={"domain": "sub.example.com"})
        assert response.status == (503 if missing else 201)
        if missing:
            assert (await response.json())["error"] == "queue_unavailable"
            assert not store[4] and not store[5]
            store[2].rollback.assert_awaited_once()
        else:
            assert (await response.json())["status"] == "added"
            assert store[4] and store[5]
            api.WhoisIntentRepository.return_value.stage_created.assert_awaited_once()
            store[2].commit.assert_awaited_once()
    store[3].enqueue_job.assert_not_awaited()


async def test_warm_cache_still_enqueues_and_conflict_is_duplicate(store):
    warm = WhoisCache(domain="example.com", registrar="Existing")
    store[5]["example.com"] = warm
    async with client_for(store[3]) as c:
        assert (await c.post("/wishlist", json={"domain": "sub.example.com"})).status == 201
        assert store[5]["example.com"].registrar == "Existing"
        store[3].enqueue_job.assert_not_awaited()
        api.WhoisIntentRepository.return_value.stage_created.assert_awaited_once()
        store[7][0] = True
        store[3].enqueue_job.reset_mock()
        response = await c.post("/wishlist", json={"domain": "race.example.com"})
        assert response.status == 200 and (await response.json())["status"] == "already_wishlist"
        store[3].enqueue_job.assert_not_awaited()


BAD = [
    None,
    [],
    True,
    1,
    "example.com",
    {},
    {"domain": None},
    {"domain": True},
    {"domain": 123},
    {"domain": []},
    {"domain": "example.com", "user_id": 18},
    {"domain": "example.com", "id": 1},
    *[
        {"domain": s}
        for s in [
            "",
            " ",
            "co.uk",
            "localhost",
            "unknown.invalid",
            "a@b.com",
            "127.0.0.1",
            "https://127.0.0.1/x",
            "[::1]",
            "-bad.com",
            "bad name.com",
            "x" * 254 + ".com",
        ]
    ],
]


@pytest.mark.parametrize("payload", BAD)
async def test_invalid_payload_no_repository_call(store, payload):
    async with client_for(store[3]) as c:
        assert (await c.post("/wishlist", json=payload)).status == 400
    store[0].exists.assert_not_awaited()
    store[0].add.assert_not_awaited()
    store[1].upsert.assert_not_awaited()


async def test_malformed_and_invalid_remove(store):
    async with client_for(store[3]) as c:
        assert (
            await c.post("/wishlist", data="{broken", headers={"Content-Type": "application/json"})
        ).status == 400
        assert (await c.delete("/wishlist/co.uk")).status == 400
    store[0].remove.assert_not_awaited()


@pytest.mark.parametrize(
    "query",
    [
        "limit=0",
        "limit=201",
        "limit=no",
        "limit=1.5",
        "limit=-1",
        "limit=true",
        "offset=-1",
        "offset=bad",
        "offset=1.0",
        "offset=9223372036854775808",
        "limit=",
    ],
)
async def test_pagination_strict(store, query):
    async with client_for(None) as c:
        for path in ["/wishlist?", "/portfolio?filter=wish&"]:
            assert (await c.get(path + query)).status == 400
    store[0].list_with_whois.assert_not_awaited()


async def test_owner_scoped_remove_no_queue_needed(store):
    await store[0].add(18, "example.com")
    async with client_for(None) as c:
        assert (await (await c.delete("/wishlist/EXAMPLE.COM.")).json())["removed"] is False
        assert (await (await c.get("/wishlist")).json())["total"] == 0
    assert (18, "example.com") in store[4]


@pytest.mark.parametrize(
    "state", ["missing", "placeholder", "registered", "ambiguous_success", "failed"]
)
def test_real_orm_dto_honest_registration(state):
    now = datetime.now(UTC)
    row = Wishlist(
        id=7,
        user_id=17,
        domain="sub.example.com",
        registrable_domain="example.com",
        is_subdomain=True,
        added_at=now,
    )
    cache = (
        None
        if state == "missing"
        else WhoisCache(
            domain="example.com",
            last_successful_fetch_at=(
                now if state in ["registered", "ambiguous_success", "failed"] else None
            ),
            expires_at=now + timedelta(days=9) if state == "registered" else None,
            registrar="Actual Registrar" if state == "registered" else None,
            last_error="failure" if state == "failed" else None,
        )
    )
    dto = wishlist_dto(row, cache)
    assert dto["isRegistered"] is ({"registered": True}.get(state))
    assert dto["registrar"] == ("Actual Registrar" if state == "registered" else None)
    assert "user_id" not in dto and "notes" not in dto and "contacts" not in dto


async def test_auth_required_without_repository(store):
    app = api.create_webapp_app(
        rate_limiter=admitted_limiter(),
        settings=Settings(
            bot_token="123:test", webhook_base_url="https://test.example", webhook_secret="test"
        ),
    )
    async with TestClient(TestServer(app)) as c:
        for method, path in [
            ("get", "/wishlist"),
            ("post", "/wishlist"),
            ("delete", "/wishlist/example.com"),
        ]:
            assert (await getattr(c, method)(path)).status == 401
    store[0].add.assert_not_awaited()


async def test_denic_parser_cache_dto_and_both_gets_remain_unknown(store):
    from pathlib import Path

    from src.whois.parser import parse_whois_text

    raw = (Path(__file__).parents[1] / "fixtures/whois/example_de.txt").read_text(encoding="utf-8")
    parsed = parse_whois_text(raw, "example.de")
    assert parsed.is_registered is True
    assert parsed.expires_at is None and parsed.registrar is None and parsed.status == ["connect"]
    await store[0].add(17, "example.de")
    cache = WhoisCache(
        domain=parsed.domain,
        expires_at=parsed.expires_at,
        registrar=parsed.registrar,
        status=parsed.status,
        name_servers=parsed.name_servers,
        last_successful_fetch_at=datetime.now(UTC),
        fetched_at=datetime.now(UTC),
    )
    store[5]["example.de"] = cache
    assert wishlist_dto(store[4][17, "example.de"], cache)["isRegistered"] is None
    async with client_for(None) as c:
        for path in ["/wishlist", "/portfolio?filter=wish"]:
            response = await c.get(path)
            assert response.status == 200
            item = (await response.json())["items"][0]
            assert item["isRegistered"] is None and item["flags"] == ["connect"]
            assert item["expires"] is None and item["registrar"] is None
