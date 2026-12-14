"""Real pinned ARQ/Redis dispatch: old registry cannot rebind v1 jobs after re-add."""

import asyncio
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from aiogram import Bot
from arq import create_pool
from arq.connections import RedisSettings
from arq.worker import Worker
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import DomainChangeRecipient, UserDomain
from src.domain_history.vocabulary import HISTORY_FUNCTION, HISTORY_JOB_PREFIX
from src.services import domain_history_publish as publisher
from src.tasks import domain_history as consumer
from src.tasks import notify_dns_changes as legacy
from tests.integration.test_history_repository import history_fixture as history_database
from tests.integration.test_history_repository import stage
from tests.integration.test_history_sender import Transport

history_fixture = history_database
pytestmark = pytest.mark.arq


@pytest.mark.parametrize("delayed", [False, True])
async def test_old_registry_v1_failure_then_compatible_retry_and_legacy_positive(
    history_fixture, integration_redis_url, monkeypatch, delayed
):
    engine, name, users, subscriptions = history_fixture
    queue = await create_pool(RedisSettings.from_dsn(integration_redis_url))
    queue.default_queue_name = "ww-history-test:" + uuid4().hex
    transport = Transport()
    bot = Bot(token="123456:synthetic", session=transport)

    @asynccontextmanager
    async def sessions():
        async with AsyncSession(engine, expire_on_commit=False) as session:
            try:
                yield session
                await session.commit()
            except BaseException:
                await session.rollback()
                raise

    for module in (publisher, consumer, legacy):
        monkeypatch.setattr(module, "get_session", sessions)
    owned_jobs = []
    try:
        await stage(engine, name)
        async with sessions() as session:
            recipient = await session.scalar(
                select(DomainChangeRecipient).where(DomainChangeRecipient.user_id == users[0].id)
            )
            identity = str(recipient.id)
        jid = HISTORY_JOB_PREFIX + identity
        owned_jobs.append(jid)
        await publisher.publish_history(queue, [UUID(identity)])
        async with sessions() as session:
            recorded = await session.get(DomainChangeRecipient, UUID(identity))
            assert recorded.queue_state == "job_returned" and recorded.delivery_state == "awaiting"
            await session.execute(delete(UserDomain).where(UserDomain.id == subscriptions[0].id))
            replacement = UserDomain(
                user_id=users[0].id, domain=name, registrable_domain="example.com"
            )
            session.add(replacement)
            await session.flush()
            assert replacement.id != subscriptions[0].id
        assert await queue.exists("arq:job:" + jid)
        if delayed:
            future = (datetime.now(UTC) + timedelta(days=1)).timestamp() * 1000
            await queue.zadd(queue.default_queue_name, {jid: future})
            assert await queue.zscore(queue.default_queue_name, jid) == future
            # Explicitly make this known-own deferred job due; no waiting/global queue reset.
            await queue.zadd(queue.default_queue_name, {jid: 0})

        async def run(functions):
            worker = Worker(
                functions,
                redis_pool=queue,
                queue_name=queue.default_queue_name,
                ctx={"bot": bot},
                burst=True,
                max_burst_jobs=1,
                poll_delay=0,
                job_timeout=60,
                keep_result=10,
                handle_signals=False,
            )
            try:
                await asyncio.wait_for(worker.async_run(), 30)
                return worker
            finally:
                # Own worker must join before SQL fixture/resource teardown,
                # including a failed registry proof. No surviving dispatch.
                await asyncio.wait_for(worker.close(), 30)

        old = await run([legacy.send_dns_change_notice])
        assert old.jobs_failed == 1 and old.jobs_complete == 0 and transport.calls == []
        # A kept failure is still not proof of delivery. No new function alias/fallback.
        assert await queue.enqueue_job(HISTORY_FUNCTION, identity, _job_id=jid) is None
        # Explicit test expiry of this known-own result permits the SAME stable job ID retry.
        await queue.delete("arq:result:" + jid)
        assert await queue.enqueue_job(HISTORY_FUNCTION, identity, _job_id=jid) is not None
        compatible = await run([consumer.send_domain_history_notice_v1])
        assert compatible.jobs_complete == 1 and transport.calls == []  # old lifetime is gone
        legacy_jid = "ww-history-legacy:" + uuid4().hex
        owned_jobs.append(legacy_jid)
        assert (
            await queue.enqueue_job(
                "send_dns_change_notice", users[0].id, name, "a_changed", _job_id=legacy_jid
            )
            is not None
        )
        positive = await run([legacy.send_dns_change_notice])
        assert positive.jobs_complete == 1 and len(transport.calls) == 1
        assert transport.calls[0].chat_id == users[0].telegram_id
    finally:
        for jid in owned_jobs:
            await queue.delete("arq:job:" + jid, "arq:result:" + jid, "arq:in-progress:" + jid)
        await queue.delete(queue.default_queue_name, queue.default_queue_name + ":health-check")
        await queue.aclose()
        await bot.session.close()
