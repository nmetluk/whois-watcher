"""Small real PostgreSQL import/query-shape gates; no wall-clock/load thresholds."""

import asyncio
from collections import Counter
from contextlib import asynccontextmanager, contextmanager
from datetime import UTC, datetime, timedelta
from unittest.mock import create_autospec
from uuid import uuid4

import pytest
from arq import create_pool
from arq.connections import RedisSettings
from redis.asyncio import Redis
from sqlalchemy import delete, event, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.bot.webapp import api
from src.config.limits import Limits
from src.db.models import User, UserDomain, WhoisCache, WhoisCheckIntent, Wishlist
from src.db.repositories import (
    DomainRepository,
    GroupRepository,
    UserRepository,
    WhoisCacheRepository,
    WishlistRepository,
)
from src.db.repositories.whois_intents import WhoisIntentRepository
from src.services.csv_io import parse_domain_file
from src.services.domains import DomainService
from src.services.webapp_transfer import import_portfolio
from src.services.whois_facade import WhoisFacade
from tests.webapp_rate_helpers import signed_client

pytestmark = pytest.mark.arq


@pytest.fixture
async def batch(real_db_session, integration_redis_url, monkeypatch):
    maker = async_sessionmaker(real_db_session.bind, expire_on_commit=False, autoflush=False)
    user = await UserRepository(real_db_session).create(int(uuid4().hex[:12], 16))
    other = await UserRepository(real_db_session).create(int(uuid4().hex[:12], 16))
    await real_db_session.commit()
    queue = await create_pool(RedisSettings.from_dsn(integration_redis_url))
    queue.default_queue_name = "ww-import-batch:" + uuid4().hex

    @asynccontextmanager
    async def tx():
        async with maker() as session:
            try:
                yield session
                await session.commit()
            except BaseException:
                await session.rollback()
                raise

    monkeypatch.setattr(api, "get_whois_mutation_session", tx)
    try:
        yield tx, user, other, queue, real_db_session.bind
    finally:
        async with tx() as session:
            targets = set(
                (
                    await session.scalars(
                        select(UserDomain.registrable_domain).where(
                            UserDomain.user_id.in_([user.id, other.id])
                        )
                    )
                ).all()
            )
            targets.update(
                (
                    await session.scalars(
                        select(Wishlist.registrable_domain).where(
                            Wishlist.user_id.in_([user.id, other.id])
                        )
                    )
                ).all()
            )
            intents = list(
                (
                    await session.scalars(
                        select(WhoisCheckIntent.id).where(
                            WhoisCheckIntent.tracked_id.in_(
                                select(UserDomain.id).where(
                                    UserDomain.user_id.in_([user.id, other.id])
                                )
                            )
                        )
                    )
                ).all()
            )
            await session.execute(delete(User).where(User.id.in_([user.id, other.id])))
            await session.execute(delete(WhoisCache).where(WhoisCache.domain.in_(targets)))
        for identity in intents:
            for epoch in range(2):
                jid = f"ww-whois-intent:{identity.hex}:{epoch}"
                await queue.delete("arq:job:" + jid, "arq:result:" + jid, "arq:in-progress:" + jid)
        await queue.delete(queue.default_queue_name)
        keys = [key async for key in queue.scan_iter(f"webapp:rate:v1:{user.id}:*")]
        if keys:
            await queue.delete(*keys)
        await queue.aclose()


def service(session, queue, limits):
    cache = WhoisCacheRepository(session)
    return DomainService(
        domain_repo=DomainRepository(session),
        cache_repo=cache,
        facade=WhoisFacade(cache, queue, limits),
        limits=limits,
        intents=WhoisIntentRepository(session),
        source="webapp_import",
    )


@contextmanager
def sql_capture(engine):
    statements = []

    def record(conn, cursor, statement, parameters, context, executemany):
        sql = " ".join(statement.upper().split())
        if sql != "SELECT 1":
            statements.append((sql, len(parameters), executemany))

    event.listen(engine.sync_engine, "before_cursor_execute", record)
    try:
        yield statements
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", record)


