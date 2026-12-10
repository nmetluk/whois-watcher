"""Committed PostgreSQL group contracts, including the formerly truncated filter."""

import os
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from unittest.mock import create_autospec

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.webapp import api
from src.bot.webapp.dependencies import WEBAPP_USER
from src.db.models import UserDomain, UserDomainGroup, WhoisCache
from src.db.repositories import DomainRepository, GroupRepository, UserRepository
from src.services.webapp_groups import GroupNotFoundError, WebAppGroupsService

pytestmark = pytest.mark.arq


def service(session):
    return WebAppGroupsService(GroupRepository(session), DomainRepository(session))


async def test_groups_committed_roundtrip_ownership_and_cascade(real_db_session):
    if os.getenv("CI") != "1":
        pytest.skip("real PostgreSQL services required")
    s = real_db_session
    users = UserRepository(s)
    owner, other = await users.create(9_806_001), await users.create(9_806_002)
    uid, oid = owner.id, other.id
    domains = DomainRepository(s)
    d = await domains.add(uid, "groups-owned.example")
    foreign = await domains.add(oid, "groups-foreign.example")
    did, fid = d.id, foreign.id
    s.add(WhoisCache(domain="groups-owned.example", registrar="Preserved"))
    d.notify_expiry = False
    d.notify_days = [99, 2]
    group = await service(s).write(
        uid, {"name": "Original", "kind": "personal", "color": "a7", "icon": "label"}
    )
    gid = group["id"]
    foreign_group = await service(s).write(oid, {"name": "Foreign"})
    fgid = foreign_group["id"]
    await s.commit()
    try:
        async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
            svc = service(fresh)
            result = await svc.write(uid, {"name": "Renamed", "color": None}, gid)
            assert result["icon"] == "label" and result["color"] is None
            with pytest.raises(ValueError):
                await svc.write(uid, {"name": "Corrupted", "icon": 42}, gid)
            assert (await svc.require_group(uid, gid)).name == "Renamed"
            await svc.write(uid, {"icon": None}, gid)
            assert await svc.membership(uid, gid, did, attach=True) is True
            assert await svc.membership(uid, gid, did, attach=True) is False
            for bad_gid, bad_did in [
                (fgid, did),
                (gid, fid),
                (fgid, fid),
                (gid, 1 << 63),
                (0, did),
            ]:
                for attach in [True, False]:
                    with pytest.raises(GroupNotFoundError):
                        await svc.membership(uid, bad_gid, bad_did, attach=attach)
            for operation in ["delete", "patch"]:
                with pytest.raises(GroupNotFoundError):
                    if operation == "delete":
                        await svc.delete(uid, fgid)
                    else:
                        await svc.write(uid, {"name": "Bad"}, fgid)
            assert await GroupRepository(fresh).attach(uid, fgid, did) is False
            assert await GroupRepository(fresh).attach(uid, gid, fid) is False
            await fresh.commit()
        async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
            svc = service(fresh)
            assert await svc.list(uid) == [
                {
                    "id": gid,
                    "name": "Renamed",
                    "kind": "personal",
                    "color": None,
                    "icon": None,
                    "count": 1,
                }
            ]
            assert await svc.membership(uid, gid, did, attach=False) is True
            assert await svc.membership(uid, gid, did, attach=False) is False
            assert (await svc.list(uid))[0]["count"] == 0
            await svc.membership(uid, gid, did, attach=True)
            await svc.delete(uid, gid)
            await fresh.commit()
        async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
            assert await service(fresh).list(uid) == []
            assert (
                await fresh.scalar(select(UserDomainGroup).where(UserDomainGroup.group_id == gid))
                is None
            )
            saved = await DomainRepository(fresh).get_by_id(uid, did)
            assert (
                saved is not None and saved.notify_expiry is False and saved.notify_days == [99, 2]
            )
            assert (await service(fresh).require_group(oid, fgid)).name == "Foreign"
            assert (await fresh.get(WhoisCache, "groups-owned.example")).registrar == "Preserved"
    finally:
        await users.delete(uid)
        await users.delete(oid)
        from sqlalchemy import delete

        await s.execute(delete(WhoisCache).where(WhoisCache.domain == "groups-owned.example"))
        await s.commit()


