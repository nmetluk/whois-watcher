"""Real PostgreSQL bind boundaries and committed scoped HTTP deletion."""

from contextlib import asynccontextmanager
from unittest.mock import create_autospec

import pytest
from aiogram import Bot, Dispatcher
from aiohttp.test_utils import TestClient, TestServer
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot import webhook
from src.bot.webapp import api, auth
from src.config.settings import Settings
from src.db.repositories import UserRepository
from tests.unit.test_webapp_auth import BOT_TOKEN, _build_init_data
from tests.webapp_helpers import admitted_limiter

pytestmark = pytest.mark.arq


@asynccontextmanager
async def domain_client(bind, monkeypatch, owner, mounted):
    import json
    import time

    @asynccontextmanager
    async def session():
        async with AsyncSession(bind, expire_on_commit=False) as fresh:
            try:
                yield fresh
                await fresh.commit()
            except Exception:
                await fresh.rollback()
                raise

    monkeypatch.setattr(api, "get_session", session)
    monkeypatch.setattr(auth, "get_session", session)
    monkeypatch.setattr(api, "audit", create_autospec(api.audit))
    settings = Settings(
        bot_token=BOT_TOKEN, webhook_base_url="https://local.example", webhook_secret="synthetic"
    )
    bot = Bot(BOT_TOKEN)
    if mounted:
        app = webhook.create_app(
            rate_limiter=admitted_limiter(),
            bot=bot,
            dp=Dispatcher(),
            settings=settings,
            redis=create_autospec(Redis, instance=True),
        )
        app.on_startup.clear()
        app.on_shutdown.clear()
        app.on_cleanup.clear()
        prefix = "/api/webapp"
    else:
        app = api.create_webapp_app(rate_limiter=admitted_limiter(), settings=settings)
        prefix = ""
    signed = _build_init_data(
        {"auth_date": str(int(time.time())), "user": json.dumps({"id": owner.telegram_id})},
        BOT_TOKEN,
    )
    try:
        async with TestClient(TestServer(app), headers={"X-Telegram-Init-Data": signed}) as client:
            yield client, prefix
    finally:
        await bot.session.close()


@pytest.mark.parametrize("mounted", [False, True])
@pytest.mark.parametrize("method", ["get", "delete"])
async def test_overflow_path_never_binds_postgres(real_db_session, monkeypatch, mounted, method):
    s = real_db_session
    owner = await UserRepository(s).create(9_137_001)
    await s.commit()
    try:
        async with domain_client(s.bind, monkeypatch, owner, mounted) as (client, prefix):
            response = await getattr(client, method)(prefix + "/domain/9223372036854775808")
            assert response.status == 404
    finally:
        await UserRepository(s).delete(owner.id)
        await s.commit()