@pytest.mark.parametrize("size", [1, 3, 4, 5, 8, 9])
async def test_service_sql_growth_at_chunk_boundary_not_each_row(batch, size):
    tx, user, _, queue, engine = batch
    cap = 4
    limits = Limits(webapp_import_chunk_size=cap, max_domains_per_user=100)
    names = [f"count-{user.id}-{i}.com" for i in range(size)]
    async with tx() as session:
        await session.connection()  # Pool/driver setup outside business count.
        with sql_capture(engine) as calls:
            result = await import_portfolio(
                service(session, queue, limits),
                user,
                parse_domain_file("\n".join(names).encode(), 100),
            )
        assert result["added_pending"] == result["imported"] == size
    chunks = (size + cap - 1) // cap
    shape = Counter(sql.split()[0] for sql, _, _ in calls)
    assert len(calls) == 2 + 5 * chunks  # one lock/count; one bounded read/write set per chunk
    assert shape == {"SELECT": 2 + 2 * chunks, "INSERT": 3 * chunks}
    assert sum("FOR UPDATE" in sql for sql, _, _ in calls) == 1
    assert sum("COUNT(*)" in sql and "USER_DOMAINS" in sql for sql, _, _ in calls) == 1
    assert all(params <= 4 * cap for _, params, _ in calls)
    assert all("REFRESH" not in sql for sql, _, _ in calls)
    assert await queue.zcard(queue.default_queue_name) == 0
    async with tx() as fresh:
        rows = list(
            (await fresh.scalars(select(UserDomain).where(UserDomain.user_id == user.id))).all()
        )
        intents = list(
            (
                await fresh.scalars(
                    select(WhoisCheckIntent).where(
                        WhoisCheckIntent.tracked_id.in_([r.id for r in rows])
                    )
                )
            ).all()
        )
        assert len(rows) == len(intents) == size
        assert {i.tracked_id for i in intents} == {r.id for r in rows}