async def test_group_portfolio_http_beyond_first_page_exact_total(real_db_session, monkeypatch):
    if os.getenv("CI") != "1":
        pytest.skip("real PostgreSQL services required")
    s = real_db_session
    users = UserRepository(s)
    owner, other = await users.create(9_806_011), await users.create(9_806_012)
    uid, oid = owner.id, other.id
    now = datetime.now(UTC)
    repo = GroupRepository(s)
    group = await repo.create(uid, name="Late group", kind="client")
    empty = await repo.create(uid, name="Empty", kind="personal")
    foreign = await repo.create(oid, name="Foreign", kind="client")
    gid, empty_id, foreign_id = group.id, empty.id, foreign.id
    # 120 earlier domains precede all 13 group members: original 2*limit page loses them.
    for i in range(133):
        name = f"gfilter-{i:03}.example"
        d = UserDomain(user_id=uid, domain=name, registrable_domain=name)
        s.add(d)
        if i != 132:
            s.add(
                WhoisCache(
                    domain=name,
                    expires_at=now + timedelta(days=i + 1),
                    registrar="Target" if i >= 120 else "Other",
                    status=["clientHold"] if i in (120, 121) else [],
                )
            )
        await s.flush()
        if i >= 120:
            s.add(UserDomainGroup(user_domain_id=d.id, group_id=gid))
    await s.commit()

    @asynccontextmanager
    async def session():
        async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
            yield fresh

    @web.middleware
    async def identity(request, handler):
        request[WEBAPP_USER] = owner
        return await handler(request)

    monkeypatch.setattr(api, "get_session", session)
    monkeypatch.setattr(api, "audit", create_autospec(api.audit))
    app = web.Application(middlewares=[identity])
    app.add_routes(api.routes)
    try:
        async with TestClient(TestServer(app)) as c:
            names = []
            for offset in (0, 5, 10):
                response = await c.get(f"/portfolio?group={gid}&limit=5&offset={offset}")
                assert response.status == 200
                body = await response.json()
                assert body["total"] == 13
                names.extend(item["name"] for item in body["items"])
            assert names == [f"gfilter-{i:03}.example" for i in range(120, 133)]
            for query, count in [
                ("q=Target", 12),
                ("q=gfilter-120", 1),
                ("filter=problem", 2),
                ("filter=nodata", 1),
                ("filter=crit", 0),
                ("filter=soon", 0),
                ("filter=expired", 0),
                ("filter=silent", 0),
                ("filter=wish", 0),
            ]:
                body = await (await c.get(f"/portfolio?group={gid}&limit=1&{query}")).json()
                assert body["total"] == count, (query, body)
                assert len(body["items"]) == min(count, 1)
            assert (await (await c.get(f"/portfolio?group={empty_id}")).json())["total"] == 0
            from sqlalchemy import update

            await s.execute(
                update(WhoisCache)
                .where(WhoisCache.domain == "gfilter-120.example")
                .values(expires_at=now + timedelta(days=3))
            )
            await s.execute(
                update(WhoisCache)
                .where(WhoisCache.domain == "gfilter-121.example")
                .values(expires_at=now - timedelta(days=1))
            )
            await s.execute(
                update(UserDomain)
                .where(UserDomain.user_id == uid, UserDomain.domain == "gfilter-120.example")
                .values(
                    notify_expiry=False,
                    notify_ns_change=False,
                    notify_registrar_change=False,
                    notify_status_change=False,
                )
            )
            await s.commit()
            for filter_name in ["crit", "soon", "expired", "silent"]:
                body = await (await c.get(f"/portfolio?group={gid}&filter={filter_name}")).json()
                assert body["total"] == len(body["items"]) == 1, (filter_name, body)
            assert (await c.get(f"/portfolio?group={foreign_id}")).status == 404
            assert (await c.get(f"/portfolio?group={1<<63}")).status == 404
    finally:
        await users.delete(uid)
        await users.delete(oid)
        from sqlalchemy import delete

        await s.execute(delete(WhoisCache).where(WhoisCache.domain.like("gfilter-%.example")))
        await s.commit()
