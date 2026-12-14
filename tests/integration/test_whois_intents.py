"""Bounded durable-intent protocol checks on own PostgreSQL/Redis/ARQ.

Clock boundaries are advanced in SQL, never by timing races or external lookups.
"""

from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from unittest.mock import create_autospec
from uuid import uuid4

import pytest
from arq import create_pool
from arq.connections import RedisSettings
from arq.jobs import Job
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.config.limits import Limits
from src.db.models import (
    User,
    UserDomain,
    WhoisCache,
    WhoisCheckDownloadBatch,
    WhoisCheckIntent,
    Wishlist,
)
from src.db.repositories import (
    DomainRepository,
    UserRepository,
    WhoisCacheRepository,
    WishlistRepository,
)
from src.db.repositories.observations import ObservationRepository
from src.db.repositories.whois_intents import WhoisIntentRepository
from src.services import whois_intent_publisher as publisher
from src.services.domains import DomainService
from src.services.webapp_wishlist import WishlistMutationService
from src.services.whois_facade import WhoisFacade
from src.tasks import whois_intents as consumer

pytestmark = pytest.mark.arq


@pytest.fixture
async def protocol(real_db_session, integration_redis_url, monkeypatch):
    maker = async_sessionmaker(real_db_session.bind, expire_on_commit=False, autoflush=False)
    user = await UserRepository(real_db_session).create(int(uuid4().hex[:12], 16))
    await real_db_session.commit()
    queue = await create_pool(RedisSettings.from_dsn(integration_redis_url))
    queue.default_queue_name = "ww-intent-test:" + uuid4().hex
    limits = Limits()

    @asynccontextmanager
    async def transaction():
        async with maker() as session:
            try:
                yield session
                await session.commit()
            except BaseException:
                await session.rollback()
                raise

    monkeypatch.setattr(publisher, "get_session", transaction)
    monkeypatch.setattr(consumer, "get_session", transaction)
    try:
        yield transaction, user, queue, limits
    finally:
        async with transaction() as session:
            batch_ids = list(
                (
                    await session.scalars(
                        select(WhoisCheckIntent.download_batch_id).where(
                            WhoisCheckIntent.tracked_id.in_(
                                select(UserDomain.id).where(UserDomain.user_id == user.id)
                            )
                        )
                    )
                ).all()
            )
            ids = list(
                (
                    await session.scalars(
                        select(WhoisCheckIntent.id).where(
                            (
                                WhoisCheckIntent.tracked_id.in_(
                                    select(UserDomain.id).where(UserDomain.user_id == user.id)
                                )
                            )
                            | (
                                WhoisCheckIntent.wishlist_id.in_(
                                    select(Wishlist.id).where(Wishlist.user_id == user.id)
                                )
                            )
                        )
                    )
                ).all()
            )
            await session.execute(delete(User).where(User.id == user.id))
            await session.execute(
                delete(WhoisCheckDownloadBatch).where(
                    WhoisCheckDownloadBatch.id.in_([b for b in batch_ids if b])
                )
            )
        for identity in ids:
            for epoch in range(4):
                jid = f"ww-whois-intent:{identity.hex}:{epoch}"
                await queue.delete("arq:job:" + jid, "arq:result:" + jid, "arq:in-progress:" + jid)
        await queue.delete(queue.default_queue_name)
        await queue.aclose()


async def stage(transaction, user, queue, limits, names, *, download=False):
    async with transaction() as session:
        domains, cache, intents = (
            DomainRepository(session),
            WhoisCacheRepository(session),
            WhoisIntentRepository(session),
        )
        if download:
            rows = await domains.bulk_add_created(user.id, names)
            by_name = {r.domain: r for r in rows}
            await cache.bulk_ensure(list(dict.fromkeys(r.registrable_domain for r in rows)))
            await intents.stage_download([by_name[n] for n in names if n in by_name])
        else:
            service = DomainService(
                domain_repo=domains,
                cache_repo=cache,
                facade=WhoisFacade(cache, queue, limits),
                limits=limits,
                intents=intents,
                source="webapp_add",
            )
            for name in names:
                assert (
                    await service.add_for_user(user_id=user.id, notify_days=[30], domain_input=name)
                ).status == "added_pending"
    async with transaction() as session:
        return list(
            (
                await session.scalars(
                    select(WhoisCheckIntent)
                    .where(
                        WhoisCheckIntent.tracked_id.in_(
                            select(UserDomain.id).where(UserDomain.user_id == user.id)
                        )
                    )
                    .order_by(WhoisCheckIntent.download_ordinal, WhoisCheckIntent.id)
                )
            ).all()
        )


async def due(transaction, identity, *, batch=False):
    async with transaction() as session:
        now = await WhoisIntentRepository(session).clock()
        await session.execute(
            update(WhoisCheckIntent)
            .where(WhoisCheckIntent.id == identity)
            .values(next_attempt_at=now - timedelta(seconds=1))
        )
        if batch:
            batch_id = await session.scalar(
                select(WhoisCheckIntent.download_batch_id).where(WhoisCheckIntent.id == identity)
            )
            await session.execute(
                update(WhoisCheckDownloadBatch)
                .where(WhoisCheckDownloadBatch.id == batch_id)
                .values(next_attempt_at=now - timedelta(seconds=1))
            )


async def test_commit_visibility_rollback_duplicate_and_parent_identity(protocol):
    tx, user, queue, cfg = protocol
    async with tx() as session:
        cache = WhoisCacheRepository(session)
        service = DomainService(
            domain_repo=DomainRepository(session),
            cache_repo=cache,
            facade=WhoisFacade(cache, queue, cfg),
            limits=cfg,
            intents=WhoisIntentRepository(session),
        )
        assert (
            await service.add_for_user(
                user_id=user.id, notify_days=[30], domain_input="SUB.пример.рф"
            )
        ).status == "added_pending"
        async with tx() as observer:
            assert (
                await observer.scalar(
                    select(func.count())
                    .select_from(WhoisCheckIntent)
                    .where(
                        WhoisCheckIntent.tracked_id.in_(
                            select(UserDomain.id).where(UserDomain.user_id == user.id)
                        )
                    )
                )
                == 0
            )
        assert await queue.zcard(queue.default_queue_name) == 0
    async with tx() as session:
        row = await session.scalar(
            select(WhoisCheckIntent)
            .join(UserDomain, WhoisCheckIntent.tracked_id == UserDomain.id)
            .where(UserDomain.user_id == user.id)
        )
        assert row.target_domain == "xn--e1afmkfd.xn--p1ai"
        service = DomainService(
            domain_repo=DomainRepository(session),
            cache_repo=WhoisCacheRepository(session),
            facade=WhoisFacade(WhoisCacheRepository(session), queue, cfg),
            limits=cfg,
            intents=WhoisIntentRepository(session),
        )
        assert (
            await service.add_for_user(
                user_id=user.id, notify_days=[30], domain_input="sub.пример.рф"
            )
        ).status == "already_tracked"
    with pytest.raises(RuntimeError, match="confirmed rollback"):
        async with tx() as session:
            cache = WhoisCacheRepository(session)
            service = DomainService(
                domain_repo=DomainRepository(session),
                cache_repo=cache,
                facade=WhoisFacade(cache, queue, cfg),
                limits=cfg,
                intents=WhoisIntentRepository(session),
            )
            await service.add_for_user(
                user_id=user.id, notify_days=[30], domain_input="rollback-intent.example"
            )
            raise RuntimeError("confirmed rollback")
    async with tx() as session:
        assert (
            await DomainRepository(session).get_for_user(user.id, "rollback-intent.example") is None
        )
        assert await WhoisCacheRepository(session).get("rollback-intent.example") is None
        assert (
            await session.scalar(
                select(func.count())
                .select_from(WhoisCheckIntent)
                .join(UserDomain, WhoisCheckIntent.tracked_id == UserDomain.id)
                .where(UserDomain.user_id == user.id)
            )
            == 1
        )
    assert await queue.zcard(queue.default_queue_name) == 0


