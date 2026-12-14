"""Actual DNS worker → real PostgreSQL cache/history → post-commit queue boundary."""

import asyncio
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from unittest.mock import create_autospec
from uuid import uuid4

import pytest
from arq import ArqRedis
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config.settings import Settings
from src.db.models import DNSCache, DomainChangeEvent, DomainChangeRecipient, User, UserDomain
from src.dns_monitor import DNSError, DNSRecords
from src.tasks import check_dns as worker

pytestmark = pytest.mark.arq


@pytest.fixture
async def worker_fixture(real_db_session, monkeypatch):
    engine = real_db_session.bind
    name = uuid4().hex + ".example.com"
    async with AsyncSession(engine, expire_on_commit=False) as session:
        user = User(telegram_id=uuid4().int % 10**14)
        session.add(user)
        await session.flush()
        sub = UserDomain(user_id=user.id, domain=name, registrable_domain="example.com")
        session.add(sub)
        await session.commit()

    @asynccontextmanager
    async def session_factory():
        async with AsyncSession(engine, expire_on_commit=False) as session:
            try:
                yield session
                await session.commit()
            except BaseException:
                await session.rollback()
                raise

    monkeypatch.setattr(worker, "get_session", session_factory)
    monkeypatch.setattr("src.services.domain_history_publish.get_session", session_factory)
    queue = create_autospec(ArqRedis, instance=True)
    queue.enqueue_job.return_value = None
    ctx = {"redis": queue, "settings": Settings(domain_history_enabled=True)}
    resolver = create_autospec(worker.resolve_records)
    monkeypatch.setattr(worker, "resolve_records", resolver)
    try:
        yield engine, name, ctx, resolver, sub, queue
    finally:
        async with AsyncSession(engine) as session:
            await session.execute(delete(User).where(User.id == user.id))
            await session.execute(
                delete(DomainChangeEvent).where(DomainChangeEvent.target_domain == name)
            )
            await session.execute(delete(DNSCache).where(DNSCache.domain == name))
            await session.commit()


def records(name, ip):
    return DNSRecords(
        domain=name, is_reachable=True, a_records=[ip], ns_records=["ns1.example.com"]
    )


@pytest.mark.parametrize("enabled", [False, True])
async def test_baseline_then_ip_rotation_with_same_ns_no_double_publication(
    worker_fixture, enabled
):
    engine, name, ctx, resolver, sub, queue = worker_fixture
    ctx["settings"] = Settings(domain_history_enabled=enabled)
    resolver.return_value = records(name, "192.0.2.1")
    await worker._check_dns_locked(name, ctx)
    queue.enqueue_job.assert_not_awaited()  # sparse reservation is not a previous observation
    resolver.return_value = records(name, "192.0.2.2")
    await worker._check_dns_locked(name, ctx)
    assert queue.enqueue_job.await_count == 1
    call = queue.enqueue_job.await_args
    async with AsyncSession(engine) as session:
        events = list(
            await session.scalars(
                select(DomainChangeEvent).where(DomainChangeEvent.target_domain == name)
            )
        )
        cache = await session.get(DNSCache, name)
        assert cache.observation_accepted == 2 and cache.a_records == ["192.0.2.2"]
        if enabled:
            assert len(events) == 1
            payload = events[0].payload
            assert payload["old"]["values"]["a_records"] == ["192.0.2.1"]
            assert payload["new"]["values"]["a_records"] == ["192.0.2.2"]
            assert payload["context"]["values"]["ns_unchanged"] is True
            assert payload["context"]["values"]["old_ns"] == ["ns1.example.com"]
            recipient = await session.scalar(
                select(DomainChangeRecipient).where(DomainChangeRecipient.user_domain_id == sub.id)
            )
            assert call.args == ("send_domain_history_notice_v1", str(recipient.id))
            assert call.kwargs == {"_job_id": "history:v1:" + str(recipient.id)}
            assert recipient.queue_state == "dedup_unconfirmed"
            assert recipient.delivery_state == "awaiting"
        else:
            assert events == []
            assert call.args == ("send_dns_change_notice", sub.user_id, name, "a_changed")
            assert call.kwargs["ns_unchanged"] is True


async def test_error_before_first_success_is_not_record_deletion_or_recovery(worker_fixture):
    engine, name, ctx, resolver, _, queue = worker_fixture
    resolver.return_value = DNSError(domain=name, error_type="timeout", message="synthetic secret")
    await worker._check_dns_locked(name, ctx)
    resolver.return_value = records(name, "192.0.2.3")
    await worker._check_dns_locked(name, ctx)
    queue.enqueue_job.assert_not_awaited()
    async with AsyncSession(engine) as session:
        assert not list(await session.scalars(select(DomainChangeEvent)))
        row = await session.get(DNSCache, name)
        assert row.observation_accepted == 2 and row.last_successful_check_at is not None


async def test_delayed_observation_cannot_change_cache_or_history_after_newer_commit(
    worker_fixture,
):
    engine, name, ctx, resolver, _, queue = worker_fixture
    resolver.return_value = records(name, "192.0.2.1")
    await worker._check_dns_locked(name, ctx)
    waiting = asyncio.Event()
    release = asyncio.Event()
    count = 0

    async def resolve(domain):
        nonlocal count
        count += 1
        if count == 1:
            waiting.set()
            await release.wait()
            return records(domain, "192.0.2.1")
        return records(domain, "192.0.2.2")

    resolver.side_effect = resolve
    older = asyncio.create_task(worker._check_dns_locked(name, ctx))
    try:
        await asyncio.wait_for(waiting.wait(), 2)
        await worker._check_dns_locked(name, ctx)
    finally:
        release.set()
        await older
    assert queue.enqueue_job.await_count == 1
    async with AsyncSession(engine) as session:
        row = await session.get(DNSCache, name)
        assert row.observation_accepted == 3 and row.a_records == ["192.0.2.2"]
        events = list(await session.scalars(select(DomainChangeEvent)))
        assert len(events) == 1 and events[0].observation_order == 3
        assert events[0].previous_observed_at is not None
        assert events[0].detected_at <= datetime.now(UTC)


async def test_partial_error_retains_good_records_without_fabricated_new_ns_observation(
    worker_fixture,
):
    engine, name, ctx, resolver, _, queue = worker_fixture
    resolver.return_value = records(name, "192.0.2.1")
    await worker._check_dns_locked(name, ctx)
    resolver.return_value = DNSError(
        domain=name, error_type="timeout", message="private resolver data", incomplete=True
    )
    await worker._check_dns_locked(name, ctx)
    assert queue.enqueue_job.await_count == 1
    async with AsyncSession(engine) as session:
        event = await session.scalar(select(DomainChangeEvent))
        assert event.kind == "became_unreachable"
        assert event.payload["context"]["values"]["new_ns"] is None
        assert event.payload["context"]["values"]["ns_unchanged"] is None
        assert event.payload["context"]["values"]["whois_ns"] is None
        assert event.payload["context"]["values"]["incomplete"] is True
        assert "private resolver" not in str(event.payload)
        row = await session.get(DNSCache, name)
        assert row.a_records == ["192.0.2.1"] and row.ns_records == ["ns1.example.com"]
