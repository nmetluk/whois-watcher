"""Ordinary bounded Redis7 admission and signed production wiring checks."""

import asyncio
from uuid import uuid4

import pytest
from redis.asyncio import Redis

from src.config.limits import Limits
from src.services.webapp_rate_limits import (
    SCRIPT,
    Budget,
    RateLimitUnavailableError,
    RedisApiRateLimiter,
)
from tests.webapp_rate_helpers import signed_client

pytestmark = pytest.mark.arq


@pytest.fixture
async def counters(integration_redis_url):
    user = int(uuid4().hex[:10], 16)
    one = Redis.from_url(integration_redis_url, decode_responses=True)
    two = Redis.from_url(integration_redis_url, decode_responses=True)
    try:
        yield one, two, user
    finally:
        for identity in [user, user + 1]:
            keys = [key async for key in one.scan_iter(f"webapp:rate:v1:{identity}:*")]
            if keys:
                await one.delete(*keys)
        await one.aclose()
        await two.aclose()


def key(user, name):
    return f"webapp:rate:v1:{user}:{name}"


async def test_atomic_decline_ttl_ceil_max_and_window_recovery(counters):
    redis, other, user = counters
    first, second = RedisApiRateLimiter(redis), RedisApiRateLimiter(other)
    budgets = (Budget("write", 1, 60), Budget("add", 1, 3600))
    assert (await first.admit(user, budgets)).retry_after == 0
    assert await redis.get(key(user, "write")) == "1"
    assert 0 < await redis.pttl(key(user, "write")) <= 60000
    assert 0 < await redis.pttl(key(user, "add")) <= 3600000
    await redis.pexpire(key(user, "write"), 25000)
    await redis.pexpire(key(user, "add"), 15000)
    before = await redis.pttl(key(user, "write"))
    retry = (await second.admit(user, budgets)).retry_after
    after = await redis.pttl(key(user, "write"))
    assert (after + 999) // 1000 <= retry <= (before + 999) // 1000
    assert await redis.get(key(user, "write")) == "1" and await redis.get(key(user, "add")) == "1"
    assert 0 < await redis.pttl(key(user, "write")) <= before
    # An exhausted narrow budget must not create/debit a fresh generic budget.
    await redis.delete(key(user, "write"))
    before_narrow = await redis.pttl(key(user, "add"))
    retry = (await first.admit(user, budgets)).retry_after
    after_narrow = await redis.pttl(key(user, "add"))
    assert (after_narrow + 999) // 1000 <= retry <= (before_narrow + 999) // 1000
    assert not await redis.exists(key(user, "write"))
    assert (await second.admit(user + 1, budgets)).retry_after == 0
    assert (await first.admit(user, (Budget("read", 1, 60),))).retry_after == 0
    await redis.pexpire(key(user, "add"), 1)
    await asyncio.sleep(0.01)
    assert (await second.admit(user, budgets)).retry_after == 0
    assert 0 < await redis.pttl(key(user, "add")) <= 3600000
    # Admitted increments also retain the original fixed window (not sliding).
    read_budget = (Budget("read", 2, 60),)
    assert (await first.admit(user + 1, read_budget)).retry_after == 0
    await redis.pexpire(key(user + 1, "read"), 25000)
    before_read = await redis.pttl(key(user + 1, "read"))
    assert (await second.admit(user + 1, read_budget)).retry_after == 0
    assert await redis.get(key(user + 1, "read")) == "2"
    assert 0 < await redis.pttl(key(user + 1, "read")) <= before_read
    assert (await first.admit(user + 1, read_budget)).retry_after > 0