async def test_new_warm_wishlist_always_stages_and_duplicate_before_quota(protocol):
    tx, user, queue, cfg = protocol
    async with tx() as session:
        cache = WhoisCacheRepository(session)
        await cache.upsert(
            "warm-intent.com", expires_at=datetime.now(UTC) + timedelta(days=20), registrar="Warm"
        )
        service = WishlistMutationService(
            WishlistRepository(session),
            cache,
            Limits(max_domains_per_user=1),
            queue,
            intents=WhoisIntentRepository(session),
        )
        assert (await service.add(user.id, {"domain": "sub.warm-intent.com"}))["status"] == "added"
        service.queue = None
        assert (await service.add(user.id, {"domain": "sub.warm-intent.com"}))[
            "status"
        ] == "already_wishlist"
    async with tx() as session:
        row = await session.scalar(
            select(WhoisCheckIntent)
            .join(Wishlist, WhoisCheckIntent.wishlist_id == Wishlist.id)
            .where(Wishlist.user_id == user.id)
        )
        assert row.target_domain == "warm-intent.com" and row.source == "webapp_wishlist"
    assert await queue.zcard(queue.default_queue_name) == 0


async def test_actual_job_none_reconcile_redis_loss_and_fenced_claims(protocol):
    tx, user, queue, cfg = protocol
    [row] = await stage(tx, user, queue, cfg, ["job-intent.com"])
    async with tx() as session:
        [p] = await WhoisIntentRepository(session).claim_general(1, cfg)
    await publisher.publish_one(queue, p, cfg)
    job = Job(p.job_id, queue, _queue_name=queue.default_queue_name)
    assert (await job.info()).args == (str(row.id), 0)
    async with tx() as session:
        assert (await session.get(WhoisCheckIntent, row.id)).state == "awaiting_ack"
        assert not await WhoisIntentRepository(session).published(p, cfg)
    assert await queue.enqueue_job("check_domain_intent", str(row.id), 0, _job_id=p.job_id) is None
    await due(tx, row.id)
    async with tx() as session:
        [again] = await WhoisIntentRepository(session).claim_general(1, cfg)
    assert again.reconcile and again.job_id == p.job_id
    await publisher.publish_one(queue, again, cfg)
    await queue.delete("arq:job:" + p.job_id)
    await queue.zrem(queue.default_queue_name, p.job_id)
    await due(tx, row.id)
    async with tx() as session:
        [missing] = await WhoisIntentRepository(session).claim_general(1, cfg)
    await publisher.publish_one(queue, missing, cfg)
    async with tx() as session:
        current = await session.get(WhoisCheckIntent, row.id)
        assert current.state == "ready" and current.dispatch_epoch == 1
        assert not await WhoisIntentRepository(session).published(again, cfg)
        assert await WhoisIntentRepository(session).claim_processing(row.id, 0, cfg) is None
    await due(tx, row.id)
    async with tx() as session:
        [new] = await WhoisIntentRepository(session).claim_general(1, cfg)
    assert new.job_id != p.job_id and not new.reconcile
    await publisher.publish_one(queue, new, cfg)
    assert await queue.exists("arq:job:" + new.job_id)


async def test_download_serial_head_future_scores_ttl_consumer_before_mark(protocol):
    tx, user, queue, cfg = protocol
    rows = await stage(
        tx,
        user,
        queue,
        cfg,
        ["a.batch-intent.com", "b.batch-intent.com", "c.batch-intent.com"],
        download=True,
    )
    async with tx() as session:
        assert await WhoisIntentRepository(session).claim_general(20, cfg) == []
        p = await WhoisIntentRepository(session).claim_batch(cfg)
    assert p.id == rows[0].id and p.slot > datetime.now(UTC)
    async with tx() as session:
        assert await WhoisIntentRepository(session).claim_batch(cfg) is None
    await publisher.publish_one(queue, p, cfg)
    assert await queue.pttl("arq:job:" + p.job_id) >= 600000
    # A healthy 5s publisher tick may publish several serial future slots.
    assert await publisher.publish_tick(queue, cfg) == 2
    async with tx() as session:
        batch = await session.get(WhoisCheckDownloadBatch, p.batch_id)
        assert batch.accepted_count == 3 and batch.next_ordinal == 3 and batch.initial_done_at
        actual = list(
            (
                await session.scalars(
                    select(WhoisCheckIntent)
                    .where(WhoisCheckIntent.download_batch_id == batch.id)
                    .order_by(WhoisCheckIntent.download_ordinal)
                )
            ).all()
        )
        for item in actual:
            jid = f"ww-whois-intent:{item.id.hex}:0"
            score = await queue.zscore(queue.default_queue_name, jid)
            assert score == round(item.initial_eligible_at.timestamp() * 1000)
            assert (
                await queue.pttl("arq:job:" + jid)
                >= round((item.initial_eligible_at - datetime.now(UTC)).total_seconds() * 1000)
                + 599000
            )
        assert all(
            (b.initial_eligible_at - a.initial_eligible_at).total_seconds() >= 1
            for a, b in pairwise(actual)
        )
    # Separate batch: consumer wins reply→SQL mark window; freezes exactly once.
    await stage(tx, user, queue, cfg, ["d.batch-intent.com"], download=True)
    async with tx() as session:
        p2 = await WhoisIntentRepository(session).claim_batch(cfg)
        # Move reserved eligibility to the past in SQL to avoid wall-clock sleeps.
        past = await WhoisIntentRepository(session).clock() - timedelta(seconds=1)
        await session.execute(
            update(WhoisCheckIntent)
            .where(WhoisCheckIntent.id == p2.id)
            .values(dispatch_eligible_at=past)
        )
    async with tx() as session:
        receipt = await WhoisIntentRepository(session).claim_processing(p2.id, 0, cfg)
        assert receipt
    async with tx() as session:
        assert not await WhoisIntentRepository(session).published(p2, cfg)
        batch = await session.get(WhoisCheckDownloadBatch, p2.batch_id)
        assert batch.accepted_count == 1 and batch.initial_done_at
        assert await WhoisIntentRepository(session).claim_processing(p2.id, 0, cfg) is None


