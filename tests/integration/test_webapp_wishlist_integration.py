"""Wishlist PostgreSQL commits, rollback, independence, paging and cleanup."""

import asyncio
import os
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from unittest.mock import create_autospec

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from arq import ArqRedis
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.webapp import api
from src.bot.webapp.dependencies import WEBAPP_ARQ_REDIS, WEBAPP_USER
from src.config.limits import Limits
from src.db.models import WhoisCache, Wishlist
from src.db.repositories import (
    DomainRepository,
    GroupRepository,
    UserRepository,
    WhoisCacheRepository,
    WishlistRepository,
)
from src.db.repositories.whois_intents import WhoisIntentRepository
from src.services.webapp_wishlist import WebAppWishlistService

pytestmark = pytest.mark.arq


async def test_wishlist_http_commits_independence_rollback_and_pages(real_db_session, monkeypatch):
    if os.getenv("CI") != "1":
        pytest.skip("real PostgreSQL services required")
    s = real_db_session
    users = UserRepository(s)
    user, other = await users.create(9_807_001), await users.create(9_807_002)
    uid, oid = user.id, other.id
    domain = await DomainRepository(s).add(uid, "wish-owned.com")
    did = domain.id
    domain.notify_expiry = False
    domain.notify_days = [99, 2]
    group = await GroupRepository(s).create(uid, name="Preserved", kind="personal")
    gid = group.id
    await GroupRepository(s).attach(uid, gid, did)
    await WishlistRepository(s).add(oid, "wish-owned.com")
    await s.commit()
    queue = create_autospec(ArqRedis, instance=True)
    queue.enqueue_job.return_value = None

    @asynccontextmanager
    async def transaction():
        async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
            try:
                yield fresh
                await fresh.commit()
            except Exception:
                await fresh.rollback()
                raise

    @web.middleware
    async def identity(request, handler):
        request[WEBAPP_USER] = user
        return await handler(request)

    @asynccontextmanager
    async def client(queue_value):
        app = web.Application(middlewares=[identity])
        if queue_value is not None:
            app[WEBAPP_ARQ_REDIS] = queue_value
        app.add_routes(api.routes)
        async with TestClient(TestServer(app)) as c:
            yield c

    monkeypatch.setattr(api, "get_session", transaction)
    monkeypatch.setattr(api, "get_whois_mutation_session", transaction)
    monkeypatch.setattr(api, "get_limits", lambda: Limits(max_domains_per_user=300))
    try:
        async with client(queue) as c:
            assert (await c.post("/wishlist", json={"domain": "wish-owned.com"})).status == 201
            assert (await c.post("/wishlist", json={"domain": "wish-owned.com"})).status == 200
            body = await (await c.get("/wishlist")).json()
            assert body["total"] == 1 and body["items"][0]["isRegistered"] is None
            assert body == await (await c.get("/portfolio?filter=wish")).json()
        async with transaction() as fresh:
            saved = await DomainRepository(fresh).get_by_id(uid, did)
            assert saved.notify_expiry is False and saved.notify_days == [99, 2]
            assert [g.id for g in await GroupRepository(fresh).get_groups_for_domain(uid, did)] == [
                gid
            ]
            assert await WishlistRepository(fresh).exists(uid, "wish-owned.com")
            assert await WhoisCacheRepository(fresh).get("wish-owned.com") is not None
            await WhoisCacheRepository(fresh).upsert(
                "wish-parent.com",
                registrar="Warm",
                expires_at=datetime.now(UTC) + timedelta(days=90),
            )
        async with client(queue) as c:
            assert (await c.post("/wishlist", json={"domain": "sub.wish-parent.com"})).status == 201
            queue.enqueue_job.assert_not_awaited()
            async with transaction() as fresh:
                from src.db.models import WhoisCheckIntent

                intent = await fresh.scalar(
                    select(WhoisCheckIntent)
                    .join(Wishlist, WhoisCheckIntent.wishlist_id == Wishlist.id)
                    .where(Wishlist.user_id == uid, Wishlist.domain == "sub.wish-parent.com")
                )
                assert intent.target_domain == "wish-parent.com"
        async with client(None) as c:
            assert (await c.post("/wishlist", json={"domain": "missing-queue.com"})).status == 503
            assert (await c.post("/wishlist", json={"domain": "wish-owned.com"})).status == 200
        queue.enqueue_job.side_effect = RuntimeError("test queue down")
        async with client(queue) as c:
            assert (await c.post("/wishlist", json={"domain": "failed-queue.com"})).status == 201
            queue.enqueue_job.assert_not_awaited()
        queue.enqueue_job.side_effect = None
        async with transaction() as fresh:
            assert await WishlistRepository(fresh).exists(uid, "failed-queue.com")
            for name in ["missing-queue.com"]:
                assert not await WishlistRepository(fresh).exists(uid, name)
                assert await WhoisCacheRepository(fresh).get(name) is None
            assert (await WhoisCacheRepository(fresh).get("wish-parent.com")).registrar == "Warm"

        async def concurrent_add():
            async with transaction() as fresh:
                return await WebAppWishlistService(
                    WishlistRepository(fresh),
                    WhoisCacheRepository(fresh),
                    Limits(max_domains_per_user=300),
                    queue,
                    intents=WhoisIntentRepository(fresh),
                ).add(uid, {"domain": "race-wish.com"})

        results = await asyncio.gather(concurrent_add(), concurrent_add())
        assert sorted(r["status"] for r in results) == ["added", "already_wishlist"]
        async with client(queue) as c:
            for removed in [True, False]:
                assert (await (await c.delete("/wishlist/wish-owned.com")).json())[
                    "removed"
                ] is removed
        async with transaction() as fresh:
            assert await DomainRepository(fresh).get_by_id(uid, did) is not None
            assert await WishlistRepository(fresh).exists(oid, "wish-owned.com")
            await DomainRepository(fresh).add(uid, "sub.wish-parent.com")
            assert await WishlistRepository(fresh).exists(uid, "sub.wish-parent.com")
            await fresh.execute(delete(Wishlist).where(Wishlist.user_id == uid))
            same_time = datetime.now(UTC)
            for i in range(205):
                fresh.add(
                    Wishlist(
                        user_id=uid,
                        domain=f"wish-page-{i:03}.com",
                        registrable_domain=f"wish-page-{i:03}.com",
                        is_subdomain=False,
                        added_at=same_time,
                    )
                )
        async with client(None) as c:
            names = []
            for offset in [0, 100, 200]:
                body = await (await c.get(f"/wishlist?limit=100&offset={offset}")).json()
                assert body["total"] == 205 and body["offset"] == offset
                names.extend(item["name"] for item in body["items"])
            assert names == [f"wish-page-{i:03}.com" for i in reversed(range(205))]
            assert len(set(names)) == 205
    finally:
        await users.delete(uid)
        await users.delete(oid)
        await s.execute(
            delete(WhoisCache).where(
                WhoisCache.domain.in_(
                    [
                        "wish-owned.com",
                        "wish-parent.com",
                        "race-wish.com",
                        "missing-queue.com",
                        "failed-queue.com",
                    ]
                )
            )
        )
        await s.commit()


