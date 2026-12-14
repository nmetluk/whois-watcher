"""Committed history boundaries, real FKs, independent sessions and competing senders."""

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.config.limits import Limits
from src.db.models import DNSCache, DomainChangeEvent, DomainChangeRecipient, User, UserDomain
from src.db.repositories.domain_history import (
    DomainHistoryRepository,
    EventDraft,
    HistoryKey,
    HistoryWindow,
)
from src.db.repositories.observations import ObservationRepository
from src.domain_history.snapshots import Context, Values, project

pytestmark = pytest.mark.arq


@pytest.fixture
async def history_fixture(real_db_session, request):
    engine = real_db_session.bind
    variant = getattr(request, "param", None)
    if variant == "long_ascii":
        name = uuid4().hex + "a" * 18 + ".example.com"
    elif variant == "long_idn":
        from src.utils.idn import normalize_domain

        name = normalize_domain("я" * 35 + uuid4().hex[:6] + ".example.com")
    else:
        assert variant is None
        name = uuid4().hex + ".example.com"
    async with AsyncSession(engine, expire_on_commit=False) as session:
        users = [User(telegram_id=uuid4().int % 10**14) for _ in range(2)]
        session.add_all(users)
        await session.flush()
        subscriptions = [
            UserDomain(user_id=user.id, domain=name, registrable_domain="example.com")
            for user in users
        ]
        session.add_all(subscriptions)
        await session.commit()
    try:
        yield engine, name, users, subscriptions
    finally:
        async with AsyncSession(engine) as session:
            await session.execute(delete(User).where(User.id.in_([user.id for user in users])))
            await session.execute(
                delete(DomainChangeEvent).where(DomainChangeEvent.target_domain == name)
            )
            await session.execute(delete(DNSCache).where(DNSCache.domain == name))
            await session.commit()


async def stage(engine, name, *, rollback=False):
    async with AsyncSession(engine) as session:
        token = await ObservationRepository(session).reserve("dns", name)
        await session.commit()
    async with AsyncSession(engine, expire_on_commit=False) as session:
        repo = DomainHistoryRepository(session)
        subscriptions = await repo.lock_subscriptions(token)
        order = ObservationRepository(session)
        row = await order.lock_current(token)
        assert row is not None
        row.a_records = ["192.0.2.2"]
        order.mark_accepted(row, token)
        payload = project(
            "dns",
            "a_changed",
            Values(a_records=["192.0.2.1"]),
            Values(a_records=["192.0.2.2"]),
            Context(ns_unchanged=True),
            Limits(),
        )
        pending = await repo.stage(
            token,
            subscriptions,
            [EventDraft("a_changed", payload, None)],
            detected_at=datetime.now(UTC),
            source="dns",
        )
        if rollback:
            await session.rollback()
        else:
            await session.commit()
        return pending


async def begin(engine, recipient_id):
    async with AsyncSession(engine, expire_on_commit=False) as session:
        attempt = await DomainHistoryRepository(session).begin_send(recipient_id)
        await session.commit()
        return attempt


async def test_real_cache_event_and_recipient_rollback_and_new_session(history_fixture):
    engine, name, users, subscriptions = history_fixture
    await stage(engine, name, rollback=True)
    async with AsyncSession(engine) as session:
        cache = await session.get(DNSCache, name)
        assert cache.observation_accepted == 0 and cache.a_records is None
        assert await session.scalar(select(func.count()).select_from(DomainChangeEvent)) == 0
        assert await session.scalar(select(func.count()).select_from(DomainChangeRecipient)) == 0
    pending = await stage(engine, name)
    assert len(pending) == 2
    async with AsyncSession(engine) as session:
        repo = DomainHistoryRepository(session)
        window = await repo.window(Limits())
        for user, sub in zip(users, subscriptions, strict=True):
            rows = await repo.page(user.id, sub.id, window, limit=3)
            assert len(rows) == 1 and rows[0].original_domain == name
            assert rows[0].event.payload["new"]["values"]["a_records"] == ["192.0.2.2"]
            assert rows[0].recipient.user_id == user.id
            assert not await repo.owns(user.id, subscriptions[1 - subscriptions.index(sub)].id)
        assert await repo.page(users[1].id, subscriptions[0].id, window, limit=3) == []


async def test_concurrent_begin_is_one_attempt_and_unknown_never_replayed(history_fixture):
    engine, name, _, _ = history_fixture
    recipient = (await stage(engine, name))[0]
    results = await asyncio.gather(begin(engine, recipient), begin(engine, recipient))
    attempts = [attempt for attempt in results if attempt is not None]
    assert len(attempts) == 1
    attempt = attempts[0]
    assert attempt.item.event.payload == attempt.payload.model_dump(
        mode="json", by_alias=True, exclude_unset=True
    )
    async with AsyncSession(engine) as session:
        repo = DomainHistoryRepository(session)
        assert await repo.finish_send(recipient, attempt.attempt_token, unknown="network_unknown")
        await session.commit()
    assert await begin(engine, recipient) is None
    async with AsyncSession(engine) as session:
        row = await session.get(DomainChangeRecipient, recipient)
        assert row.delivery_state == "unknown" and row.error_code == "network_unknown"
        assert row.telegram_message_id is None and row.attempt_token == attempt.attempt_token


