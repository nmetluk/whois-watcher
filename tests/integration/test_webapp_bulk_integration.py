"""Committed PostgreSQL bulk counts, atomicity and bounded query contracts."""

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.repositories import DomainRepository, UserRepository
from tests.integration.test_webapp_domain_ids_integration import domain_client

pytestmark = pytest.mark.arq


@pytest.mark.parametrize("mounted", [False, True])
async def test_foreign_missing_delete_reports_actual_zero(real_db_session, monkeypatch, mounted):
    s = real_db_session
    owner = await UserRepository(s).create(9_136_001)
    other = await UserRepository(s).create(9_136_002)
    foreign = await DomainRepository(s).add(other.id, "bulk-foreign.example")
    uid, oid, fid = owner.id, other.id, foreign.id
    await s.commit()
    try:
        async with domain_client(s.bind, monkeypatch, owner, mounted) as (client, prefix):
            response = await client.post(
                prefix + "/bulk", json={"action": "delete", "ids": [fid, 9223372036854775807]}
            )
            assert response.status == 200
            body = await response.json()
            async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
                assert await DomainRepository(fresh).get_by_id(oid, fid) is not None
                assert await DomainRepository(fresh).count_by_user(uid) == 0
            assert body == {"ok": True, "action": "delete", "processed": 0, "errors": []}
    finally:
        await UserRepository(s).delete(uid)
        await UserRepository(s).delete(oid)
        await s.commit()


@pytest.fixture
async def bulk_portfolio(real_db_session):
    from sqlalchemy import delete

    from src.db.models import WhoisCache, Wishlist
    from src.db.repositories import GroupRepository

    s = real_db_session
    owner = await UserRepository(s).create(9_136_011)
    other = await UserRepository(s).create(9_136_012)
    repo, groups = DomainRepository(s), GroupRepository(s)
    rows = [await repo.add(owner.id, f"bulk-{i}.example.com") for i in range(8)]
    foreign = await repo.add(other.id, "bulk-0.example.com")
    own = await groups.create(owner.id, name="Own", kind="personal")
    sibling = await groups.create(owner.id, name="Sibling", kind="client")
    foreign_group = await groups.create(other.id, name="Foreign", kind="personal")
    assert await groups.attach(owner.id, own.id, rows[0].id) is True
    assert await groups.attach(owner.id, own.id, rows[0].id) is False
    await groups.attach(owner.id, sibling.id, rows[1].id)
    await groups.attach(other.id, foreign_group.id, foreign.id)
    s.add(WhoisCache(domain="example.com", registrar="Preserve"))
    s.add(
        Wishlist(
            user_id=owner.id,
            domain=rows[0].domain,
            registrable_domain="example.com",
            is_subdomain=True,
        )
    )
    await s.commit()
    try:
        yield (
            s,
            owner,
            other,
            [row.id for row in rows],
            foreign.id,
            own.id,
            sibling.id,
            foreign_group.id,
        )
    finally:
        await UserRepository(s).delete(owner.id)
        await UserRepository(s).delete(other.id)
        await s.execute(delete(WhoisCache).where(WhoisCache.domain == "example.com"))
        await s.commit()