@pytest.mark.parametrize("mounted", [False, True])
async def test_max_owned_detail_delete_committed_scoping_and_preservation(
    real_db_session, monkeypatch, mounted
):
    from datetime import UTC, datetime, timedelta

    from sqlalchemy import delete, select

    from src.db.models import (
        DNSCache,
        EmailIntelCache,
        SSLCache,
        SubdomainEnumCache,
        UserDomain,
        UserDomainGroup,
        WhoisCache,
        Wishlist,
    )
    from src.db.repositories import DomainRepository, GroupRepository
    from src.utils.database_ids import MAX_ID

    s = real_db_session
    owner = await UserRepository(s).create(9_137_011)
    other = await UserRepository(s).create(9_137_012)
    uid, oid = owner.id, other.id
    domains = DomainRepository(s)
    own = UserDomain(
        id=MAX_ID,
        user_id=uid,
        domain="sub.example.com",
        registrable_domain="example.com",
        is_subdomain=True,
    )
    s.add(own)
    foreign = await domains.add(oid, "sub.example.com")
    tracked = await domains.add(uid, "kept.example.com")
    ordinary = await domains.add(uid, "plain.example.com")
    await domains.add(oid, "foreign.example.com")
    group = await GroupRepository(s).create(uid, name="Own", kind="personal")
    foreign_group = await GroupRepository(s).create(oid, name="Foreign", kind="client")
    gid, fgid, fid = group.id, foreign_group.id, foreign.id
    s.add(UserDomainGroup(user_domain_id=MAX_ID, group_id=gid))
    s.add(
        Wishlist(
            user_id=uid,
            domain="sub.example.com",
            registrable_domain="example.com",
            is_subdomain=True,
        )
    )
    now = datetime.now(UTC)
    s.add_all(
        [
            WhoisCache(
                domain="example.com",
                registrar="Parent WHOIS",
                expires_at=now + timedelta(days=40),
                raw_data={"fixture": "small"},
            ),
            WhoisCache(domain="sub.example.com", registrar="Wrong original"),
            SSLCache(
                domain="sub.example.com",
                has_certificate=True,
                not_after=now + timedelta(days=25),
                issuer_cn="Original SSL",
            ),
            SSLCache(
                domain="example.com",
                has_certificate=True,
                not_after=now + timedelta(days=25),
                issuer_cn="Wrong parent",
            ),
            DNSCache(domain="sub.example.com", a_records=["192.0.2.7"]),
            DNSCache(domain="example.com", a_records=["192.0.2.8"]),
            EmailIntelCache(domain="sub.example.com", dmarc_policy="reject"),
            EmailIntelCache(domain="example.com", dmarc_policy="none"),
            SubdomainEnumCache(
                registrable_domain="example.com",
                subdomains=["kept.example.com", "foreign.example.com"],
            ),
        ]
    )
    await s.commit()
    try:
        async with domain_client(s.bind, monkeypatch, owner, mounted) as (client, prefix):
            detail = await client.get(prefix + f"/domain/{MAX_ID}")
            assert detail.status == 200
            body = await detail.json()
            assert body["id"] == MAX_ID and body["name"] == "sub.example.com"
            assert body["registrar"] == "Parent WHOIS" and body["groups"] == [gid]
            assert body["ssl"]["issuer"] == "Original SSL" and body["dns"]["a"] == ["192.0.2.7"]
            assert body["email"]["dmarc"] == "reject"
            assert body["rawWhoisSample"] == "{'fixture': 'small'}"
            assert body["subdomains"] == [
                {"name": "kept.example.com", "unicode": "kept.example.com", "tracked": True},
                {"name": "foreign.example.com", "unicode": "foreign.example.com", "tracked": False},
            ]
            assert (await client.get(prefix + f"/domain/{MAX_ID}/settings")).status == 200
            assert (
                await client.patch(prefix + f"/domain/{MAX_ID}/settings", json={"is_muted": True})
            ).status == 200
            assert (
                await client.post(prefix + f"/domain/{MAX_ID}/toggle", json={"enabled": False})
            ).status == 200
            for did in [fid, MAX_ID - 1]:
                assert (await client.get(prefix + f"/domain/{did}")).status == 404
                assert (await client.delete(prefix + f"/domain/{did}")).status == 404
                assert (await client.get(prefix + f"/domain/{did}/settings")).status == 404
                assert (
                    await client.patch(prefix + f"/domain/{did}/settings", json={"is_muted": True})
                ).status == 404
                assert (
                    await client.post(prefix + f"/domain/{did}/toggle", json={"enabled": False})
                ).status == 404
            for did, group_id in [(MAX_ID, fgid), (fid, gid), (MAX_ID, MAX_ID - 1)]:
                assert (
                    await client.post(prefix + f"/domain/{did}/groups", json={"group_id": group_id})
                ).status == 404
                assert (
                    await client.delete(prefix + f"/domain/{did}/groups/{group_id}")
                ).status == 404
            response = await client.delete(prefix + f"/domain/{MAX_ID}")
            assert response.status == 200 and await response.json() == {
                "ok": True,
                "removed": MAX_ID,
                "domain": "sub.example.com",
            }
            assert (await client.delete(prefix + f"/domain/{MAX_ID}")).status == 404
            assert (await client.get(prefix + f"/domain/{MAX_ID}")).status == 404
            ordinary_detail = await client.get(prefix + f"/domain/{ordinary.id}")
            assert (
                ordinary_detail.status == 200
                and (await ordinary_detail.json())["name"] == "plain.example.com"
            )
            ordinary_delete = await client.delete(prefix + f"/domain/{ordinary.id}")
            assert (
                ordinary_delete.status == 200
                and (await ordinary_delete.json())["removed"] == ordinary.id
            )
            assert (await client.delete(prefix + f"/domain/{ordinary.id}")).status == 404
            # Existing valid bulk requests stay scoped; count fallback is TASK-0136.
            assert (
                await client.post(prefix + "/bulk", json={"action": "delete", "ids": [fid]})
            ).status == 200
            assert (
                await client.post(
                    prefix + "/bulk",
                    json={"action": "add_to_group", "ids": [tracked.id], "group_id": gid},
                )
            ).status == 200
            client.session.headers.pop("X-Telegram-Init-Data")
            assert (await client.get(prefix + "/domain/0")).status == 401
        async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
            repo = DomainRepository(fresh)
            assert await repo.get_by_id(uid, MAX_ID) is None
            assert await repo.get_by_id(uid, ordinary.id) is None
            assert (
                await fresh.scalar(
                    select(UserDomainGroup).where(UserDomainGroup.user_domain_id == MAX_ID)
                )
                is None
            )
            assert await repo.get_by_id(oid, fid) is not None
            assert await fresh.scalar(select(Wishlist).where(Wishlist.user_id == uid)) is not None
            assert (await fresh.get(WhoisCache, "example.com")).registrar == "Parent WHOIS"
            assert await repo.get_by_id(uid, tracked.id) is not None
            assert await GroupRepository(fresh).get_groups_for_domain(uid, tracked.id)
    finally:
        await UserRepository(s).delete(uid)
        await UserRepository(s).delete(oid)
        for model in [WhoisCache, SSLCache, DNSCache, EmailIntelCache]:
            await s.execute(
                delete(model).where(model.domain.in_(["example.com", "sub.example.com"]))
            )
        await s.execute(
            delete(SubdomainEnumCache).where(SubdomainEnumCache.registrable_domain == "example.com")
        )
        await s.commit()


async def test_real_repository_invalid_ids_do_not_execute_sql(real_db_session):
    from sqlalchemy import event

    from src.db.repositories import DomainRepository
    from tests.unit.test_webapp_domain_ids import BAD_JSON

    s = real_db_session
    statements = []

    def capture(conn, cursor, statement, params, context, many):
        statements.append(statement)

    event.listen(s.bind.sync_engine, "before_cursor_execute", capture)
    try:
        repo = DomainRepository(s)
        for value in BAD_JSON:
            assert await repo.get_by_id(1, value) is None
            assert await repo.update_owned_settings(1, value, {"is_muted": True}) is False
            assert await repo.remove_by_id(1, value) is False
        assert statements == []
    finally:
        event.remove(s.bind.sync_engine, "before_cursor_execute", capture)