async def test_current_toggle_policy_and_publisher_cannot_lower_consumer_acceptance(
    history_fixture,
):
    engine, name, users, subscriptions = history_fixture
    pending = await stage(engine, name)
    async with AsyncSession(engine) as session:
        await session.execute(
            update(UserDomain)
            .where(UserDomain.id == subscriptions[0].id)
            .values(mute_ip_same_ns=True)
        )
        own = await session.scalar(
            select(DomainChangeRecipient).where(DomainChangeRecipient.user_id == users[0].id)
        )
        own_id = own.id
        await session.commit()
    assert await begin(engine, own_id) is None
    other = next(recipient for recipient in pending if recipient != own_id)
    attempt = await begin(engine, other)
    async with AsyncSession(engine) as session:
        repo = DomainHistoryRepository(session)
        assert await repo.finish_send(other, attempt.attempt_token, message_id=77)
        await repo.mark_queue(other, "job_returned")
        await session.commit()
    async with AsyncSession(engine) as session:
        own = await session.get(DomainChangeRecipient, own_id)
        accepted = await session.get(DomainChangeRecipient, other)
        assert own.delivery_state == "suppressed" and own.reason == "same_ns"
        assert own.attempt_token is None
        assert accepted.delivery_state == "telegram_accepted"
        assert accepted.telegram_message_id == 77 and accepted.accepted_at is not None
        assert accepted.queue_state == "pending"  # ack never rewrites consumer evidence
    assert await begin(engine, other) is None


async def test_delete_readd_has_no_old_recipient_and_other_owner_keeps_event(history_fixture):
    engine, name, users, subscriptions = history_fixture
    await stage(engine, name)
    async with AsyncSession(engine, expire_on_commit=False) as session:
        old_id = await session.scalar(
            select(DomainChangeRecipient.id).where(DomainChangeRecipient.user_id == users[0].id)
        )
        await session.execute(delete(UserDomain).where(UserDomain.id == subscriptions[0].id))
        replacement = UserDomain(user_id=users[0].id, domain=name, registrable_domain="example.com")
        session.add(replacement)
        await session.commit()
        replacement_id = replacement.id
    assert await begin(engine, old_id) is None
    async with AsyncSession(engine) as session:
        repo = DomainHistoryRepository(session)
        window = await repo.window(Limits())
        assert await repo.page(users[0].id, replacement_id, window, limit=10) == []
        assert len(await repo.page(users[1].id, subscriptions[1].id, window, limit=10)) == 1


async def test_equal_recorded_times_keyset_does_not_skip_or_duplicate(history_fixture):
    engine, name, users, subscriptions = history_fixture
    await stage(engine, name)
    async with AsyncSession(engine) as session:
        event = await session.scalar(select(DomainChangeEvent))
        clone = DomainChangeEvent(
            id=uuid4(),
            observation_id=uuid4(),
            schema_version=event.schema_version,
            subsystem=event.subsystem,
            kind=event.kind,
            target_domain=event.target_domain,
            scope=event.scope,
            cache_generation=event.cache_generation,
            observation_order=event.observation_order + 1,
            detected_at=event.detected_at,
            previous_observed_at=event.previous_observed_at,
            recorded_at=event.recorded_at,
            producer=event.producer,
            source_code=event.source_code,
            payload=event.payload,
        )
        session.add(clone)
        await session.flush()
        session.add(
            DomainChangeRecipient(
                id=uuid4(),
                event_id=clone.id,
                user_domain_id=subscriptions[0].id,
                user_id=users[0].id,
                recorded_at=clone.recorded_at,
                subsystem=clone.subsystem,
                queue_state="pending",
                delivery_state="awaiting",
            )
        )
        await session.commit()
    async with AsyncSession(engine) as session:
        repo = DomainHistoryRepository(session)
        window = await repo.window(Limits())
        first = await repo.page(users[0].id, subscriptions[0].id, window, limit=1)
        key = HistoryKey(first[0].recipient.recorded_at, first[0].recipient.id)
        second = await repo.page(users[0].id, subscriptions[0].id, window, limit=1, before=key)
        assert len(first) == len(second) == 1
        assert first[0].recipient.recorded_at == second[0].recipient.recorded_at
        assert first[0].recipient.id.int > second[0].recipient.id.int
        assert (
            await repo.page(
                users[0].id,
                subscriptions[0].id,
                window,
                limit=1,
                before=HistoryKey(second[0].recipient.recorded_at, second[0].recipient.id),
            )
            == []
        )


