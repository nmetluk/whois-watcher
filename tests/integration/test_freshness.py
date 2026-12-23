"""Bounded real-PG result transactions, migration and scoped query checks (ADR048)."""

import asyncio
import importlib
import os
import subprocess
import sys
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, create_autospec
from uuid import uuid4

import pytest
from aiogram import Bot
from arq import ArqRedis
from redis.asyncio import Redis
from sqlalchemy import delete, event, insert, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.config.limits import Limits
from src.db.models import DNSCache, EmailIntelCache, SSLCache, UserDomain, WhoisCache
from src.db.repositories import (
    DNSCacheRepository,
    DomainRepository,
    EmailIntelCacheRepository,
    SSLCacheRepository,
    UserRepository,
    WhoisCacheRepository,
)
from src.db.repositories.webapp_portfolio import WebAppPortfolioRepository
from src.db.repositories.whois_intents import Receipt, WhoisIntentRepository
from src.dns_monitor.types import DNSError, DNSRecords
from src.email_intel.types import EmailIntelError, EmailIntelResult
from src.services.freshness import observation
from src.services.webapp_portfolio import portfolio_page
from src.ssl.types import SSLCertificate, SSLError
from src.utils.portfolio_query import PortfolioQuery
from src.whois.types import WhoisData, WhoisError

pytestmark = pytest.mark.arq
KINDS = {
    "whois": ("check_domain", "lookup_domain", WhoisCache),
    "dns": ("check_dns", "resolve_records", DNSCache),
    "ssl": ("check_ssl", "fetch_certificate", SSLCache),
    "email_intel": ("check_email_intel", "fetch_email_intel", EmailIntelCache),
}


def result(kind, domain, fail=False):
    if fail:
        return {
            "whois": lambda: WhoisError(domain=domain, error_type="timeout", message="private"),
            "dns": lambda: DNSError(
                domain=domain, error_type="timeout", message="private", incomplete=True
            ),
            "ssl": lambda: SSLError(domain=domain, error_type="no_https", message="private"),
            "email_intel": lambda: EmailIntelError(
                domain=domain, error_type="dns_unreachable", message="private", incomplete=True
            ),
        }[kind]()
    now = datetime.now(UTC)
    return {
        "whois": lambda: WhoisData(
            domain=domain, is_registered=True, expires_at=now + timedelta(days=20), source="whois"
        ),
        "dns": lambda: DNSRecords(domain=domain, is_reachable=True, resolution_state="no_dns"),
        "ssl": lambda: SSLCertificate(
            domain=domain,
            is_reachable=True,
            has_certificate=True,
            not_after=now + timedelta(days=20),
        ),
        "email_intel": lambda: EmailIntelResult(domain=domain, is_reachable=True),
    }[kind]()