@pytest.mark.parametrize("success", [True, False])
async def test_cache_receipt_atomicity_stale_token_and_parent_busy(protocol, success):
    tx, user, queue, cfg = protocol
    [row] = await stage(tx, user, queue, cfg, [f"receipt-{success}-{user.id}.com"])
    async with tx() as session:
        receipt = await WhoisIntentRepository(session).claim_processing(row.id, 0, cfg)
        assert receipt
    with pytest.raises(RuntimeError):
        async with tx() as session:
            repo = WhoisIntentRepository(session)
            current = await repo.lock_receipt(receipt)
            await WhoisCacheRepository(session).upsert(receipt.domain, registrar="Must rollback")
            await repo.complete(current, success=success)
            raise RuntimeError("DB failure before commit")
    async with tx() as session:
        assert (await session.get(WhoisCache, receipt.domain)).registrar is None
        assert (await session.get(WhoisCheckIntent, row.id)).state == "running"
        await WhoisIntentRepository(session).parent_busy(receipt, cfg)
    async with tx() as session:
        assert await WhoisIntentRepository(session).lock_receipt(receipt) is None
        current = await session.get(WhoisCheckIntent, row.id)
        assert current.state == "ready" and current.dispatch_epoch == 1 and current.outcome is None
        fresh = await WhoisIntentRepository(session).claim_processing(row.id, 1, cfg)
        assert fresh and fresh.token != receipt.token
        await WhoisCacheRepository(session).upsert(fresh.domain, registrar="Committed")
        await WhoisIntentRepository(session).complete(
            await WhoisIntentRepository(session).lock_receipt(fresh), success=success
        )
    async with tx() as session:
        current = await session.get(WhoisCheckIntent, row.id)
        assert current.state == "completed" and current.outcome == (
            "lookup_success" if success else "lookup_error"
        )
        assert (await session.get(WhoisCache, receipt.domain)).registrar == "Committed"
        assert await WhoisIntentRepository(session).claim_processing(row.id, 1, cfg) is None


async def test_real_commit_lost_reply_and_explicit_retry_no_second_intent(protocol, monkeypatch):
    from src.db import mutation_session

    tx, user, queue, cfg = protocol
    async with tx() as session:
        binding = session.bind
    lost = [False]

    class LostReplySession(AsyncSession):
        async def commit(self):
            await super().commit()
            if not lost[0]:
                lost[0] = True
                raise ConnectionError("synthetic lost COMMIT reply")

    maker = async_sessionmaker(
        binding, class_=LostReplySession, expire_on_commit=False, autoflush=False
    )
    monkeypatch.setattr(mutation_session, "_get_sessionmaker", lambda: maker)

    async def write():
        async with mutation_session.get_whois_mutation_session() as session:
            cache = WhoisCacheRepository(session)
            service = DomainService(
                domain_repo=DomainRepository(session),
                cache_repo=cache,
                facade=WhoisFacade(cache, queue, cfg),
                limits=cfg,
                intents=WhoisIntentRepository(session),
            )
            return await service.add_for_user(
                user_id=user.id, notify_days=[30], domain_input="lost-reply-intent.com"
            )

    with pytest.raises(mutation_session.CommitOutcomeUnknownError):
        await write()
    async with tx() as session:
        assert (
            await DomainRepository(session).get_for_user(user.id, "lost-reply-intent.com")
            is not None
        )
        assert (
            await session.scalar(
                select(func.count())
                .select_from(WhoisCheckIntent)
                .join(UserDomain, WhoisCheckIntent.tracked_id == UserDomain.id)
                .where(UserDomain.user_id == user.id)
            )
            == 1
        )
    assert (await write()).status == "already_tracked"
    async with tx() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(WhoisCheckIntent)
                .join(UserDomain, WhoisCheckIntent.tracked_id == UserDomain.id)
                .where(UserDomain.user_id == user.id)
            )
            == 1
        )
    assert await queue.zcard(queue.default_queue_name) == 0


@pytest.mark.parametrize("lookup_success", [True, False])
async def test_real_worker_cache_receipt_and_kept_results(protocol, monkeypatch, lookup_success):
    from unittest.mock import AsyncMock

    from aiogram import Bot
    from arq.worker import Worker
    from redis.asyncio import Redis

    from src.tasks import check_domain as check
    from src.whois.types import WhoisData, WhoisError

    tx, user, queue, cfg = protocol
    [row] = await stage(tx, user, queue, cfg, [f"worker-{lookup_success}-{user.id}.com"])
    monkeypatch.setattr(check, "get_session", tx)
    outcome = (
        WhoisData(domain=row.target_domain, is_registered=True, registrar="Offline Registry")
        if lookup_success
        else WhoisError(domain=row.target_domain, error_type="timeout", message="offline failure")
    )
    lookup = AsyncMock(spec=check.lookup_domain, return_value=outcome)
    monkeypatch.setattr(check, "lookup_domain", lookup)
    sync = Redis(connection_pool=queue.connection_pool)
    async with tx() as session:
        [p] = await WhoisIntentRepository(session).claim_general(1, cfg)
    await publisher.publish_one(queue, p, cfg)
    worker = Worker(
        [consumer.check_domain_intent],
        redis_pool=queue,
        queue_name=queue.default_queue_name,
        burst=True,
        handle_signals=False,
        keep_result=600,
        ctx={"limits": cfg, "sync_redis": sync, "bot": create_autospec(Bot, instance=True)},
    )
    try:
        await worker.async_run()
        assert worker.jobs_complete == 1
        lookup.assert_awaited_once_with(row.target_domain)
        async with tx() as session:
            intent = await session.get(WhoisCheckIntent, row.id)
            cache = await session.get(WhoisCache, row.target_domain)
            assert intent.state == "completed"
            assert intent.outcome == ("lookup_success" if lookup_success else "lookup_error")
            assert (
                (cache.registrar == "Offline Registry") if lookup_success else cache.fail_count == 1
            )
        # A kept result causes enqueue None; it cannot represent a pending attempt.
        assert (
            await queue.enqueue_job("check_domain_intent", str(row.id), 0, _job_id=p.job_id) is None
        )
        assert await publisher._observe(queue, p) == "terminal"
        await consumer.check_domain_intent({"limits": cfg}, str(row.id), 0)
        lookup.assert_awaited_once()
    finally:
        # Worker.close closes the borrowed test queue; fixture reuses it for cleanup.
        with pytest.warns(DeprecationWarning, match="deprecated close"):
            await worker.close()


async def test_parent_mutex_busy_and_nonce_does_not_delete_new_owner(protocol, monkeypatch):
    from unittest.mock import AsyncMock

    from aiogram import Bot
    from redis.asyncio import Redis

    from src.tasks import check_domain as check
    from src.whois.types import WhoisData

    tx, user, queue, cfg = protocol
    [row] = await stage(tx, user, queue, cfg, ["mutex-intent.com"])
    monkeypatch.setattr(check, "get_session", tx)
    sync = Redis(connection_pool=queue.connection_pool)
    key = "check_in_progress:" + row.target_domain
    lookup = AsyncMock(spec=check.lookup_domain)
    monkeypatch.setattr(check, "lookup_domain", lookup)
    await sync.set(key, b"another-owner", ex=60)
    ctx = {
        "limits": cfg,
        "sync_redis": sync,
        "bot": create_autospec(Bot, instance=True),
        "redis": queue,
    }
    try:
        await consumer.check_domain_intent(ctx, str(row.id), 0)
        lookup.assert_not_awaited()
        async with tx() as session:
            intent = await session.get(WhoisCheckIntent, row.id)
            assert intent.state == "ready" and intent.dispatch_epoch == 1 and intent.outcome is None
        await sync.delete(key)

        async def replaced(domain):
            await sync.set(key, b"new-owner", ex=60)
            return WhoisData(domain=domain, is_registered=True)

        lookup.side_effect = replaced
        await consumer.check_domain_intent(ctx, str(row.id), 1)
        assert await sync.get(key) == b"new-owner"
    finally:
        await sync.delete(key)