async def test_two_clients_three_concurrent_attempts_and_recreation(
    counters, integration_redis_url
):
    one, two, user = counters
    budget = (Budget("read", 1, 60),)
    a, b = RedisApiRateLimiter(one), RedisApiRateLimiter(two)
    result = await asyncio.gather(
        a.admit(user, budget), b.admit(user, budget), a.admit(user, budget)
    )
    assert sum(r.retry_after == 0 for r in result) == 1
    assert await one.get(key(user, "read")) == "1"
    recreated = Redis.from_url(integration_redis_url, decode_responses=True)
    try:
        assert (await RedisApiRateLimiter(recreated).admit(user, budget)).retry_after > 0
        # EVAL works with a cold/cleared script cache without replaying mutations.
        await recreated.script_flush()
        assert (await RedisApiRateLimiter(recreated).admit(user + 1, budget)).retry_after == 0
    finally:
        await recreated.aclose()


@pytest.mark.parametrize(
    "bad", ["list", "float", "negative", "text", "huge", "leading-zero", "no-ttl"]
)
async def test_full_state_validation_precedes_any_write(counters, bad):
    redis, _, user = counters
    generic, narrow = key(user, "write"), key(user, "add")
    if bad == "list":
        await redis.rpush(narrow, "1")
    else:
        value = {
            "float": "1.5",
            "leading-zero": "01",
            "negative": "-1",
            "text": "bad",
            "huge": "99999999999999999999",
            "no-ttl": "1",
        }[bad]
        await redis.set(narrow, value)
        if bad != "no-ttl":
            await redis.pexpire(narrow, 60000)
    with pytest.raises(RateLimitUnavailableError):
        await RedisApiRateLimiter(redis).admit(
            user, (Budget("write", 2, 60), Budget("add", 2, 3600))
        )
    assert not await redis.exists(generic)
    # Invalid script arguments on a later key also leave earlier keys untouched.
    assert await redis.eval(SCRIPT, 2, generic, key(user, "read"), 2, 60000, 2, 0) == [-1, 0]
    assert not await redis.exists(generic)
    await redis.delete(narrow)
    assert (
        await RedisApiRateLimiter(redis).admit(
            user, (Budget("write", 2, 60), Budget("add", 2, 3600))
        )
    ).retry_after == 0


@pytest.mark.parametrize("mounted", [False, True])
async def test_signed_shared_api_accounting_active_limits_and_lifecycle(
    monkeypatch, counters, mounted
):
    one, two, user = counters
    limits = Limits(
        webapp_read_requests=1,
        webapp_write_requests=3,
        max_add_per_hour=1,
        max_downloads_per_day=1,
        webapp_export_requests=1,
    )
    from src.bot.webapp import rate_limits

    monkeypatch.setattr(
        rate_limits, "get_limits", lambda: Limits(webapp_read_requests=999, max_add_per_hour=999)
    )
    async with signed_client(monkeypatch, mounted, redis=one, limits=limits, user_id=user) as (
        c,
        prefix,
        headers,
        users,
        business,
        queue,
        audit,
    ):
        # Positive admitted invalid business payload counts as an attempt.
        response = await c.post(prefix + "/add", headers=headers, data=b"not-json")
        assert response.status == 400
        assert await one.get(key(user, "write")) == "1" and await one.get(key(user, "add")) == "1"
        response = await c.post(
            prefix + "/wishlist", headers=headers, json={"domain": "example.com"}
        )
        assert response.status == 429 and await response.json() == {"error": "rate_limited"}
        assert await one.get(key(user, "write")) == "1"
        assert (await c.get(prefix + "/domain/0", headers=headers)).status == 404
        assert (await c.head(prefix + "/export", headers=headers)).status == 429
        assert not await one.exists(key(user, "export"))
        # A non-limiter 501 still consumes an admitted generic write attempt.
        assert (await c.post(prefix + "/alerts/read", headers=headers, json={})).status == 501
        assert await one.get(key(user, "write")) == "2"
        business.assert_not_called()
        queue.enqueue_job.assert_not_awaited()
        audit.assert_not_awaited()
    assert await one.ping()  # subapp did not close the borrowed client
    # A recreated app with a different client retains the same counters.
    async with signed_client(monkeypatch, mounted, redis=two, limits=limits, user_id=user) as (
        c,
        prefix,
        headers,
        *_,
    ):
        assert (await c.get(prefix + "/domain/0", headers=headers)).status == 429
        assert (await c.post(prefix + "/wishlist", headers=headers, json={})).status == 429