@pytest.mark.parametrize("kind", KINDS)
async def test_real_worker_success_failure_recovery_and_cancel_new_sessions(
    real_db_session, monkeypatch, kind
):
    module_name, method, model = KINDS[kind]
    module = importlib.import_module("src.tasks." + module_name)
    factory = async_sessionmaker(real_db_session.bind, expire_on_commit=False)
    domain = "fresh-" + uuid4().hex + ".com"

    @asynccontextmanager
    async def transaction():
        async with factory() as s, s.begin():
            yield s

    monkeypatch.setattr(module, "get_session", transaction)
    lookup = create_autospec(getattr(module, method), return_value=result(kind, domain))
    monkeypatch.setattr(module, method, lookup)
    redis = create_autospec(Redis, instance=True)
    redis.set = AsyncMock(spec=Redis.set, return_value=True)
    redis.delete = AsyncMock(spec=Redis.delete, return_value=1)
    redis.eval = AsyncMock(spec=Redis.eval, return_value=1)
    redis.smembers = AsyncMock(spec=Redis.smembers, return_value=set())
    if kind == "email_intel":
        # Redis.get is a synchronous wrapper returning an awaitable. Model
        # the nonce stored by the real worker's preceding SET, not a bare Mock.
        async def stored_nonce(key: str) -> str:
            assert key == "email_intel_check_in_progress:" + domain
            return redis.set.await_args.args[1]

        redis.get = AsyncMock(spec=Redis.get, side_effect=stored_nonce)
    queue = create_autospec(ArqRedis, instance=True)
    ctx = {
        "sync_redis": redis,
        "redis": queue,
        "bot": create_autospec(Bot, instance=True),
        "limits": Limits(),
    }
    worker = getattr(module, module_name)
    try:
        # Missing row first failure must persist for every path that supports it;
        # WHOIS is ensured by subscription creation before a durable dispatch.
        if kind == "whois":
            async with factory() as s:
                s.add(WhoisCache(domain=domain))
                await s.commit()
        lookup.return_value = result(kind, domain, True)
        await worker(ctx, domain)
        async with factory() as s:
            first = await s.get(model, domain)
            assert (
                first.last_result_code
                == {
                    "whois": "timeout",
                    "dns": "partial",
                    "ssl": "no_https",
                    "email_intel": "partial",
                }[kind]
            )
            assert (
                observation(first, kind, domain, now=datetime.now(UTC)).last_attempt_at is not None
            )
        lookup.return_value = result(kind, domain)
        await worker(ctx, domain)
        async with factory() as s:
            good = await s.get(model, domain)
            good_time = (
                good.last_successful_fetch_at if kind == "whois" else good.last_successful_check_at
            )
            assert good.last_result_code == "ok" and good_time
        lookup.return_value = result(kind, domain, True)
        await worker(ctx, domain)
        async with factory() as s:
            bad = await s.get(model, domain)
            dto = observation(bad, kind, domain, now=datetime.now(UTC))
            assert dto.last_success_at == good_time and dto.last_attempt_at >= good_time
            assert (
                dto.state
                == {
                    "whois": "stale",
                    "dns": "partial",
                    "ssl": "negative",
                    "email_intel": "partial",
                }[kind]
            )
            if kind == "ssl":
                assert bad.has_certificate is True
            if kind == "email_intel":
                assert bad.fetched_at == good_time
            before = (bad.last_result_code, dto.last_attempt_at)
        lookup.side_effect = asyncio.CancelledError()
        with pytest.raises(asyncio.CancelledError):
            await worker(ctx, domain)
        async with factory() as s:
            cancelled = await s.get(model, domain)
            assert (
                cancelled.last_result_code,
                observation(cancelled, kind, domain, now=datetime.now(UTC)).last_attempt_at,
            ) == before
        lookup.side_effect = None
        lookup.return_value = result(kind, domain)
        repo_class = {
            "whois": WhoisCacheRepository,
            "dns": DNSCacheRepository,
            "ssl": SSLCacheRepository,
            "email_intel": EmailIntelCacheRepository,
        }[kind]
        real_upsert = repo_class.upsert

        async def fail_after_sql(self, target, **fields):
            await real_upsert(self, target, **fields)
            raise RuntimeError("synthetic failure after result SQL")

        with monkeypatch.context() as scoped:
            scoped.setattr(
                repo_class, "upsert", create_autospec(real_upsert, side_effect=fail_after_sql)
            )
            with pytest.raises(RuntimeError, match="after result SQL"):
                await worker(ctx, domain)
        async with factory() as s:
            rolled_back = await s.get(model, domain)
            assert (
                rolled_back.last_result_code,
                observation(rolled_back, kind, domain, now=datetime.now(UTC)).last_attempt_at,
            ) == before
        await worker(ctx, domain)
        async with factory() as s:
            recovered = await s.get(model, domain)
            assert (
                recovered.last_result_code == "ok"
                and recovered.fail_count == 0
                and recovered.last_error is None
            )
        if kind == "whois":
            lookup.return_value = result(kind, domain, True)
            await worker(ctx, domain, receipt=Receipt(uuid4(), 1, uuid4(), domain))
            async with factory() as s:
                assert (await s.get(model, domain)).last_result_code == "ok"
    finally:
        async with factory() as s:
            await s.execute(delete(model).where(model.domain == domain))
            await s.commit()


