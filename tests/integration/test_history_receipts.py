"""Atomic WHOIS cache/event/recipient/receipt and valid superseded receipt recovery."""

from contextlib import asynccontextmanager
from datetime import UTC, datetime
from unittest.mock import AsyncMock, create_autospec
from uuid import uuid4

import pytest
from aiogram import Bot
from arq import ArqRedis
from redis.asyncio import Redis
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config.limits import Limits
from src.config.settings import Settings
from src.db.models import (
    DomainChangeEvent,
    DomainChangeRecipient,
    UserDomain,
    WhoisCache,
    WhoisCheckIntent,
)
from src.db.repositories import WhoisCacheRepository
from src.db.repositories.observations import ObservationRepository
from src.db.repositories.whois_intents import WhoisIntentRepository
from src.services import domain_history_publish
from src.tasks import check_domain, whois_intents
from src.whois.types import WhoisData
from tests.integration.test_history_repository import history_fixture as history_database

history_fixture = history_database
pytestmark = pytest.mark.arq


@pytest.fixture
async def receipt_case(history_fixture, monkeypatch):
    engine, _, users, _ = history_fixture
    target = uuid4().hex + ".com"
    limits = Limits()
    queue = create_autospec(ArqRedis, instance=True)
    queue.enqueue_job.return_value = None
    redis = create_autospec(Redis, instance=True)
    redis.set = AsyncMock(spec=Redis.set, return_value=True)
    redis.eval = AsyncMock(spec=Redis.eval, return_value=1)
    redis.delete = AsyncMock(spec=Redis.delete, return_value=1)
    redis.smembers = AsyncMock(spec=Redis.smembers, return_value=set())
    ctx = {
        "settings": Settings(domain_history_enabled=True),
        "limits": limits,
        "redis": queue,
        "sync_redis": redis,
        "bot": create_autospec(Bot, instance=True),
    }

    @asynccontextmanager
    async def tx():
        async with AsyncSession(engine, expire_on_commit=False, autoflush=False) as session:
            try:
                yield session
                await session.commit()
            except BaseException:
                await session.rollback()
                raise

    for module in (check_domain, whois_intents, domain_history_publish):
        monkeypatch.setattr(module, "get_session", tx)
    async with tx() as session:
        now = datetime.now(UTC)
        await WhoisCacheRepository(session).upsert(
            target,
            registrar="A",
            fetched_at=now,
            last_successful_fetch_at=now,
            last_result_code="ok",
        )
        root = UserDomain(user_id=users[0].id, domain=target, registrable_domain=target)
        child = UserDomain(
            user_id=users[0].id,
            domain="child." + target,
            registrable_domain=target,
            is_subdomain=True,
        )
        session.add_all([root, child])
        await session.flush()
        identity = await WhoisIntentRepository(session).stage_created(root, "webapp_add")
    try:
        yield tx, target, identity, ctx
    finally:
        async with tx() as session:
            await session.execute(delete(WhoisCheckIntent).where(WhoisCheckIntent.id == identity))
            await session.execute(
                delete(DomainChangeEvent).where(DomainChangeEvent.target_domain == target)
            )
            await session.execute(delete(WhoisCache).where(WhoisCache.domain == target))


async def test_superseded_valid_receipt_returns_to_existing_parent_busy_without_false_completion(
    receipt_case, monkeypatch
):
    tx, target, identity, ctx = receipt_case

    async def lookup(domain):
        async with tx() as session:
            newer = await ObservationRepository(session).reserve("whois", domain)
        await check_domain._handle_success(
            domain,
            WhoisData(domain=domain, is_registered=True, registrar="B"),
            ctx,
            ctx["bot"],
            token=newer,
        )
        return WhoisData(domain=domain, is_registered=True, registrar="A")

    monkeypatch.setattr(
        check_domain,
        "lookup_domain",
        create_autospec(check_domain.lookup_domain, side_effect=lookup),
    )
    await whois_intents.check_domain_intent(ctx, str(identity), 0)
    async with tx() as session:
        cache = await session.get(WhoisCache, target)
        intent = await session.get(WhoisCheckIntent, identity)
        assert cache.registrar == "B" and cache.observation_accepted == 2
        assert intent.state == "ready" and intent.dispatch_epoch == 1
        assert (
            intent.last_error_code == "parent_busy"
            and intent.outcome is None
            and intent.finished_at is None
        )
        assert intent.lease_token is None and intent.lease_until is None
        assert intent.next_attempt_at > datetime.now(UTC)
        events = list(
            await session.scalars(
                select(DomainChangeEvent).where(DomainChangeEvent.target_domain == target)
            )
        )
        assert len(events) == 1 and events[0].payload["new"]["values"]["registrar"] == "B"
        recipients = list(
            await session.scalars(
                select(DomainChangeRecipient).where(DomainChangeRecipient.event_id == events[0].id)
            )
        )
        assert len(recipients) == 2
        assert sorted(row.delivery_state for row in recipients) == ["awaiting", "not_requested"]
        assert any(row.reason == "parent_route_not_supported" for row in recipients)
    assert ctx["redis"].enqueue_job.await_count == 1
    assert ctx["redis"].enqueue_job.await_args.args[0] == "send_domain_history_notice_v1"


async def test_failure_after_receipt_completion_rolls_back_cache_order_history_and_recipient(
    receipt_case, monkeypatch
):
    tx, target, identity, ctx = receipt_case
    async with tx() as session:
        receipt = await WhoisIntentRepository(session).claim_processing(identity, 0, ctx["limits"])
    async with tx() as session:
        token = await ObservationRepository(session).reserve("whois", target)
    actual = WhoisIntentRepository.complete
    original = RuntimeError("synthetic post-complete flush failure")

    async def fail(repo, *args, **kwargs):
        await actual(repo, *args, **kwargs)
        raise original

    monkeypatch.setattr(
        WhoisIntentRepository, "complete", create_autospec(actual, side_effect=fail)
    )
    with pytest.raises(RuntimeError) as raised:
        await check_domain._handle_success(
            target,
            WhoisData(domain=target, is_registered=True, registrar="B"),
            ctx,
            ctx["bot"],
            receipt=receipt,
            token=token,
        )
    assert raised.value is original
    ctx["redis"].enqueue_job.assert_not_awaited()
    async with tx() as session:
        cache = await session.get(WhoisCache, target)
        assert (
            cache.registrar == "A"
            and cache.observation_accepted == 0
            and cache.observation_issued == 1
        )
        intent = await session.get(WhoisCheckIntent, identity)
        assert intent.state == "running" and intent.outcome is None
        assert not list(
            await session.scalars(
                select(DomainChangeEvent).where(DomainChangeEvent.target_domain == target)
            )
        )
