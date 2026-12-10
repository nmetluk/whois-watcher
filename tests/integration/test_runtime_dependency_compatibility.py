"""Real RedisStorage/event isolation and ARQ lifecycle for the frozen runtime graph."""

import asyncio
from uuid import uuid4

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import DefaultKeyBuilder, StorageKey
from aiogram.fsm.storage.redis import RedisStorage
from arq import ArqRedis
from arq.connections import RedisSettings, create_pool
from arq.jobs import Job
from arq.worker import Worker, func
from redis.asyncio import Redis

pytestmark = pytest.mark.arq


async def test_real_fsm_storage_ttl_isolation_clear_and_close(integration_redis_url):
    prefix = "task0135:" + uuid4().hex
    redis = Redis.from_url(integration_redis_url)
    storage = RedisStorage(
        redis, key_builder=DefaultKeyBuilder(prefix=prefix), state_ttl=30, data_ttl=60
    )
    isolation = storage.create_isolation(lock_kwargs={"timeout": 30})
    one = StorageKey(bot_id=123, chat_id=99, user_id=99)
    two = StorageKey(bot_id=123, chat_id=99, user_id=100)
    context = FSMContext(storage, one)
    other = FSMContext(storage, two)
    inside = 0

    async def isolated():
        nonlocal inside
        async with isolation.lock(one):
            inside += 1
            await asyncio.sleep(0)
            assert inside == 1
            inside -= 1

    try:
        await context.set_state("ordinary:waiting")
        await context.set_data({"domain": "example.com", "enabled": False})
        assert await context.get_state() == "ordinary:waiting"
        assert await context.get_data() == {"domain": "example.com", "enabled": False}
        assert await other.get_state() is None and await other.get_data() == {}
        for part, cap in [("state", 30), ("data", 60)]:
            assert 0 < await redis.ttl(storage.key_builder.build(one, part)) <= cap
        await asyncio.gather(isolated(), isolated())
        assert not await redis.exists(storage.key_builder.build(one, "lock"))
        await context.clear()
        assert await context.get_state() is None and await context.get_data() == {}
    finally:
        for key in await redis.keys(prefix + ":*"):
            await redis.delete(key)
        await isolation.close()
        await storage.close()


async def test_real_arq_job_none_worker_result_and_shutdown(integration_redis_url):
    from urllib.parse import urlparse

    url = urlparse(integration_redis_url)
    pool = await create_pool(
        RedisSettings(host=url.hostname, port=url.port, database=int(url.path.lstrip("/")))
    )
    queue = "task0135:queue:" + uuid4().hex
    job_id = "task0135:job:" + uuid4().hex
    lifecycle = []

    async def startup(ctx):
        ctx["marker"] = "injected"
        lifecycle.append("startup")

    async def shutdown(ctx):
        assert ctx["marker"] == "injected"
        lifecycle.append("shutdown")

    async def ordinary(ctx, value):
        assert isinstance(ctx["redis"], ArqRedis) and ctx["marker"] == "injected"
        return {"value": value + 1, "ordinary": True}

    worker = Worker(
        [func(ordinary, name="ordinary")],
        redis_pool=pool,
        queue_name=queue,
        burst=True,
        poll_delay=0.01,
        max_jobs=1,
        handle_signals=False,
        on_startup=startup,
        on_shutdown=shutdown,
    )
    try:
        job = await pool.enqueue_job("ordinary", 7, _queue_name=queue, _job_id=job_id)
        assert isinstance(job, Job)
        assert await pool.enqueue_job("ordinary", 7, _queue_name=queue, _job_id=job_id) is None
        await worker.async_run()
        assert await job.result(timeout=2) == {"value": 8, "ordinary": True}
        assert lifecycle == ["startup"]
        # ARQ0.28 calls Redis5's deprecated close alias. Assert the exact existing
        # upstream warning; do not suppress unrelated compatibility warnings.
        with pytest.warns(DeprecationWarning, match="deprecated close"):
            await worker.close()
        assert lifecycle == ["startup", "shutdown"]
    finally:
        await pool.delete(
            queue, "arq:job:" + job_id, "arq:result:" + job_id, "arq:in-progress:" + job_id
        )
        await pool.aclose()