@pytest.mark.parametrize("mounted", [False, True])
async def test_bulk_committed_counts_ownership_duplicates_empty_repeat(
    bulk_portfolio, monkeypatch, mounted
):
    from sqlalchemy import func, select

    from src.db.models import UserDomainGroup, WhoisCache, Wishlist

    s, owner, other, ids, fid, gid, sibling, fgid = bulk_portfolio
    missing = 9223372036854775807
    async with domain_client(s.bind, monkeypatch, owner, mounted) as (client, prefix):

        async def post(payload, processed):
            response = await client.post(prefix + "/bulk", json=payload)
            assert response.status == 200 and await response.json() == {
                "ok": True,
                "action": payload["action"].strip(),
                "processed": processed,
                "errors": [],
            }

        for target in [fgid, missing]:
            for batch in [[], ids, [fid, missing]]:
                response = await client.post(
                    prefix + "/bulk",
                    json={"action": "add_to_group", "ids": batch, "group_id": target},
                )
                assert response.status == 404 and await response.json() == {"error": "not_found"}
        await post({"action": "add_to_group", "ids": [], "group_id": gid}, 0)
        payload = {"action": "add_to_group", "ids": [*ids, ids[1], fid, missing], "group_id": gid}
        await post(payload, 7)
        await post(payload, 0)
        async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
            assert (
                await fresh.scalar(
                    select(func.count())
                    .select_from(UserDomainGroup)
                    .where(UserDomainGroup.group_id == gid)
                )
                == 8
            )
            assert (
                await fresh.scalar(
                    select(func.count())
                    .select_from(UserDomainGroup)
                    .where(UserDomainGroup.group_id == sibling)
                )
                == 1
            )
            assert (
                await fresh.scalar(
                    select(func.count())
                    .select_from(UserDomainGroup)
                    .where(UserDomainGroup.group_id == fgid)
                )
                == 1
            )
        await post({"action": "delete", "ids": []}, 0)
        await post({"action": "delete", "ids": [ids[0], ids[0], fid, missing]}, 1)
        await post({"action": "delete", "ids": [ids[0], fid, missing]}, 0)
        await post({"action": "delete", "ids": ids[1:3]}, 2)
        await post({"action": "delete", "ids": ids[3:]}, 5)
        client.session.headers.pop("X-Telegram-Init-Data")
        assert (
            await client.post(prefix + "/bulk", json={"action": "delete", "ids": []})
        ).status == 401
    async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
        assert await DomainRepository(fresh).count_by_user(owner.id) == 0
        assert await DomainRepository(fresh).get_by_id(other.id, fid) is not None
        assert (
            await fresh.scalar(
                select(func.count())
                .select_from(UserDomainGroup)
                .where(UserDomainGroup.group_id.in_([gid, sibling]))
            )
            == 0
        )
        assert (
            await fresh.scalar(
                select(func.count())
                .select_from(UserDomainGroup)
                .where(UserDomainGroup.group_id == fgid)
            )
            == 1
        )
        assert await fresh.scalar(select(Wishlist).where(Wishlist.user_id == owner.id)) is not None
        assert (await fresh.get(WhoisCache, "example.com")).registrar == "Preserve"


async def test_batch_query_count_is_constant(bulk_portfolio, monkeypatch):
    from sqlalchemy import event

    s, owner, _, ids, _, gid, _, _ = bulk_portfolio
    queries = []

    def capture(conn, cursor, statement, params, context, many):
        if "user_domains" in statement or "domain_group" in statement:
            queries.append(statement)

    event.listen(s.bind.sync_engine, "before_cursor_execute", capture)
    try:
        async with domain_client(s.bind, monkeypatch, owner, True) as (client, prefix):
            counts = {}
            for action in ["add_to_group", "delete"]:
                for batch in [ids[:1], ids]:
                    queries.clear()
                    payload = {"action": action, "ids": batch}
                    if action == "add_to_group":
                        payload["group_id"] = gid
                    response = await client.post(prefix + "/bulk", json=payload)
                    assert response.status == 200
                    counts[(action, len(batch))] = len(queries)
            assert counts == {
                ("add_to_group", 1): 2,
                ("add_to_group", 8): 2,
                ("delete", 1): 1,
                ("delete", 8): 1,
            }
    finally:
        event.remove(s.bind.sync_engine, "before_cursor_execute", capture)