async def test_retention_read_cutoff_before_cleanup_and_bounded_orphan_cleanup(history_fixture):
    engine, name, users, subscriptions = history_fixture
    await stage(engine, name)
    async with AsyncSession(engine) as session:
        repo = DomainHistoryRepository(session)
        now = datetime.now(UTC) + timedelta(days=100)
        future = HistoryWindow(now, now - timedelta(days=90))
        assert await repo.page(users[0].id, subscriptions[0].id, future, limit=10) == []
        await session.execute(delete(User).where(User.id.in_([user.id for user in users])))
        counts = await repo.cleanup(Limits(history_cleanup_batch=1, history_cleanup_chunks=1))
        assert counts == (0, 1)  # cascaded recipient lifetimes, one orphan event removed
        await session.commit()


async def test_retention_event_delete_cannot_cascade_past_recipient_budget(history_fixture):
    engine, name, _, subscriptions = history_fixture
    await stage(engine, name)
    old = datetime.now(UTC) - timedelta(days=91)
    async with AsyncSession(engine) as session:
        event = await session.scalar(select(DomainChangeEvent))
        expired = DomainChangeEvent(
            id=uuid4(),
            observation_id=uuid4(),
            schema_version=1,
            subsystem="dns",
            kind="a_changed",
            target_domain=name,
            scope="original",
            cache_generation=event.cache_generation,
            observation_order=2,
            detected_at=old,
            previous_observed_at=None,
            recorded_at=old,
            producer="check_dns",
            source_code="dns",
            payload=event.payload,
        )
        session.add(expired)
        await session.flush()
        for sub in subscriptions:
            session.add(
                DomainChangeRecipient(
                    id=uuid4(),
                    event_id=expired.id,
                    user_domain_id=sub.id,
                    user_id=sub.user_id,
                    recorded_at=old,
                    subsystem="dns",
                    queue_state="pending",
                    delivery_state="awaiting",
                )
            )
        expired_id = expired.id
        await session.commit()
    cap = Limits(history_cleanup_batch=1, history_cleanup_chunks=1)
    async with AsyncSession(engine) as session:
        repo = DomainHistoryRepository(session)
        assert (await repo.retention_backlog(cap))[0] == 2
        assert await repo.cleanup(cap) == (1, 0)
        await session.commit()
    async with AsyncSession(engine) as session:
        assert await session.get(DomainChangeEvent, expired_id) is not None
        remaining = list(
            await session.scalars(
                select(DomainChangeRecipient).where(DomainChangeRecipient.event_id == expired_id)
            )
        )
        assert len(remaining) == 1  # event cascade must not bypass the one-recipient budget
        assert await DomainHistoryRepository(session).cleanup(cap) == (1, 1)
        await session.commit()
    async with AsyncSession(engine) as session:
        assert await session.get(DomainChangeEvent, expired_id) is None
        assert (await DomainHistoryRepository(session).retention_backlog(cap)) == (0, None)


async def test_send_evidence_and_journal_mirror_do_not_invert_bulk_owner_lock_order(
    history_fixture,
):
    from sqlalchemy import text

    from src.db.repositories.notifications import NotificationRepository

    engine, name, users, subscriptions = history_fixture
    pending = await stage(engine, name)
    recipient = pending[0]
    attempt = await begin(engine, recipient)
    owner = attempt.user.id
    sub_id = attempt.item.recipient.user_domain_id
    pid = asyncio.get_running_loop().create_future()

    async def finish():
        async with AsyncSession(engine) as session:
            pid.set_result((await session.execute(text("SELECT pg_backend_pid()"))).scalar_one())
            accepted = await DomainHistoryRepository(session).finish_send(
                recipient, attempt.attempt_token, message_id=7
            )
            if accepted:
                await NotificationRepository(session).record_sent(
                    user_id=owner, domain=name, notification_type="dns_a_change"
                )
            await session.commit()
            return accepted

    async with AsyncSession(engine) as bulk:
        await bulk.execute(select(User).where(User.id == owner).with_for_update())
        task = asyncio.create_task(finish())
        try:
            backend = await asyncio.wait_for(pid, 10)
            # Both the safe owner-first path and the old recipient→mirror FK path
            # block here. Confirm a REAL server lock wait before issuing the delete.
            async with AsyncSession(engine) as inspect:
                for _ in range(100):
                    waiting = await inspect.scalar(
                        text("SELECT wait_event_type FROM pg_stat_activity WHERE pid=:pid"),
                        {"pid": backend},
                    )
                    if waiting == "Lock":
                        break
                    await asyncio.sleep(0.05)
                else:
                    raise AssertionError("own_sender_did_not_reach_controlled_lock_wait")
            await bulk.execute(delete(UserDomain).where(UserDomain.id == sub_id))
            await bulk.commit()
            assert await asyncio.wait_for(task, 10) is False
        finally:
            if not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
    async with AsyncSession(engine) as session:
        assert await session.get(DomainChangeRecipient, recipient) is None