@pytest.mark.parametrize("size", [1, 50, 200])
async def test_one_added_indexed_own_intent_query_for_each_page_size(real_db_session, size):
    s = real_db_session
    user = await UserRepository(s).create(5_000_000 + int(uuid4().hex[:6], 16))
    now = datetime.now(UTC)
    await s.execute(
        insert(UserDomain),
        [
            {
                "user_id": user.id,
                "domain": f"fresh-{user.id}-{i}.com",
                "registrable_domain": f"fresh-{user.id}-{i}.com",
            }
            for i in range(size)
        ],
    )
    await s.commit()
    statements = []

    def capture(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    try:
        async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
            event.listen(fresh.bind.sync_engine, "before_cursor_execute", capture)
            try:
                value = await portfolio_page(fresh, user.id, PortfolioQuery(limit=size), now)
            finally:
                event.remove(fresh.bind.sync_engine, "before_cursor_execute", capture)
        assert len(value["items"]) == size and value["total"] == size
        assert len(statements) == 8
        jobs = [q for q in statements if "whois_check_intents" in q]
        assert (
            len(jobs) == 1 and "tracked_id IN (" in jobs[0] and "user_domains.user_id =" in jobs[0]
        )
    finally:
        await UserRepository(s).delete(user.id)
        await s.commit()


async def test_migration_roundtrip_checks_null_and_rollback_reenable(integration_postgres_url):
    """Use a separate disposable DB so global integration fixtures never downgrade."""
    admin = create_async_engine(integration_postgres_url, isolation_level="AUTOCOMMIT")
    name = "freshness_test_" + uuid4().hex
    url = admin.url.set(database=name)
    env = os.environ.copy()
    env["POSTGRES_DB"] = name

    async def migrate(target, operation="upgrade"):
        result = await asyncio.to_thread(
            subprocess.run,
            [sys.executable, "-m", "alembic", operation, target],
            env=env,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, result.stderr

    async with admin.connect() as c:
        await c.execute(text(f'CREATE DATABASE "{name}"'))
    engine = create_async_engine(url)
    try:
        await migrate("20261210_whois_intents")
        async with engine.begin() as c:
            for table, attempt, success in [
                ("whois_cache", "fetched_at", "last_successful_fetch_at"),
                ("dns_cache", "last_checked_at", "last_successful_check_at"),
                ("ssl_cache", "last_checked_at", "last_successful_check_at"),
                ("email_intel_cache", "fetched_at", "last_successful_check_at"),
            ]:
                await c.execute(
                    text(
                        f"INSERT INTO {table}(domain,{attempt},{success}) VALUES ('fresh.example.com','2026-01-01Z','2026-01-01Z')"
                    )
                )
        await migrate("head")
        async with engine.begin() as c:
            for table in ("whois_cache", "dns_cache", "ssl_cache", "email_intel_cache"):
                assert (
                    await c.execute(text(f"SELECT last_result_code FROM {table}"))
                ).scalar_one() is None
                for invalid in [
                    "last_result_code='invalid'",
                    "last_result_code='ok',"
                    + (
                        "last_successful_fetch_at"
                        if table == "whois_cache"
                        else "last_successful_check_at"
                    )
                    + "=NULL",
                ]:
                    from sqlalchemy.exc import IntegrityError

                    with pytest.raises(IntegrityError):
                        async with c.begin_nested():
                            await c.execute(text(f"UPDATE {table} SET {invalid}"))
            # New writer, then old-writer mutation: metadata must be invalidated before re-enable.
            await c.execute(
                text(
                    "UPDATE email_intel_cache SET last_result_code='ok',last_attempt_at=fetched_at"
                )
            )
            await c.execute(
                text("UPDATE email_intel_cache SET last_error='old writer error',fail_count=1")
            )
            for table in ("whois_cache", "dns_cache", "ssl_cache", "email_intel_cache"):
                await c.execute(
                    text(
                        f"UPDATE {table} SET last_result_code=NULL"
                        + (",last_attempt_at=NULL" if table == "email_intel_cache" else "")
                    )
                )
            assert (
                await c.execute(
                    text(
                        "SELECT fetched_at=last_successful_check_at AND last_attempt_at IS NULL AND last_result_code IS NULL FROM email_intel_cache"
                    )
                )
            ).scalar_one() is True
        await migrate("20261210_whois_intents", "downgrade")
        await migrate("head")
        async with engine.connect() as c:
            columns = (
                await c.execute(
                    text(
                        "SELECT is_nullable,column_default FROM information_schema.columns WHERE column_name IN ('last_result_code','last_attempt_at')"
                    )
                )
            ).all()
            assert len(columns) == 5 and all(
                nullable == "YES" and default is None for nullable, default in columns
            )
            assert (
                await c.execute(text("SELECT last_successful_fetch_at FROM whois_cache"))
            ).scalar_one().year == 2026
    finally:
        await engine.dispose()
        async with admin.connect() as c:
            await c.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))
        await admin.dispose()