async def test_two_publishers_expired_lease_late_cas_and_restart_tail(protocol):
    tx, user, queue, cfg = protocol
    await stage(
        tx,
        user,
        queue,
        cfg,
        ["a.restart-intent.com", "b.restart-intent.com", "c.restart-intent.com"],
        download=True,
    )
    async with tx() as session:
        first = await WhoisIntentRepository(session).claim_batch(cfg)
    # Reservation→RPC crash: no Redis job exists. Expire SQL lease deterministically.
    async with tx() as session:
        now = await WhoisIntentRepository(session).clock()
        await session.execute(
            update(WhoisCheckIntent)
            .where(WhoisCheckIntent.id == first.id)
            .values(
                lease_until=now - timedelta(seconds=1), next_attempt_at=now - timedelta(seconds=1)
            )
        )
        await session.execute(
            update(WhoisCheckDownloadBatch)
            .where(WhoisCheckDownloadBatch.id == first.batch_id)
            .values(
                lease_until=now - timedelta(seconds=1), next_attempt_at=now - timedelta(seconds=1)
            )
        )
    async with tx() as session:
        second = await WhoisIntentRepository(session).claim_batch(cfg)
    assert second.reconcile and second.epoch == first.epoch and second.token != first.token
    await publisher.publish_one(queue, second, cfg)
    async with tx() as session:
        assert not await WhoisIntentRepository(session).published(first, cfg)
        assert (
            await WhoisIntentRepository(session).claim_processing(first.id, first.epoch, cfg)
            is None
        )
        current = await session.get(WhoisCheckIntent, first.id)
        assert current.dispatch_epoch == 1 and current.initial_eligible_at is None
    await due(tx, first.id, batch=True)
    async with tx() as one:
        reserved = await WhoisIntentRepository(one).claim_batch(cfg)
        # Second transaction skips locked header; never locks I first.
        async with tx() as other:
            assert await WhoisIntentRepository(other).claim_batch(cfg) is None
    assert reserved.epoch == 1 and reserved.slot > datetime.now(UTC)
    await publisher.publish_one(queue, reserved, cfg)
    async with tx() as session:
        frozen = (await session.get(WhoisCheckIntent, reserved.id)).initial_eligible_at
    assert await publisher.publish_tick(queue, cfg) == 2
    async with tx() as session:
        actual = list(
            (
                await session.scalars(
                    select(WhoisCheckIntent)
                    .where(WhoisCheckIntent.download_batch_id == reserved.batch_id)
                    .order_by(WhoisCheckIntent.download_ordinal)
                )
            ).all()
        )
        assert actual[0].initial_eligible_at == frozen
        assert all(
            (b.initial_eligible_at - a.initial_eligible_at).total_seconds() >= 1
            for a, b in pairwise(actual)
        )
        assert (await session.get(WhoisCheckDownloadBatch, reserved.batch_id)).accepted_count == 3


async def test_rpc_accepted_lost_reply_reconciles_without_second_enqueue(protocol, monkeypatch):
    tx, user, queue, cfg = protocol
    [row] = await stage(tx, user, queue, cfg, ["unknown-rpc-intent.com"])
    async with tx() as session:
        [p] = await WhoisIntentRepository(session).claim_general(1, cfg)
    actual = queue.enqueue_job
    calls = []

    async def lost_reply(*args, **kwargs):
        calls.append(args)
        await actual(*args, **kwargs)
        raise TimeoutError("reply lost after Redis admission")

    with monkeypatch.context() as scoped:
        scoped.setattr(queue, "enqueue_job", lost_reply)
        await publisher.publish_one(queue, p, cfg)
    assert len(calls) == 1 and await queue.exists("arq:job:" + p.job_id)
    async with tx() as session:
        intent = await session.get(WhoisCheckIntent, row.id)
        assert (
            intent.state == "ready"
            and intent.dispatch_epoch == 0
            and intent.last_error_code == "publication_unknown"
        )
    await due(tx, row.id)
    async with tx() as session:
        [again] = await WhoisIntentRepository(session).claim_general(1, cfg)
    assert again.reconcile and again.job_id == p.job_id

    async def forbidden(*args, **kwargs):
        raise AssertionError("no automatic replay after ambiguous RPC")

    with monkeypatch.context() as scoped:
        scoped.setattr(queue, "enqueue_job", forbidden)
        await publisher.publish_one(queue, again, cfg)
    async with tx() as session:
        assert (await session.get(WhoisCheckIntent, row.id)).state == "awaiting_ack"


async def test_ownership_cascade_ordinal_hole_pin_and_retention(protocol):
    from sqlalchemy.exc import IntegrityError

    tx, user, queue, cfg = protocol
    rows = await stage(
        tx, user, queue, cfg, ["a.retention-intent.com", "b.retention-intent.com"], download=True
    )
    async with tx() as session:
        # Cascade removes only this subscription's intent; remaining head has ordinal1.
        await session.execute(delete(UserDomain).where(UserDomain.id == rows[0].tracked_id))
    async with tx() as session:
        p = await WhoisIntentRepository(session).claim_batch(cfg)
    assert p.id == rows[1].id
    await publisher.publish_one(queue, p, cfg)
    async with tx() as session:
        batch = await session.get(WhoisCheckDownloadBatch, p.batch_id)
        assert batch.next_ordinal == 2 and batch.accepted_count == 1 and batch.anchor_ordinal == 1
        await session.execute(delete(UserDomain).where(UserDomain.id == rows[1].tracked_id))
        assert await session.get(WhoisCheckDownloadBatch, p.batch_id) is not None
    # A separate retained receipt pins parent even after all other subscribers disappear.
    [retained] = await stage(tx, user, queue, cfg, ["a.pin-intent.com"])
    async with tx() as session:
        receipt = await WhoisIntentRepository(session).claim_processing(retained.id, 0, cfg)
        await WhoisIntentRepository(session).complete(
            await WhoisIntentRepository(session).lock_receipt(receipt), success=True
        )
        # Keep FK-owning subscription until retention; GC must exclude its target anyway.
        assert await WhoisIntentRepository(session).cleanup(cfg) == 0
    with pytest.raises(IntegrityError):
        async with tx() as session:
            await session.execute(
                delete(WhoisCache).where(WhoisCache.domain == retained.target_domain)
            )
    async with tx() as session:
        await session.execute(
            update(WhoisCheckIntent)
            .where(WhoisCheckIntent.id == retained.id)
            .values(finished_at=datetime.now(UTC) - timedelta(days=8))
        )
        assert await WhoisIntentRepository(session).cleanup(cfg) == 1
        assert await session.get(WhoisCheckIntent, retained.id) is None
        assert await session.get(UserDomain, retained.tracked_id) is not None


