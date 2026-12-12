"""Owned test-only ARQ process. No production config, lookup or network double server."""

import asyncio
import os
from unittest.mock import create_autospec

from aiogram import Bot
from arq import create_pool
from arq.connections import RedisSettings
from arq.worker import Worker
from redis.asyncio import Redis

from src.config.limits import Limits
from src.tasks import check_domain as check
from src.tasks.arq_config import WorkerSettings


async def main():
    queue = os.environ["WW_RESTORE_TEST_QUEUE"]
    assert queue.startswith("ww-intent-test:")
    pool = await create_pool(RedisSettings.from_dsn(os.environ["WW_RESTORE_TEST_REDIS_URL"]))

    async def offline(domain):
        # Actual original consumer has already committed its SQL receipt and
        # entered the ordinary WHOIS path. No lookup is made.
        print("OWNED_LOOKUP_ENTERED", flush=True)
        await asyncio.Event().wait()

    check.lookup_domain = create_autospec(check.lookup_domain, side_effect=offline)
    worker = Worker(
        WorkerSettings.functions,
        redis_pool=pool,
        queue_name=queue,
        burst=True,
        max_jobs=1,
        job_timeout=WorkerSettings.job_timeout,
        handle_signals=False,
        ctx={
            "limits": Limits(),
            "sync_redis": Redis(connection_pool=pool.connection_pool),
            "bot": create_autospec(Bot, instance=True),
        },
    )
    assert worker.in_progress_timeout_s == 970
    await worker.async_run()


if __name__ == "__main__":
    from scripts.release_lib.child_gate import permitted

    if not permitted(int(os.environ["WW_RESTORE_TEST_PERMIT_FD"])):
        raise SystemExit(125)
    asyncio.run(main())