@pytest.mark.parametrize("mounted", [False, True])
@pytest.mark.parametrize("size", [1, 4, 5])
async def test_signed_import_real_admission_same_bounded_sql_shape(
    batch, monkeypatch, mounted, size
):
    tx, user, _, queue, engine = batch
    limits = Limits(webapp_import_chunk_size=4, max_domains_per_user=100)
    redis = Redis(connection_pool=queue.connection_pool)
    names = [f"http-{user.id}-{i}.com" for i in range(size)]
    async with signed_client(monkeypatch, mounted, redis=redis, limits=limits, user_id=user.id) as (
        client,
        prefix,
        headers,
        _,
        _business,
        _,
        _audit,
    ):
        monkeypatch.setattr(api, "get_whois_mutation_session", tx)
        with sql_capture(engine) as calls:
            response = await client.post(
                prefix + "/import", json={"text": "\n".join(names)}, headers=headers
            )
        assert response.status == 200
        body = await response.json()
        assert body["added_pending"] == body["imported"] == body["total"] == size
    assert len(calls) == 2 + 5 * ((size + 3) // 4)
    assert await queue.get(f"webapp:rate:v1:{user.id}:write") is not None
    assert await queue.zcard(queue.default_queue_name) == 0


async def test_mixed_cache_idn_same_parent_order_quota_and_preserved_rows(batch):
    tx, user, other, queue, _ = batch
    parent = f"mixed-{user.id}.com"
    old = "existing." + parent
    async with tx() as session:
        row = await DomainRepository(session).add(user.id, old, note="SYNTHETIC PRIVATE NOTE")
        row.notify_expiry = False
        row.notify_days = [99, 2]
        did = row.id
        group = await GroupRepository(session).create(user.id, name="Kept", kind="personal")
        await GroupRepository(session).attach(user.id, group.id, did)
        gid = group.id
        await WishlistRepository(session).add(user.id, "first." + parent)
        await DomainRepository(session).add(other.id, "foreign." + parent)
        await WhoisCacheRepository(session).upsert(
            parent, registrar="Kept ambiguous", status=["connect"]
        )
        warm = f"warm-{user.id}.com"
        await WhoisCacheRepository(session).upsert(
            warm, expires_at=datetime.now(UTC) - timedelta(days=2), registrar="Kept stale warm"
        )
    inputs = [old, "first." + parent, "sub." + warm, "под.пример.рф", old, "last." + parent]
    parsed = parse_domain_file("\n".join([*inputs, "invalid"]).encode(), 100)
    async with tx() as session:
        result = await import_portfolio(
            service(session, queue, Limits(webapp_import_chunk_size=2, max_domains_per_user=4)),
            user,
            parsed,
        )
    assert {
        k: result[k]
        for k in [
            "added",
            "added_pending",
            "already_tracked",
            "limit_reached",
            "invalid",
            "duplicates_in_file",
            "imported",
            "total",
        ]
    } == {
        "added": 1,
        "added_pending": 2,
        "already_tracked": 1,
        "limit_reached": 1,
        "invalid": 1,
        "duplicates_in_file": 1,
        "imported": 4,
        "total": 7,
    }
    assert result["errors"][0]["position"] == 7 and result["errors"][1]["position"] == 6
    async with tx() as fresh:
        preserved = await DomainRepository(fresh).get_by_id(user.id, did)
        assert (
            preserved.note == "SYNTHETIC PRIVATE NOTE"
            and preserved.notify_expiry is False
            and preserved.notify_days == [99, 2]
        )
        assert [g.id for g in await GroupRepository(fresh).get_groups_for_domain(user.id, did)] == [
            gid
        ]
        assert await WishlistRepository(fresh).exists(user.id, "first." + parent)
        assert await DomainRepository(fresh).get_for_user(other.id, "foreign." + parent) is not None
        assert await DomainRepository(fresh).get_for_user(user.id, "last." + parent) is None
        assert (await WhoisCacheRepository(fresh).get(parent)).registrar == "Kept ambiguous"
        own = list(
            (await fresh.scalars(select(UserDomain).where(UserDomain.user_id == user.id))).all()
        )
        intents = list(
            (
                await fresh.scalars(
                    select(WhoisCheckIntent).where(
                        WhoisCheckIntent.tracked_id.in_([r.id for r in own])
                    )
                )
            ).all()
        )
        assert len(own) == 4 and len(intents) == 2 and len({i.id for i in intents}) == 2
        assert {i.target_domain for i in intents} == {parent, "xn--e1afmkfd.xn--p1ai"}


async def test_205_records_and_exhausted_duplicates_before_limit(batch):
    tx, user, _, queue, _ = batch
    names = [f"portfolio-{user.id}-{i}.com" for i in range(205)]
    limits = Limits(webapp_import_chunk_size=100, max_domains_per_user=205)
    async with tx() as session:
        result = await import_portfolio(
            service(session, queue, limits), user, parse_domain_file("\n".join(names).encode(), 300)
        )
    assert result["added_pending"] == 205
    async with tx() as session:
        again = await import_portfolio(
            service(session, queue, Limits(webapp_import_chunk_size=100, max_domains_per_user=1)),
            user,
            parse_domain_file("\n".join([*names, "new-last.com"]).encode(), 300),
        )
    assert (
        again["already_tracked"] == 205 and again["limit_reached"] == 1 and again["imported"] == 205
    )
    async with tx() as fresh:
        assert await DomainRepository(fresh).count_by_user(user.id) == 205
        assert (
            await fresh.scalar(
                select(func.count())
                .select_from(WhoisCheckIntent)
                .where(
                    WhoisCheckIntent.tracked_id.in_(
                        select(UserDomain.id).where(UserDomain.user_id == user.id)
                    )
                )
            )
            == 205
        )


async def test_concurrent_imports_and_single_add_share_quota_without_duplicate_intents(batch):
    tx, user, _, queue, _ = batch
    limits = Limits(webapp_import_chunk_size=2, max_domains_per_user=3)
    names = [f"race-{user.id}-{i}.com" for i in range(4)]

    async def importing(order):
        async with tx() as session:
            return await import_portfolio(
                service(session, queue, limits),
                user,
                parse_domain_file("\n".join(order).encode(), 100),
            )

    async def adding():
        async with tx() as session:
            return await service(session, queue, limits).add_for_user(
                user_id=user.id, notify_days=[30], domain_input=names[0]
            )

    first, second, single = await asyncio.gather(
        importing(names), importing(list(reversed(names))), adding()
    )
    assert (
        first["added_pending"] + second["added_pending"] + int(single.status == "added_pending")
        == 3
    )
    async with tx() as fresh:
        rows = list(
            (await fresh.scalars(select(UserDomain).where(UserDomain.user_id == user.id))).all()
        )
        intents = list(
            (
                await fresh.scalars(
                    select(WhoisCheckIntent).where(
                        WhoisCheckIntent.tracked_id.in_([r.id for r in rows])
                    )
                )
            ).all()
        )
        assert len(rows) == len(intents) == 3
        assert len({r.domain for r in rows}) == 3 and len({i.tracked_id for i in intents}) == 3
    assert await queue.zcard(queue.default_queue_name) == 0


async def test_same_parent_originals_never_coalesce_intents_and_foreign_wishlist_independent(batch):
    tx, user, other, queue, _ = batch
    parent = f"shared-{user.id}.com"
    names = ["a." + parent, "b." + parent, "под.пример.рф", "другой.пример.рф"]
    async with tx() as session:
        foreign = await DomainRepository(session).add(
            other.id, names[0], note="SYNTHETIC FOREIGN NOTE"
        )
        foreign_id = foreign.id
        await WishlistRepository(session).add(user.id, names[0])
    async with tx() as session:
        result = await import_portfolio(
            service(session, queue, Limits(webapp_import_chunk_size=3)),
            user,
            parse_domain_file("\n".join(names).encode(), 100),
        )
    assert result["added_pending"] == 4 and result["already_tracked"] == 0
    async with tx() as fresh:
        rows = list(
            (await fresh.scalars(select(UserDomain).where(UserDomain.user_id == user.id))).all()
        )
        intents = list(
            (
                await fresh.scalars(
                    select(WhoisCheckIntent).where(
                        WhoisCheckIntent.tracked_id.in_([r.id for r in rows])
                    )
                )
            ).all()
        )
        assert len(rows) == len(intents) == 4 and len({i.id for i in intents}) == 4
        assert Counter(i.target_domain for i in intents) == {parent: 2, "xn--e1afmkfd.xn--p1ai": 2}
        assert {i.tracked_id for i in intents} == {r.id for r in rows}
        assert (
            await DomainRepository(fresh).get_by_id(other.id, foreign_id)
        ).note == "SYNTHETIC FOREIGN NOTE"
        assert await WishlistRepository(fresh).exists(user.id, names[0])


async def test_failure_after_first_chunk_rolls_back_real_rows_cache_and_intents(batch, monkeypatch):
    tx, user, _, queue, _ = batch
    names = [f"rollback-{user.id}-{i}.com" for i in range(3)]
    original = WhoisIntentRepository.stage_tracked_many
    calls = 0

    async def broken(repository, rows, source):
        nonlocal calls
        result = await original(repository, rows, source)
        calls += 1
        if calls == 2:
            raise RuntimeError("synthetic failure after staged first chunk")
        return result

    monkeypatch.setattr(WhoisIntentRepository, "stage_tracked_many", broken)
    with pytest.raises(RuntimeError, match="synthetic failure"):
        async with tx() as session:
            await import_portfolio(
                service(session, queue, Limits(webapp_import_chunk_size=1)),
                user,
                parse_domain_file("\n".join(names).encode(), 100),
            )
    assert calls == 2
    async with tx() as fresh:
        assert await DomainRepository(fresh).count_by_user(user.id) == 0
        assert not list(
            (await fresh.scalars(select(WhoisCache).where(WhoisCache.domain.in_(names)))).all()
        )
        assert (
            await fresh.scalar(
                select(func.count())
                .select_from(WhoisCheckIntent)
                .where(WhoisCheckIntent.target_domain.in_(names))
            )
            == 0
        )
    assert await queue.zcard(queue.default_queue_name) == 0


@pytest.mark.parametrize("mounted", [False, True])
async def test_import_actual_commit_lost_reply_and_explicit_duplicate_retry(
    batch, monkeypatch, mounted
):
    from src.db import mutation_session

    tx, user, _, queue, engine = batch
    lost = [False]

    class LostReplySession(AsyncSession):
        async def commit(self):
            await super().commit()
            if not lost[0]:
                lost[0] = True
                raise ConnectionError("synthetic lost COMMIT reply")

    maker = async_sessionmaker(
        engine, class_=LostReplySession, expire_on_commit=False, autoflush=False
    )
    monkeypatch.setattr(mutation_session, "_get_sessionmaker", lambda: maker)
    names = [f"unknown-{user.id}-{i}.com" for i in range(2)]
    limits = Limits(webapp_import_chunk_size=1)
    redis = Redis(connection_pool=queue.connection_pool)
    async with signed_client(monkeypatch, mounted, redis=redis, limits=limits, user_id=user.id) as (
        client,
        prefix,
        headers,
        _,
        _,
        _,
        _,
    ):
        monkeypatch.setattr(
            api, "get_whois_mutation_session", mutation_session.get_whois_mutation_session
        )
        response = await client.post(
            prefix + "/import", json={"text": "\n".join(names)}, headers=headers
        )
        assert response.status == 503 and await response.json() == {"error": "commit_unknown"}
        async with tx() as fresh:
            rows = list(
                (await fresh.scalars(select(UserDomain).where(UserDomain.user_id == user.id))).all()
            )
            identities = set(
                (
                    await fresh.scalars(
                        select(WhoisCheckIntent.id).where(
                            WhoisCheckIntent.tracked_id.in_([r.id for r in rows])
                        )
                    )
                ).all()
            )
            assert len(rows) == len(identities) == 2
        response = await client.post(
            prefix + "/import", json={"text": "\n".join(names)}, headers=headers
        )
        assert response.status == 200
        result = await response.json()
        assert result["already_tracked"] == result["imported"] == 2
        assert result["added"] == result["added_pending"] == 0
    async with tx() as fresh:
        assert (
            set(
                (
                    await fresh.scalars(
                        select(WhoisCheckIntent.id).where(
                            WhoisCheckIntent.tracked_id.in_(
                                select(UserDomain.id).where(UserDomain.user_id == user.id)
                            )
                        )
                    )
                ).all()
            )
            == identities
        )
    assert await queue.zcard(queue.default_queue_name) == 0


@pytest.mark.parametrize("committed", [False, True])
async def test_batch_commit_cancellation_remains_cancellation_with_actual_outcome(
    batch, monkeypatch, committed
):
    from src.db import mutation_session

    tx, user, _, queue, engine = batch
    original = asyncio.CancelledError("source during import commit")

    class CancelSession(AsyncSession):
        async def commit(self):
            if committed:
                await super().commit()
            raise original

    maker = async_sessionmaker(
        engine, class_=CancelSession, expire_on_commit=False, autoflush=False
    )
    monkeypatch.setattr(mutation_session, "_get_sessionmaker", lambda: maker)
    names = [f"cancel-{user.id}-{i}.com" for i in range(2)]
    with pytest.raises(asyncio.CancelledError) as caught:
        async with mutation_session.get_whois_mutation_session() as session:
            await import_portfolio(
                service(session, queue, Limits(webapp_import_chunk_size=1)),
                user,
                parse_domain_file("\n".join(names).encode(), 100),
            )
    assert caught.value is original
    async with tx() as fresh:
        assert await DomainRepository(fresh).count_by_user(user.id) == (2 if committed else 0)
        assert await fresh.scalar(
            select(func.count())
            .select_from(WhoisCheckIntent)
            .where(WhoisCheckIntent.target_domain.in_(names))
        ) == (2 if committed else 0)
    assert await queue.zcard(queue.default_queue_name) == 0


async def test_publisher_invisible_before_commit_actual_arq_jobs_and_consumer_receipts(
    batch, monkeypatch
):
    from aiogram import Bot
    from arq.jobs import Job
    from arq.worker import Worker

    from src.services import whois_intent_publisher as publisher
    from src.tasks import check_domain as check
    from src.tasks import whois_intents as consumer
    from src.whois.types import WhoisData

    tx, user, _, queue, _ = batch
    cfg = Limits(webapp_import_chunk_size=1)
    names = [f"published-{user.id}-{i}.com" for i in range(2)]
    monkeypatch.setattr(publisher, "get_session", tx)
    monkeypatch.setattr(consumer, "get_session", tx)
    monkeypatch.setattr(check, "get_session", tx)
    monkeypatch.setattr(
        check,
        "lookup_domain",
        create_autospec(
            check.lookup_domain,
            side_effect=lambda domain: WhoisData(
                domain=domain, is_registered=True, registrar="Offline Registry"
            ),
        ),
    )
    async with tx() as writer:
        summary = await import_portfolio(
            service(writer, queue, cfg), user, parse_domain_file("\n".join(names).encode(), 100)
        )
        assert summary["added_pending"] == 2
        async with tx() as observer:
            assert await WhoisIntentRepository(observer).claim_general(20, cfg) == []
        assert await queue.zcard(queue.default_queue_name) == 0
    async with tx() as fresh:
        rows = list(
            (await fresh.scalars(select(UserDomain).where(UserDomain.user_id == user.id))).all()
        )
        intents = list(
            (
                await fresh.scalars(
                    select(WhoisCheckIntent).where(
                        WhoisCheckIntent.tracked_id.in_([r.id for r in rows])
                    )
                )
            ).all()
        )
    assert await publisher.publish_tick(queue, cfg) == 2
    for intent in intents:
        job = Job(f"ww-whois-intent:{intent.id.hex}:0", queue, _queue_name=queue.default_queue_name)
        assert (await job.info()).args == (str(intent.id), 0)
    worker = Worker(
        [consumer.check_domain_intent],
        redis_pool=queue,
        queue_name=queue.default_queue_name,
        burst=True,
        handle_signals=False,
        keep_result=600,
        ctx={
            "limits": cfg,
            "sync_redis": Redis(connection_pool=queue.connection_pool),
            "bot": create_autospec(Bot, instance=True),
        },
    )
    try:
        await worker.async_run()
        assert worker.jobs_complete == 2 and worker.jobs_failed == 0
        async with tx() as fresh:
            stored = list(
                (
                    await fresh.scalars(
                        select(WhoisCheckIntent).where(
                            WhoisCheckIntent.id.in_([i.id for i in intents])
                        )
                    )
                ).all()
            )
            assert all(i.state == "completed" and i.outcome == "lookup_success" for i in stored)
    finally:
        with pytest.warns(DeprecationWarning, match="deprecated close"):
            await worker.close()