async def test_cleanup_keeps_wishlist_and_tracked_parents_due(real_db_session):
    if os.getenv("CI") != "1":
        pytest.skip("real PostgreSQL services required")
    s = real_db_session
    users = UserRepository(s)
    owner, other = await users.create(9_807_011), await users.create(9_807_012)
    uid, oid = owner.id, other.id
    parents = [
        "cleanup-wish.com",
        "cleanup-track.com",
        "cleanup-mixed.com",
        "cleanup-wish-sub.com",
        "cleanup-track-sub.com",
        "cleanup-foreign.com",
    ]
    orphan = "cleanup-orphan.com"
    now = datetime.now(UTC)
    for name in [*parents, orphan]:
        await WhoisCacheRepository(s).upsert(
            name, registrar="Keep", next_check_at=now - timedelta(seconds=1)
        )
    await WishlistRepository(s).add(uid, parents[0])
    await DomainRepository(s).add(uid, parents[1])
    await WishlistRepository(s).add(uid, parents[2])
    await DomainRepository(s).add(uid, parents[2])
    await WishlistRepository(s).add(uid, "sub." + parents[3])
    await DomainRepository(s).add(uid, "sub." + parents[4])
    await WishlistRepository(s).add(oid, "sub." + parents[5])
    await s.commit()
    try:
        async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
            await WhoisCacheRepository(fresh).delete_orphans()
            await fresh.commit()
        async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
            kept = set(
                (
                    await fresh.scalars(
                        select(WhoisCache.domain).where(WhoisCache.domain.in_([*parents, orphan]))
                    )
                ).all()
            )
            assert kept == set(parents)
            due = {
                c.domain for c in await WhoisCacheRepository(fresh).get_due_for_check(limit=10000)
            }
            assert set(parents) <= due and orphan not in due
    finally:
        await users.delete(uid)
        await users.delete(oid)
        await s.execute(delete(WhoisCache).where(WhoisCache.domain.in_([*parents, orphan])))
        await s.commit()


async def test_denic_committed_cache_unknown_for_wishlist_and_portfolio(
    real_db_session, monkeypatch
):
    from pathlib import Path

    from src.whois.parser import parse_whois_text

    if os.getenv("CI") != "1":
        pytest.skip("real PostgreSQL services required")
    s = real_db_session
    user = await UserRepository(s).create(9_807_021)
    uid = user.id
    parsed = parse_whois_text(
        (Path(__file__).parents[1] / "fixtures/whois/example_de.txt").read_text(encoding="utf-8"),
        "example.de",
    )
    assert parsed.is_registered and parsed.expires_at is None and parsed.registrar is None
    await WishlistRepository(s).add(uid, parsed.domain)
    await WhoisCacheRepository(s).upsert(
        parsed.domain,
        expires_at=parsed.expires_at,
        registrar=parsed.registrar,
        status=parsed.status,
        name_servers=parsed.name_servers,
        last_successful_fetch_at=datetime.now(UTC),
        fetched_at=datetime.now(UTC),
    )
    await s.commit()

    @asynccontextmanager
    async def committed_session():
        async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
            yield fresh

    @web.middleware
    async def identity(request, handler):
        request[WEBAPP_USER] = user
        return await handler(request)

    monkeypatch.setattr(api, "get_session", committed_session)
    app = web.Application(middlewares=[identity])
    app.add_routes(api.routes)
    try:
        async with TestClient(TestServer(app)) as c:
            for path in ["/wishlist", "/portfolio?filter=wish"]:
                response = await c.get(path)
                assert response.status == 200
                item = (await response.json())["items"][0]
                assert item["isRegistered"] is None
                assert item["flags"] == ["connect"] and item["lastCheck"] is not None
                assert item["registrar"] is None and item["expires"] is None
    finally:
        await UserRepository(s).delete(uid)
        await s.execute(delete(WhoisCache).where(WhoisCache.domain == parsed.domain))
        await s.commit()