async def test_concurrent_repeat_attach_counts_each_new_row_once(bulk_portfolio):
    import asyncio

    from sqlalchemy import func, select

    from src.config.limits import Limits
    from src.db.models import UserDomainGroup
    from src.db.repositories import GroupRepository
    from src.services.webapp_bulk import BulkRequest, WebAppBulkService

    s, owner, _, ids, _, gid, _, _ = bulk_portfolio
    batch = BulkRequest.parse(
        {"action": "add_to_group", "ids": ids[1:4], "group_id": gid}, Limits()
    )
    ready = asyncio.Event()
    arrived = 0

    async def attach():
        nonlocal arrived
        async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
            arrived += 1
            if arrived == 2:
                ready.set()
            await ready.wait()
            result = await WebAppBulkService(
                DomainRepository(fresh), GroupRepository(fresh)
            ).execute(owner.id, batch)
            await fresh.commit()
            return result

    assert sorted(await asyncio.gather(attach(), attach())) == [0, 3]
    async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
        assert (
            await fresh.scalar(
                select(func.count())
                .select_from(UserDomainGroup)
                .where(UserDomainGroup.group_id == gid)
            )
            == 4
        )


@pytest.mark.parametrize("mounted", [False, True])
@pytest.mark.parametrize("phase", ["db", "flush", "commit", "attach"])
async def test_failure_after_change_rolls_back_everything(
    bulk_portfolio, monkeypatch, mounted, phase
):
    from contextlib import asynccontextmanager
    from unittest.mock import create_autospec

    from sqlalchemy import func, select, text

    from src.bot.webapp import api
    from src.db.models import UserDomainGroup
    from src.db.repositories import GroupRepository

    s, owner, _, ids, _, gid, _, _ = bulk_portfolio
    real_delete = DomainRepository.bulk_remove_by_ids
    real_attach = GroupRepository.bulk_attach

    async def fail_delete(self, uid, values):
        if phase == "flush":
            monkeypatch.setattr(
                self.session,
                "flush",
                create_autospec(
                    self.session.flush, side_effect=RuntimeError("SQL flush private params")
                ),
            )
        count = await real_delete(self, uid, values)
        if phase == "db":
            await self.session.execute(text("SELECT 1 / 0"))
        return count

    async def fail_attach(self, uid, target, values):
        await real_attach(self, uid, target, values)
        raise RuntimeError("SQL attach private params")

    async with domain_client(s.bind, monkeypatch, owner, mounted) as (client, prefix):
        if phase == "attach":
            monkeypatch.setattr(GroupRepository, "bulk_attach", fail_attach)
        else:
            monkeypatch.setattr(DomainRepository, "bulk_remove_by_ids", fail_delete)
        if phase == "commit":

            @asynccontextmanager
            async def fail_commit():
                async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
                    try:
                        yield fresh
                        raise RuntimeError("SQL commit private params")
                    except Exception:
                        await fresh.rollback()
                        raise

            monkeypatch.setattr(api, "get_session", fail_commit)
        payload = {"action": "delete", "ids": ids}
        if phase == "attach":
            payload.update(action="add_to_group", group_id=gid)
        response = await client.post(prefix + "/bulk", json=payload)
        assert response.status == 503 and await response.json() == {"error": "bulk_failed"}
        api.audit.assert_not_awaited()
    async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
        assert await DomainRepository(fresh).count_by_user(owner.id) == 8
        assert (
            await fresh.scalar(
                select(func.count())
                .select_from(UserDomainGroup)
                .where(UserDomainGroup.group_id == gid)
            )
            == 1
        )


async def test_audit_failure_after_real_commit_keeps_success(bulk_portfolio, monkeypatch):
    from src.bot.webapp import api

    s, owner, _, ids, _, _, _, _ = bulk_portfolio
    async with domain_client(s.bind, monkeypatch, owner, True) as (client, prefix):
        api.audit.side_effect = RuntimeError("synthetic audit failure")
        response = await client.post(prefix + "/bulk", json={"action": "delete", "ids": ids})
        assert response.status == 200 and (await response.json())["processed"] == 8
    async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
        assert await DomainRepository(fresh).count_by_user(owner.id) == 0