@pytest.mark.parametrize("mounted", [False, True])
async def test_real_admission_then_publisher_failure_still_stored_pending(
    protocol, monkeypatch, mounted
):
    from redis.asyncio import Redis

    from src.bot.webapp import api
    from tests.webapp_rate_helpers import signed_client

    tx, user, queue, cfg = protocol
    redis = Redis(connection_pool=queue.connection_pool, decode_responses=True)
    async with signed_client(monkeypatch, mounted, redis=redis, limits=cfg, user_id=user.id) as (
        client,
        prefix,
        headers,
        _,
        business,
        _,
        _audit,
    ):
        monkeypatch.setattr(api, "get_whois_mutation_session", tx)
        response = await client.post(
            prefix + "/add", json={"domain": f"admitted-{user.id}.com"}, headers=headers
        )
        assert response.status == 201 and (await response.json())["status"] == "added_pending"
        business.assert_not_called()  # Read-only session not used by opt-in writer.
    async with tx() as session:
        row = await session.scalar(
            select(WhoisCheckIntent)
            .join(UserDomain, WhoisCheckIntent.tracked_id == UserDomain.id)
            .where(UserDomain.user_id == user.id)
        )
        [p] = await WhoisIntentRepository(session).claim_general(1, cfg)

    async def unavailable(*args, **kwargs):
        raise ConnectionError("publisher offline after commit")

    with monkeypatch.context() as scoped:
        scoped.setattr(queue, "enqueue_job", unavailable)
        await publisher.publish_one(queue, p, cfg)
    async with tx() as session:
        stored = await session.get(WhoisCheckIntent, row.id)
        assert stored.state == "ready" and stored.last_error_code == "publication_unknown"
        assert await session.get(UserDomain, stored.tracked_id) is not None
    keys = [key async for key in redis.scan_iter(f"webapp:rate:v1:{user.id}:*")]
    if keys:
        await redis.delete(*keys)


@pytest.mark.parametrize("lang", ["ru", "en"])
@pytest.mark.parametrize(
    "path", ["add", "whois", "subdomain", "subdomains", "wishlist", "move", "download"]
)
async def test_bot_writer_matrix_real_orm_locales_no_precommit_queue(
    protocol, monkeypatch, path, lang
):
    from unittest.mock import AsyncMock

    from aiogram.filters import CommandObject
    from aiogram.fsm.context import FSMContext
    from aiogram.types import CallbackQuery, Message
    from redis.asyncio import Redis

    from src.bot.handlers import add_remove, download, subdomains, whois, wishlist
    from src.bot.keyboards import SubdomainAction, WishlistAction
    from src.db.repositories import SubdomainEnumCacheRepository
    from src.locales import t

    tx, user, queue, cfg = protocol
    user.language = lang
    sync = Redis(connection_pool=queue.connection_pool)
    message = create_autospec(Message, instance=True)
    message.answer = AsyncMock(spec=Message.answer.__get__(message, Message))
    query = create_autospec(CallbackQuery, instance=True)
    query.answer = AsyncMock(spec=CallbackQuery.answer.__get__(query, CallbackQuery))
    query.message = message
    state = create_autospec(FSMContext, instance=True)
    parent = f"bot-{path}-{user.id}.com"
    domain = "sub." + parent
    for module in [add_remove, whois, subdomains, wishlist, download]:
        monkeypatch.setattr(module, "get_whois_mutation_session", tx)
        monkeypatch.setattr(module, "get_session", tx)
    if path == "add":
        await add_remove.cmd_add(
            message, CommandObject(command="add", args=domain), user, lang, queue, sync, cfg, state
        )
        expected = "bot_add"
    elif path == "whois":
        await whois._track(
            message, user=user, lang=lang, domain=domain, arq_redis=queue, redis=sync, limits=cfg
        )
        expected = "bot_whois_add"
    elif path in ["subdomain", "subdomains"]:
        async with tx() as session:
            await SubdomainEnumCacheRepository(session).upsert(
                parent, subdomains=[domain, "other." + parent]
            )
        data = SubdomainAction(
            action="track" if path == "subdomain" else "track_all", registrable=parent, idx=0
        )
        if path == "subdomain":
            await subdomains.cb_subdomains_track(query, data, user, lang, queue, cfg)
        else:
            await subdomains.cb_subdomains_track_all(query, data, user, lang, queue, cfg)
        expected = "bot_subdomain" if path == "subdomain" else "bot_subdomain_all"
    elif path == "wishlist":
        await wishlist._add_to_wishlist(
            message=message, user=user, lang=lang, domain_input=domain, arq_redis=queue, limits=cfg
        )
        expected = "bot_wishlist_add"
    elif path == "move":
        async with tx() as session:
            await WishlistRepository(session).add(user.id, domain)
        await wishlist.on_wishlist_action(
            query, WishlistAction(action="track", domain=domain), user, lang, queue, cfg, sync
        )
        expected = "bot_wishlist_move"
    else:
        state.get_data.return_value = {"new_domains": [domain, "other." + parent, domain]}
        await download.on_confirm_add(query, state, user, lang, queue, sync, cfg)
        expected = "bot_download"
    async with tx() as session:
        if path == "wishlist":
            intents = list(
                (
                    await session.scalars(
                        select(WhoisCheckIntent)
                        .join(Wishlist, WhoisCheckIntent.wishlist_id == Wishlist.id)
                        .where(Wishlist.user_id == user.id)
                    )
                ).all()
            )
        else:
            intents = list(
                (
                    await session.scalars(
                        select(WhoisCheckIntent)
                        .join(UserDomain, WhoisCheckIntent.tracked_id == UserDomain.id)
                        .where(UserDomain.user_id == user.id)
                    )
                ).all()
            )
        assert len(intents) == (2 if path in ["download", "subdomains"] else 1)
        assert all(
            i.source == expected and i.target_domain == parent and i.state == "ready"
            for i in intents
        )
        if path == "move":
            assert not await WishlistRepository(session).exists(user.id, domain)
    assert await queue.zcard(queue.default_queue_name) == 0
    if path in ["add", "whois"]:
        message.answer.assert_awaited_once_with(
            t("commands.add.success_no_data", lang, domain=domain)
        )
    elif path == "wishlist":
        message.answer.assert_awaited_once_with(t("commands.wishlist.added", lang, domain=domain))
    await sync.delete(
        "pending_add_followup:" + parent, "rate:user:" + str(user.id) + ":download_day"
    )


@pytest.mark.parametrize("state", ["queued", "deferred", "in_progress"])
async def test_actual_none_with_live_job_not_a_receipt(protocol, state):
    tx, user, queue, cfg = protocol
    [row] = await stage(tx, user, queue, cfg, [f"none-{state.replace('_', '-')}-{user.id}.com"])
    async with tx() as session:
        [p] = await WhoisIntentRepository(session).claim_general(1, cfg)
    job = await queue.enqueue_job(
        "check_domain_intent",
        str(row.id),
        0,
        _job_id=p.job_id,
        _defer_until=datetime.now(UTC) + timedelta(seconds=30) if state == "deferred" else None,
    )
    assert job is not None
    if state == "in_progress":
        await queue.set("arq:in-progress:" + p.job_id, b"worker", ex=60)
    assert (
        await Job(p.job_id, queue, _queue_name=queue.default_queue_name).status()
    ).value == state
    # publish_one's actual enqueue returns None from Redis, then verifies public Job state.
    await publisher.publish_one(queue, p, cfg)
    async with tx() as session:
        intent = await session.get(WhoisCheckIntent, row.id)
        assert (
            intent.state == "awaiting_ack" and intent.outcome is None and intent.finished_at is None
        )