@pytest.mark.parametrize("mounted", [False, True])
async def test_real_import_export_narrow_caps_and_unavailable_recovery(
    monkeypatch, counters, mounted
):
    redis, _, user = counters
    limits = Limits(
        webapp_read_requests=4,
        webapp_write_requests=4,
        max_downloads_per_day=1,
        webapp_export_requests=1,
    )
    # Seed only narrow budgets; blocked calls must not consume generic budgets/body.
    await RedisApiRateLimiter(redis).admit(user, (Budget("import", 1, 86400),))
    await RedisApiRateLimiter(redis).admit(user, (Budget("export", 1, 60),))
    async with signed_client(monkeypatch, mounted, redis=redis, limits=limits, user_id=user) as (
        c,
        prefix,
        headers,
        users,
        business,
        queue,
        audit,
    ):
        for method, path in [("POST", "/import"), ("GET", "/export"), ("HEAD", "/export")]:
            response = await c.request(method, prefix + path, headers=headers, data=b"not-a-file")
            assert response.status == 429
            assert int(response.headers["Retry-After"]) > 0
        assert not await redis.exists(key(user, "read")) and not await redis.exists(
            key(user, "write")
        )
        await redis.set(key(user, "read"), "broken", px=60000)
        response = await c.get(prefix + "/domain/0", headers=headers)
        assert response.status == 503 and await response.json() == {
            "error": "rate_limit_unavailable"
        }
        await redis.delete(key(user, "read"))
        assert (await c.get(prefix + "/domain/0", headers=headers)).status == 404
        business.assert_not_called()
        queue.enqueue_job.assert_not_awaited()
        audit.assert_not_awaited()


@pytest.mark.parametrize("mounted", [False, True])
@pytest.mark.parametrize("active,global_cap", [(1, 3), (3, 1)])
async def test_public_active_limits_override_global_in_both_directions(
    monkeypatch, counters, mounted, active, global_cap
):
    redis, _, user = counters
    from src.bot.webapp import rate_limits

    monkeypatch.setattr(rate_limits, "get_limits", lambda: Limits(webapp_read_requests=global_cap))
    async with signed_client(
        monkeypatch, mounted, redis=redis, limits=Limits(webapp_read_requests=active), user_id=user
    ) as (c, prefix, headers, users, business, queue, audit):
        for _ in range(active):
            assert (await c.get(prefix + "/domain/0", headers=headers)).status == 404
        assert (await c.get(prefix + "/domain/0", headers=headers)).status == 429
        assert await redis.get(key(user, "read")) == str(active)
        business.assert_not_called()
        queue.enqueue_job.assert_not_awaited()
        audit.assert_not_awaited()


@pytest.mark.parametrize("mounted", [False, True])
async def test_real_loopback_connection_failure_is_closed_then_healthy_app_recovers(
    monkeypatch, counters, mounted
):
    import socket

    healthy, _, user = counters
    with socket.socket() as reserved:
        reserved.bind(("127.0.0.1", 0))  # Owned, bound but not listening; never an external probe.
        broken = Redis(
            host="127.0.0.1",
            port=reserved.getsockname()[1],
            decode_responses=True,
            socket_connect_timeout=0.05,
        )
        try:
            async with signed_client(monkeypatch, mounted, redis=broken, user_id=user) as (
                c,
                prefix,
                headers,
                users,
                business,
                queue,
                audit,
            ):
                response = await c.post(
                    prefix + "/add", headers=headers, json={"domain": "example.com"}
                )
                assert response.status == 503
                assert await response.json() == {"error": "rate_limit_unavailable"}
                assert response.headers["Retry-After"] == "5"
                business.assert_not_called()
                queue.enqueue_job.assert_not_awaited()
                audit.assert_not_awaited()
        finally:
            await broken.aclose()
    async with signed_client(monkeypatch, mounted, redis=healthy, user_id=user) as (
        c,
        prefix,
        headers,
        *_,
    ):
        assert (await c.get(prefix + "/domain/0", headers=headers)).status == 404