async def test_real_pending_hint_is_own_subscription_and_terminal_is_not_work(real_db_session):
    s = real_db_session
    base = "fresh-" + uuid4().hex + ".com"
    user = await UserRepository(s).create(6_000_000 + int(uuid4().hex[:6], 16))
    other = await UserRepository(s).create(30_000_000 + int(uuid4().hex[:6], 16))
    try:
        await WhoisCacheRepository(s).upsert(base)
        own = await DomainRepository(s).add_created(user.id, "child." + base)
        foreign = await DomainRepository(s).add_created(other.id, "child." + base)
        own_intent = await WhoisIntentRepository(s).stage_created(own, "webapp_add")
        await WhoisIntentRepository(s).stage_created(foreign, "webapp_add")
        await s.commit()
        async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
            repo = WebAppPortfolioRepository(fresh)
            assert await repo.pending_tracked(user.id, [own.id, foreign.id, 999999999]) == {own.id}
            assert await repo.pending_tracked(other.id, [own.id, foreign.id]) == {foreign.id}
        from sqlalchemy import update

        from src.db.models import WhoisCheckIntent

        await s.execute(
            update(WhoisCheckIntent)
            .where(WhoisCheckIntent.id == own_intent)
            .values(state="canceled", finished_at=datetime.now(UTC))
        )
        await s.commit()
        async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
            assert (
                await WebAppPortfolioRepository(fresh).pending_tracked(
                    user.id, [own.id, foreign.id]
                )
                == set()
            )
    finally:
        await UserRepository(s).delete(user.id)
        await UserRepository(s).delete(other.id)
        await s.execute(delete(WhoisCache).where(WhoisCache.domain == base))
        await s.commit()


@pytest.mark.parametrize("mounted", [False, True])
async def test_real_pg_signed_factories_redis_admission_readonly_parent_and_pending(
    real_db_session, real_redis, monkeypatch, mounted
):
    from src.bot.webapp import api
    from src.db.models import User
    from src.services.whois_facade import WhoisFacade
    from tests.webapp_rate_helpers import signed_client

    s = real_db_session
    uid = 500_000_000 + int(uuid4().hex[:8], 16)
    name = "fresh-" + uuid4().hex + ".com"
    user = User(id=uid, telegram_id=uid + 1000, language="en", timezone="Europe/Berlin")
    other = User(id=uid + 1, telegram_id=uid + 1001, language="ru", timezone="UTC")
    s.add_all([user, other])
    await s.flush()
    stamp = datetime.now(UTC) - timedelta(hours=1)
    await WhoisCacheRepository(s).upsert(
        name,
        fetched_at=stamp,
        last_successful_fetch_at=stamp,
        last_result_code="ok",
        next_check_at=stamp + timedelta(days=1),
    )
    own = await DomainRepository(s).add_created(uid, "child." + name)
    foreign = await DomainRepository(s).add_created(uid + 1, "child." + name)
    await WhoisIntentRepository(s).stage_created(own, "webapp_add")
    await WhoisIntentRepository(s).stage_created(foreign, "webapp_add")
    await s.commit()
    factory = async_sessionmaker(s.bind, expire_on_commit=False)

    @asynccontextmanager
    async def transaction():
        async with factory() as fresh, fresh.begin():
            yield fresh

    lookup = create_autospec(
        WhoisFacade.get_or_fetch, side_effect=AssertionError("read must not lookup")
    )
    try:
        async with signed_client(monkeypatch, mounted, redis=real_redis, user_id=uid) as (
            client,
            prefix,
            headers,
            users,
            _,
            queue,
            audit,
        ):
            users.get_by_telegram_id.return_value = user
            monkeypatch.setattr(api, "get_session", transaction)
            monkeypatch.setattr(WhoisFacade, "get_or_fetch", lookup)
            for path in [f"/domain/{own.id}", "/portfolio", "/dashboard"]:
                response = await client.get(prefix + path, headers=headers)
                assert response.status == 200
                body = await response.json()
                if path.startswith("/domain/"):
                    value = body
                elif path == "/portfolio":
                    value = body["items"][0]
                else:
                    value = body["topRisks"][0]
                f = value["freshness"]
                assert f["displayTimezone"] == "Europe/Berlin"
                assert f["whois"]["target"] == name and f["dns"]["target"] == "child." + name
                assert (
                    f["whois"]["lastSuccessAt"] == f["whois"]["lastAttemptAt"]
                    and f["whois"]["work"] == "pending"
                )
                assert f["whois"]["state"] == "available" and f["dns"]["state"] == "never"
            assert (
                await client.get(prefix + f"/domain/{foreign.id}", headers=headers)
            ).status == 404
            assert (await client.get(prefix + f"/domain/{own.id}")).status == 401
            lookup.assert_not_awaited()
            queue.enqueue_job.assert_not_awaited()
            audit.assert_not_awaited()
        async with factory() as fresh:
            stored = await fresh.get(WhoisCache, name)
            assert stored.fetched_at == stamp and stored.last_result_code == "ok"
    finally:
        await s.rollback()
        await UserRepository(s).delete(uid)
        await UserRepository(s).delete(uid + 1)
        await s.execute(delete(WhoisCache).where(WhoisCache.domain == name))
        await s.commit()