@pytest.mark.parametrize("success", [True, False])
async def test_expired_consumer_epoch_cannot_persist_cache_or_receipt(
    protocol, monkeypatch, success
):
    from aiogram import Bot

    from src.tasks import check_domain as check
    from src.whois.types import WhoisData, WhoisError

    tx, user, queue, cfg = protocol
    [row] = await stage(tx, user, queue, cfg, [f"fenced-{success}-{user.id}.com"])
    async with tx() as session:
        receipt = await WhoisIntentRepository(session).claim_processing(row.id, 0, cfg)
        await session.execute(
            update(WhoisCheckIntent)
            .where(WhoisCheckIntent.id == row.id)
            .values(lease_token=uuid4(), dispatch_epoch=1)
        )
    async with tx() as session:
        token = await ObservationRepository(session).reserve("whois", row.target_domain)
    monkeypatch.setattr(check, "get_session", tx)
    ctx = {"limits": cfg, "redis": queue}
    if success:
        await check._handle_success(
            row.target_domain,
            WhoisData(domain=row.target_domain, is_registered=True, registrar="Stale"),
            ctx,
            create_autospec(Bot, instance=True),
            receipt=receipt,
            token=token,
        )
    else:
        await check._handle_failure(
            row.target_domain,
            WhoisError(domain=row.target_domain, error_type="timeout", message="stale"),
            ctx,
            receipt=receipt,
            token=token,
        )
    async with tx() as session:
        cache = await session.get(WhoisCache, row.target_domain)
        intent = await session.get(WhoisCheckIntent, row.id)
        assert cache.registrar is None and cache.fail_count == 0
        assert intent.state == "running" and intent.dispatch_epoch == 1 and intent.outcome is None
    assert await queue.zcard(queue.default_queue_name) == 0


@pytest.mark.parametrize("committed", [False, True])
async def test_real_writer_commit_cancellation_no_false_success_or_503(
    protocol, monkeypatch, committed
):
    import asyncio

    from src.db import mutation_session

    tx, user, queue, cfg = protocol
    async with tx() as session:
        binding = session.bind
    original = asyncio.CancelledError("source during commit")

    class CanceledSession(AsyncSession):
        async def commit(self):
            if committed:
                await super().commit()
            raise original

    maker = async_sessionmaker(
        binding, class_=CanceledSession, expire_on_commit=False, autoflush=False
    )
    monkeypatch.setattr(mutation_session, "_get_sessionmaker", lambda: maker)
    name = f"cancel-{user.id}.com"
    with pytest.raises(asyncio.CancelledError) as caught:
        async with mutation_session.get_whois_mutation_session() as session:
            cache = WhoisCacheRepository(session)
            await DomainService(
                domain_repo=DomainRepository(session),
                cache_repo=cache,
                facade=WhoisFacade(cache, queue, cfg),
                limits=cfg,
                intents=WhoisIntentRepository(session),
            ).add_for_user(user_id=user.id, notify_days=[30], domain_input=name)
    assert caught.value is original
    async with tx() as session:
        own = await DomainRepository(session).get_for_user(user.id, name)
        assert (own is not None) == committed
        assert await session.scalar(
            select(func.count())
            .select_from(WhoisCheckIntent)
            .join(UserDomain, WhoisCheckIntent.tracked_id == UserDomain.id)
            .where(UserDomain.user_id == user.id)
        ) == int(committed)
    assert await queue.zcard(queue.default_queue_name) == 0


