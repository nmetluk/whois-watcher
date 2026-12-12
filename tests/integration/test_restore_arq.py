"""Real shared marker970s, normal completion and owned worker-loss/047 fencing.

No970s sleep, TTL shortening or marker reset. Final fixture teardown removes
only its own known synthetic keys after all observations.
"""

from __future__ import annotations

import asyncio
import os
import signal
import subprocess
import sys
import time
from datetime import timedelta
from uuid import uuid4

import pytest
from arq import create_pool
from arq.connections import RedisSettings
from arq.worker import Worker, func
from sqlalchemy import update
from sqlalchemy.engine import make_url

from scripts.release_lib.drill_transfer import FdReader
from scripts.release_lib.state import process_identity
from src.db.models import WhoisCheckIntent
from src.db.repositories.whois_intents import Receipt, WhoisIntentRepository
from src.services import whois_intent_publisher as publisher
from src.services.restore_io import owned_thread
from src.services.restore_process import environment
from src.tasks.arq_config import WorkerSettings
from tests.integration import test_whois_intents as intent_tests
from tests.integration.test_whois_intents import stage

pytestmark = pytest.mark.arq
protocol = intent_tests.protocol


async def test_real_ordinary_marker_has_970s_even_default_off_and_normal_finish_removes_it(
    integration_redis_url,
):
    pool = await create_pool(RedisSettings.from_dsn(integration_redis_url))
    queue, identity = "restore-registry:" + uuid4().hex, uuid4().hex
    reached, release = asyncio.Event(), asyncio.Event()

    async def probe(ctx):
        reached.set()
        await release.wait()
        return "ordinary-complete"

    worker = Worker(
        [*WorkerSettings.functions, func(probe, name="ordinary-probe")],
        redis_pool=pool,
        queue_name=queue,
        burst=True,
        max_jobs=1,
        job_timeout=WorkerSettings.job_timeout,
        poll_delay=0.01,
        handle_signals=False,
        keep_result=30,
    )
    assert worker.in_progress_timeout_s == 970
    marker = "arq:in-progress:" + identity
    task = None
    try:
        job = await pool.enqueue_job("ordinary-probe", _queue_name=queue, _job_id=identity)
        task = asyncio.create_task(worker.async_run())
        await asyncio.wait_for(reached.wait(), 5)
        assert 900000 < await pool.pttl(marker) <= 970000
        assert worker.functions["ordinary-probe"].timeout_s is None
        assert worker.job_timeout_s == 60
        release.set()
        await asyncio.wait_for(task, 5)
        assert await job.result(timeout=2) == "ordinary-complete"
        assert await pool.pttl(marker) == -2
    finally:
        release.set()
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        with pytest.warns(DeprecationWarning, match="deprecated close"):
            await worker.close()
        await pool.delete(queue, marker, "arq:job:" + identity, "arq:result:" + identity)
        await pool.aclose()


@pytest.mark.skipif(sys.platform != "linux", reason="Actual Linux owned pidfd worker loss")
async def test_actual_worker_loss_keeps_marker_but_047_120s_lease_fences_old_receipt(
    protocol,
    integration_postgres_url,
    integration_redis_url,
):
    tx, user, queue, limits = protocol
    [row] = await stage(tx, user, queue, limits, [f"loss-{user.id}.com"])
    async with tx() as session:
        [publication] = await WhoisIntentRepository(session).claim_general(1, limits)
    await publisher.publish_one(queue, publication, limits)
    pg = make_url(integration_postgres_url)
    env = environment()
    env.update(
        BOT_TOKEN="123:TEST",
        WEBHOOK_BASE_URL="https://owned.invalid",
        WEBHOOK_SECRET="synthetic",
        POSTGRES_HOST=pg.host,
        POSTGRES_PORT=str(pg.port),
        POSTGRES_USER=pg.username,
        POSTGRES_PASSWORD=pg.password,
        POSTGRES_DB=pg.database,
        WW_RESTORE_TEST_QUEUE=queue.default_queue_name,
        WW_RESTORE_TEST_REDIS_URL=integration_redis_url,
    )
    read, write = os.pipe()
    env["WW_RESTORE_TEST_PERMIT_FD"] = str(read)
    child, pidfd = None, None
    marker = "arq:in-progress:" + publication.job_id

    def spawn():
        nonlocal child, pidfd
        child = subprocess.Popen(
            [sys.executable, "-m", "tests.integration.restore_worker_child"],
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            pass_fds=(read,),
        )
        start = process_identity(child.pid)
        assert start is not None
        pidfd = os.pidfd_open(child.pid)
        assert process_identity(child.pid) == start
        os.write(write, b"1")

    try:
        await owned_thread(spawn)
        os.close(read)
        read = None
        os.close(write)
        write = None
        reader = FdReader(child.stdout.fileno(), time.monotonic() + 30)
        assert (
            await owned_thread(reader.exact, len(b"OWNED_LOOKUP_ENTERED\n"))
            == b"OWNED_LOOKUP_ENTERED\n"
        )
        assert 900000 < await queue.pttl(marker) <= 970000
        async with tx() as session:
            intent = await session.get(WhoisCheckIntent, row.id)
            clock = await WhoisIntentRepository(session).clock()
            assert intent.state == "running" and intent.outcome is None
            assert limits.whois_intent_worker_lease_seconds == 120
            assert 0 < (intent.lease_until - clock).total_seconds() <= 120
            old = Receipt(
                intent.id, intent.dispatch_epoch, intent.lease_token, intent.target_domain
            )
        # Kill only our acknowledged exact process FD. No ARQ graceful shutdown
        # runs, so this is not cancellation masquerading as worker-loss proof.
        signal.pidfd_send_signal(pidfd, signal.SIGKILL)
        assert await owned_thread(child.wait, timeout=5) == -signal.SIGKILL
        after_loss = await queue.pttl(marker)
        assert 900000 < after_loss <= 970000
        async with tx() as session:
            repo = WhoisIntentRepository(session)
            intent = await session.get(WhoisCheckIntent, row.id)
            assert intent.state == "running" and intent.finished_at is None
            now = await repo.clock()
            await session.execute(
                update(WhoisCheckIntent)
                .where(WhoisCheckIntent.id == row.id)
                .values(
                    lease_until=now - timedelta(seconds=1),
                    next_attempt_at=now - timedelta(seconds=1),
                )
            )
        # Advance only our SQL lease clock boundary, never the970s Redis key.
        async with tx() as session:
            [replacement] = await WhoisIntentRepository(session).claim_general(1, limits)
            assert replacement.epoch == old.epoch + 1 and replacement.job_id != publication.job_id
            assert await WhoisIntentRepository(session).lock_receipt(old) is None
        await publisher.publish_one(queue, replacement, limits)
        assert 0 < await queue.pttl(marker) <= after_loss
        assert await queue.exists("arq:job:" + replacement.job_id)
        async with tx() as session:
            current = await session.get(WhoisCheckIntent, row.id)
            assert current.outcome is None and current.finished_at is None
            assert current.dispatch_epoch == replacement.epoch
    finally:
        for fd in (read, write):
            if fd is not None:
                os.close(fd)
        if child is not None:
            if child.poll() is None and pidfd is not None:
                signal.pidfd_send_signal(pidfd, signal.SIGKILL)
                # The child cannot pass its barrier if FD capture failed.
            await owned_thread(child.wait, timeout=5)
            child.stdout.close()
        if pidfd is not None:
            os.close(pidfd)