async def test_migration_catalog_and_active_backlog_downgrade_refusal(protocol):
    import asyncio
    import subprocess
    import sys

    from sqlalchemy import text

    tx, user, queue, cfg = protocol
    [row] = await stage(tx, user, queue, cfg, [f"downgrade-{user.id}.com"])
    async with tx() as session:
        tables = set(
            (
                await session.scalars(
                    text(
                        "SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename LIKE 'whois_check_%'"
                    )
                )
            ).all()
        )
        assert tables == {"whois_check_intents", "whois_check_download_batches"}
        constraints = list(
            (
                await session.execute(
                    text(
                        "SELECT conname,contype::text,pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid='whois_check_intents'::regclass"
                    )
                )
            ).all()
        )
        named = {r[0] for r in constraints}
        assert {
            "ck_download_pacing",
            "ck_intent_owner",
            "ck_intent_source",
            "ck_intent_target",
            "ck_intent_lease",
            "ck_intent_finish",
        } <= named
        fks = [r[2] for r in constraints if r[1] == "f"]
        assert sum("ON DELETE CASCADE" in definition for definition in fks) == 2
        assert sum("ON DELETE RESTRICT" in definition for definition in fks) == 2
        indices = list(
            (
                await session.scalars(
                    text(
                        "SELECT indexdef FROM pg_indexes WHERE tablename IN ('whois_check_intents','whois_check_download_batches')"
                    )
                )
            ).all()
        )
        assert any("initial_eligible_at IS NOT NULL" in definition for definition in indices)
        assert any("next_ordinal < initial_count" in definition for definition in indices)
    result = await asyncio.to_thread(
        subprocess.run,
        [sys.executable, "-m", "alembic", "downgrade", "20261206_mute_ip_same_ns"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0 and "Cannot downgrade with pending WHOIS intents" in result.stderr
    async with tx() as session:
        assert await session.get(WhoisCheckIntent, row.id) is not None
        assert (
            await session.scalar(text("SELECT version_num FROM alembic_version"))
            == "20261214_domain_history"
        )


async def test_failed_wishlist_move_preserves_subscription_at_quota(protocol, monkeypatch):
    from unittest.mock import AsyncMock

    from aiogram.types import CallbackQuery, Message
    from redis.asyncio import Redis

    from src.bot.handlers import wishlist
    from src.bot.keyboards import WishlistAction

    tx, user, queue, cfg = protocol
    async with tx() as session:
        await DomainRepository(session).add(user.id, f"existing-{user.id}.com")
        await WishlistRepository(session).add(user.id, f"keep-wish-{user.id}.com")
    monkeypatch.setattr(wishlist, "get_whois_mutation_session", tx)
    message = create_autospec(Message, instance=True)
    message.answer = AsyncMock(spec=Message.answer.__get__(message, Message))
    query = create_autospec(CallbackQuery, instance=True)
    query.message = message
    query.answer = AsyncMock(spec=CallbackQuery.answer.__get__(query, CallbackQuery))
    await wishlist.on_wishlist_action(
        query,
        WishlistAction(action="track", domain=f"keep-wish-{user.id}.com"),
        user,
        "ru",
        queue,
        Limits(max_domains_per_user=1),
        Redis(connection_pool=queue.connection_pool),
    )
    async with tx() as session:
        assert await WishlistRepository(session).exists(user.id, f"keep-wish-{user.id}.com")
        assert (
            await DomainRepository(session).get_for_user(user.id, f"keep-wish-{user.id}.com")
            is None
        )
        assert (
            await session.scalar(
                select(func.count())
                .select_from(WhoisCheckIntent)
                .join(UserDomain, WhoisCheckIntent.tracked_id == UserDomain.id)
                .where(UserDomain.user_id == user.id)
            )
            == 0
        )
    assert await queue.zcard(queue.default_queue_name) == 0


@pytest.mark.parametrize("path", ["subdomains", "download"])
async def test_bot_batch_stage_failure_rolls_back_all_rows_and_intents(protocol, monkeypatch, path):
    from unittest.mock import AsyncMock

    from aiogram.fsm.context import FSMContext
    from aiogram.types import CallbackQuery, Message
    from redis.asyncio import Redis
    from sqlalchemy.exc import IntegrityError

    from src.bot.handlers import download, subdomains
    from src.bot.keyboards import SubdomainAction
    from src.db.repositories import SubdomainEnumCacheRepository
    from src.locales import t

    tx, user, queue, cfg = protocol
    parent = f"atomic-bot-{user.id}.com"
    names = ["a." + parent, "b." + parent]
    module = subdomains if path == "subdomains" else download
    monkeypatch.setattr(module, "get_session", tx)
    monkeypatch.setattr(module, "get_whois_mutation_session", tx)
    actual = WhoisIntentRepository.stage_created
    calls = 0

    async def fail_second(repository, *args, **kwargs):
        nonlocal calls
        calls += 1
        value = await actual(repository, *args, **kwargs)
        if calls == 2:
            raise IntegrityError("synthetic SQL", {}, ValueError("constraint"))
        return value

    monkeypatch.setattr(WhoisIntentRepository, "stage_created", fail_second)
    message = create_autospec(Message, instance=True)
    message.answer = AsyncMock(spec=Message.answer.__get__(message, Message))
    query = create_autospec(CallbackQuery, instance=True)
    query.message = message
    query.answer = AsyncMock(spec=CallbackQuery.answer.__get__(query, CallbackQuery))
    if path == "subdomains":
        async with tx() as session:
            await SubdomainEnumCacheRepository(session).upsert(parent, subdomains=names)
        await subdomains.cb_subdomains_track_all(
            query,
            SubdomainAction(action="track_all", registrable=parent, idx=0),
            user,
            "en",
            queue,
            cfg,
        )
    else:
        state = create_autospec(FSMContext, instance=True)
        state.get_data.return_value = {"new_domains": names}
        await download.on_confirm_add(
            query, state, user, "en", queue, Redis(connection_pool=queue.connection_pool), cfg
        )
        state.clear.assert_not_awaited()
    assert calls == 2
    message.answer.assert_awaited_once_with(t("errors.write_unavailable", "en"))
    async with tx() as session:
        assert await DomainRepository(session).count_by_user(user.id) == 0
        assert await WhoisCacheRepository(session).get(parent) is None
        assert (
            await session.scalar(
                select(func.count())
                .select_from(WhoisCheckIntent)
                .join(UserDomain, WhoisCheckIntent.tracked_id == UserDomain.id)
                .where(UserDomain.user_id == user.id)
            )
            == 0
        )
    assert await queue.zcard(queue.default_queue_name) == 0


@pytest.mark.parametrize("mounted", [False, True])
async def test_signed_http_real_commit_unknown_and_explicit_duplicate_retry(
    protocol, monkeypatch, mounted
):
    from redis.asyncio import Redis

    from src.bot.webapp import api
    from src.db import mutation_session
    from tests.webapp_rate_helpers import signed_client

    tx, user, queue, cfg = protocol
    async with tx() as session:
        binding = session.bind
    lost = [False]

    class LostReplySession(AsyncSession):
        async def commit(self):
            await super().commit()
            if not lost[0]:
                lost[0] = True
                raise ConnectionError("lost COMMIT reply")

    maker = async_sessionmaker(
        binding, class_=LostReplySession, expire_on_commit=False, autoflush=False
    )
    monkeypatch.setattr(mutation_session, "_get_sessionmaker", lambda: maker)
    sync = Redis(connection_pool=queue.connection_pool, decode_responses=True)
    name = f"http-commit-{user.id}.com"
    async with signed_client(monkeypatch, mounted, redis=sync, user_id=user.id) as (
        client,
        prefix,
        headers,
        _,
        _business,
        _,
        audit,
    ):
        monkeypatch.setattr(
            api, "get_whois_mutation_session", mutation_session.get_whois_mutation_session
        )
        response = await client.post(prefix + "/add", json={"domain": name}, headers=headers)
        assert response.status == 503 and await response.json() == {"error": "commit_unknown"}
        audit.assert_not_awaited()
        async with tx() as session:
            assert await DomainRepository(session).get_for_user(user.id, name) is not None
        response = await client.post(prefix + "/add", json={"domain": name}, headers=headers)
        assert response.status == 200 and (await response.json())["status"] == "already_tracked"
    async with tx() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(WhoisCheckIntent)
                .join(UserDomain, WhoisCheckIntent.tracked_id == UserDomain.id)
                .where(UserDomain.user_id == user.id)
            )
            == 1
        )
    assert await queue.zcard(queue.default_queue_name) == 0
    keys = [key async for key in sync.scan_iter(f"webapp:rate:v1:{user.id}:*")]
    if keys:
        await sync.delete(*keys)


async def test_concurrent_tracked_creation_one_identity_before_quota(protocol):
    import asyncio

    tx, user, queue, cfg = protocol
    name = f"concurrent-{user.id}.com"

    async def create():
        async with tx() as session:
            cache = WhoisCacheRepository(session)
            return await DomainService(
                domain_repo=DomainRepository(session),
                cache_repo=cache,
                facade=WhoisFacade(cache, queue, cfg),
                limits=Limits(max_domains_per_user=1),
                intents=WhoisIntentRepository(session),
            ).add_for_user(user_id=user.id, notify_days=[30], domain_input=name)

    results = await asyncio.gather(create(), create())
    assert sorted(result.status for result in results) == ["added_pending", "already_tracked"]
    async with tx() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(WhoisCheckIntent)
                .join(UserDomain, WhoisCheckIntent.tracked_id == UserDomain.id)
                .where(UserDomain.user_id == user.id)
            )
            == 1
        )
    assert await queue.zcard(queue.default_queue_name) == 0


@pytest.mark.parametrize("failed", [False, True])
async def test_real_kept_result_without_sql_receipt_retires_epoch(protocol, failed):
    from arq.worker import Worker, func

    tx, user, queue, cfg = protocol
    [row] = await stage(tx, user, queue, cfg, [f"kept-{user.id}.com"])
    async with tx() as session:
        [p] = await WhoisIntentRepository(session).claim_general(1, cfg)
    await publisher.publish_one(queue, p, cfg)

    async def lost_before_claim(ctx, *args):
        if failed:
            raise RuntimeError("synthetic failure before SQL claim")

    worker = Worker(
        [func(lost_before_claim, name="check_domain_intent")],
        redis_pool=queue,
        queue_name=queue.default_queue_name,
        burst=True,
        handle_signals=False,
        keep_result=600,
    )
    try:
        await worker.async_run()
        assert worker.jobs_failed == int(failed) and worker.jobs_complete == int(not failed)
        assert (
            await queue.enqueue_job("check_domain_intent", str(row.id), 0, _job_id=p.job_id) is None
        )
        await due(tx, row.id)
        async with tx() as session:
            [reconcile] = await WhoisIntentRepository(session).claim_general(1, cfg)
        await publisher.publish_one(queue, reconcile, cfg)
        async with tx() as session:
            current = await session.get(WhoisCheckIntent, row.id)
            assert (
                current.state == "ready" and current.dispatch_epoch == 1 and current.outcome is None
            )
            assert current.last_error_code == "job_terminal_without_receipt"
    finally:
        with pytest.warns(DeprecationWarning, match="deprecated close"):
            await worker.close()


@pytest.mark.parametrize("success", [True, False])
async def test_actual_cache_branch_rollback_includes_receipt(protocol, monkeypatch, success):
    from aiogram import Bot

    from src.tasks import check_domain as check
    from src.whois.types import WhoisData, WhoisError

    tx, user, queue, cfg = protocol
    [row] = await stage(tx, user, queue, cfg, [f"branch-rollback-{user.id}.com"])
    async with tx() as session:
        receipt = await WhoisIntentRepository(session).claim_processing(row.id, 0, cfg)
    async with tx() as session:
        token = await ObservationRepository(session).reserve("whois", row.target_domain)
    completed = [False]
    actual = WhoisIntentRepository.complete

    async def complete(repository, *args, **kwargs):
        await actual(repository, *args, **kwargs)
        completed[0] = True

    @asynccontextmanager
    async def failed_commit():
        async with tx() as session:
            yield session
            if completed[0]:
                raise ConnectionError("synthetic failure before COMMIT")

    monkeypatch.setattr(WhoisIntentRepository, "complete", complete)
    monkeypatch.setattr(check, "get_session", failed_commit)
    with pytest.raises(ConnectionError):
        if success:
            await check._handle_success(
                row.target_domain,
                WhoisData(domain=row.target_domain, is_registered=True, registrar="Rollback"),
                {"limits": cfg},
                create_autospec(Bot, instance=True),
                receipt=receipt,
                token=token,
            )
        else:
            await check._handle_failure(
                row.target_domain,
                WhoisError(domain=row.target_domain, error_type="timeout", message="Rollback"),
                {"limits": cfg, "redis": queue},
                receipt=receipt,
                token=token,
            )
    async with tx() as session:
        current = await session.get(WhoisCheckIntent, row.id)
        cache = await session.get(WhoisCache, row.target_domain)
        assert current.state == "running" and current.outcome is None
        assert cache.registrar is None and cache.fail_count == 0
    assert await queue.zcard(queue.default_queue_name) == 0


async def test_download_delayed_commit_and_healthy_five_second_tick_future_slots(
    protocol, monkeypatch
):
    tx, user, queue, cfg = protocol
    async with tx() as writer:
        rows = await DomainRepository(writer).bulk_add_created(
            user.id,
            [f"a.delayed-{user.id}.com", f"b.delayed-{user.id}.com", f"c.delayed-{user.id}.com"],
        )
        await WhoisCacheRepository(writer).bulk_ensure([r.registrable_domain for r in rows])
        await WhoisIntentRepository(writer).stage_download(rows)
        async with tx() as observer:
            assert await WhoisIntentRepository(observer).claim_batch(cfg) is None
        # SQL eligibility is old after a long commit; slots must still be future.
        past = await WhoisIntentRepository(writer).clock() - timedelta(hours=1)
        await writer.execute(
            update(WhoisCheckDownloadBatch)
            .where(
                WhoisCheckDownloadBatch.id.in_(
                    select(WhoisCheckIntent.download_batch_id).where(
                        WhoisCheckIntent.tracked_id.in_([r.id for r in rows])
                    )
                )
            )
            .values(created_at=past, next_attempt_at=past)
        )
    async with tx() as session:
        tick_time = await WhoisIntentRepository(session).clock() + timedelta(seconds=5)

    async def clock(repository):
        return tick_time

    with monkeypatch.context() as scoped:
        scoped.setattr(WhoisIntentRepository, "clock", clock)
        assert await publisher.publish_tick(queue, cfg) == 3
    async with tx() as session:
        actual = list(
            (
                await session.scalars(
                    select(WhoisCheckIntent)
                    .where(WhoisCheckIntent.tracked_id.in_([r.id for r in rows]))
                    .order_by(WhoisCheckIntent.download_ordinal)
                )
            ).all()
        )
        assert actual[0].initial_eligible_at >= tick_time + timedelta(seconds=1)
        assert all(
            (b.initial_eligible_at - a.initial_eligible_at).total_seconds() >= 1
            for a, b in pairwise(actual)
        )
        for item in actual:
            assert await queue.zscore(
                queue.default_queue_name, f"ww-whois-intent:{item.id.hex}:0"
            ) == round(item.initial_eligible_at.timestamp() * 1000)


async def test_independent_download_batches_each_have_one_unconfirmed_head(protocol):
    tx, user, queue, cfg = protocol
    await stage(
        tx,
        user,
        queue,
        cfg,
        [f"a.independent-{user.id}.com", f"b.independent-{user.id}.com"],
        download=True,
    )
    second = await stage(
        tx,
        user,
        queue,
        cfg,
        [f"c.independent-{user.id}.com", f"d.independent-{user.id}.com"],
        download=True,
    )
    async with tx() as session:
        one = await WhoisIntentRepository(session).claim_batch(cfg)
    async with tx() as session:
        two = await WhoisIntentRepository(session).claim_batch(cfg)
    assert one.batch_id != two.batch_id
    assert {one.id, two.id} == {row.id for row in second if row.download_ordinal == 0}
    async with tx() as session:
        assert await WhoisIntentRepository(session).claim_batch(cfg) is None
    await publisher.publish_one(queue, one, cfg)
    await publisher.publish_one(queue, two, cfg)
    assert await publisher.publish_tick(queue, cfg) == 2
    async with tx() as session:
        for identity in [one.batch_id, two.batch_id]:
            header = await session.get(WhoisCheckDownloadBatch, identity)
            assert header.accepted_count == 2 and header.initial_done_at


async def test_partial_publisher_failure_keeps_all_committed_intents(protocol, monkeypatch):
    tx, user, queue, cfg = protocol
    rows = await stage(
        tx, user, queue, cfg, [f"first-rpc-{user.id}.com", f"second-rpc-{user.id}.com"]
    )
    enqueue = queue.enqueue_job
    calls = []

    async def second_fails(*args, **kwargs):
        calls.append(args)
        if len(calls) == 2:
            raise ConnectionError("second publisher RPC unavailable")
        return await enqueue(*args, **kwargs)

    with monkeypatch.context() as scoped:
        scoped.setattr(queue, "enqueue_job", second_fails)
        assert await publisher.publish_tick(queue, cfg) == 2
    async with tx() as session:
        current = list(
            (
                await session.scalars(
                    select(WhoisCheckIntent).where(WhoisCheckIntent.id.in_([r.id for r in rows]))
                )
            ).all()
        )
        assert sorted(row.state for row in current) == ["awaiting_ack", "ready"]
        assert await DomainRepository(session).count_by_user(user.id) == 2
        assert all(row.outcome is None for row in current)
    assert await queue.zcard(queue.default_queue_name) == 1
