"""Bounded HTTP admission tests through both signed public factories."""

import asyncio
import json
import time
from unittest.mock import AsyncMock, create_autospec

import pytest
from aiohttp import web
from pydantic import ValidationError
from redis.asyncio import Redis

from src.bot.webapp import api
from src.config.limits import Limits
from src.services.webapp_rate_limits import (
    Admission,
    ApiRateLimiter,
    Budget,
    RateLimitUnavailableError,
    RedisApiRateLimiter,
)
from tests.unit.test_webapp_auth import BOT_TOKEN, _build_init_data
from tests.webapp_rate_helpers import signed_client


@pytest.mark.parametrize(
    "field",
    [
        "webapp_read_requests",
        "webapp_read_window_seconds",
        "webapp_write_requests",
        "webapp_write_window_seconds",
        "webapp_export_requests",
        "webapp_export_window_seconds",
        "webapp_rate_timeout_seconds",
        "webapp_rate_unavailable_retry_seconds",
        "max_add_per_hour",
        "max_downloads_per_day",
    ],
)
@pytest.mark.parametrize("value", [0, -1])
def test_positive_limits(field, value):
    with pytest.raises(ValidationError):
        Limits(**{field: value})


def test_env_limits(monkeypatch):
    monkeypatch.setenv("WEBAPP_READ_REQUESTS", "2")
    assert Limits().webapp_read_requests == 2
    monkeypatch.setenv("WEBAPP_READ_REQUESTS", "0")
    with pytest.raises(ValidationError):
        Limits()


@pytest.mark.parametrize("mounted", [False, True])
async def test_every_registered_route_is_gated_before_body_and_business(monkeypatch, mounted):
    limiter = create_autospec(ApiRateLimiter, instance=True)
    limiter.admit.return_value = Admission(11)
    body_read = create_autospec(
        web.Request.read, side_effect=AssertionError("body read before gate")
    )
    monkeypatch.setattr(web.Request, "read", body_read)
    limits = Limits(
        webapp_read_requests=2,
        webapp_write_requests=3,
        max_add_per_hour=4,
        max_downloads_per_day=6,
        webapp_export_requests=7,
    )
    monkeypatch.setattr(api, "get_limits", lambda: Limits(webapp_read_requests=999))
    async with signed_client(monkeypatch, mounted, limiter=limiter, limits=limits) as (
        client,
        prefix,
        headers,
        users,
        business,
        queue,
        audit,
    ):
        app = api.create_webapp_app(settings=api.Settings(), limits=limits, rate_limiter=limiter)
        for route in app.router.routes():
            method = route.method
            path = (
                route.resource.canonical.replace("{domain_id}", "1")
                .replace("{group_id}", "2")
                .replace("{domain}", "example.com")
            )
            response = await client.request(
                method, prefix + path + "?q=/add/export/import", headers=headers, data=b"malformed"
            )
            assert response.status == 429, (method, path)
            if method != "HEAD":
                assert await response.json() == {"error": "rate_limited"}
            else:
                assert await response.read() == b""
            assert response.headers["Retry-After"] == "11"
            assert response.headers["Cache-Control"] == "no-store"
            assert "Retry-After" in response.headers["Access-Control-Expose-Headers"]
            expected = (
                (Budget("read", 2, 60),) if method in {"GET", "HEAD"} else (Budget("write", 3, 60),)
            )
            if method == "POST" and path in {"/add", "/wishlist"}:
                expected += (Budget("add", 4, 3600),)
            if method == "POST" and path == "/import":
                expected += (Budget("import", 6, 86400),)
            if method in {"GET", "HEAD"} and path == "/export":
                expected += (Budget("export", 7, 60),)
            limiter.admit.assert_awaited_with(142, expected)
            assert expected[0].maximum == (2 if method in {"GET", "HEAD"} else 3)
        # Unmatched paths/methods still consume only the generic method class.
        for method, path in [("GET", "/not-export"), ("PUT", "/export")]:
            assert (await client.request(method, prefix + path, headers=headers)).status == 429
            assert [b.name for b in limiter.admit.await_args.args[1]] == [
                "read" if method == "GET" else "write"
            ]
        body_read.assert_not_called()
        business.assert_not_called()
        queue.enqueue_job.assert_not_awaited()
        audit.assert_not_awaited()
        assert users.get_by_telegram_id.await_count > 1


@pytest.mark.parametrize("mounted", [False, True])
@pytest.mark.parametrize("mode", ["missing", "down", "timeout", "bad-result", "script-error"])
async def test_fail_closed_and_unauthorized_exemptions(monkeypatch, mounted, mode):
    redis = create_autospec(Redis, instance=True)
    redis.eval = AsyncMock(spec=Redis.eval)
    if mode == "down":
        redis.eval.side_effect = ConnectionError("synthetic secret redis address")
    elif mode == "script-error":
        from redis.exceptions import ResponseError

        redis.eval.side_effect = ResponseError("synthetic script failure")
    elif mode == "timeout":

        async def stalled(*args):
            await asyncio.Event().wait()

        redis.eval.side_effect = stalled
    else:
        redis.eval.return_value = [True, 0]
    limiter = RedisApiRateLimiter(None if mode == "missing" else redis)
    async with signed_client(
        monkeypatch,
        mounted,
        limiter=limiter,
        limits=Limits(webapp_rate_timeout_seconds=0.01, webapp_rate_unavailable_retry_seconds=9),
    ) as (c, prefix, headers, users, business, queue, audit):
        for method, path in [("GET", "/domain/0"), ("POST", "/add")]:
            response = await c.request(method, prefix + path, headers=headers, data=b"not-json")
            assert response.status == 503
            assert await response.json() == {"error": "rate_limit_unavailable"}
            assert response.headers["Retry-After"] == "9"
            assert response.headers["Cache-Control"] == "no-store"
        assert redis.eval.await_count == (0 if mode == "missing" else 2)
        calls = redis.eval.await_count
        lookups = users.get_by_telegram_id.await_count
        for raw in [
            None,
            "invalid",
            _build_init_data(
                {"auth_date": str(int(time.time()) - 999999), "user": json.dumps({"id": 1142})},
                BOT_TOKEN,
            ),
        ]:
            response = await c.post(
                prefix + "/add", headers={} if raw is None else {"X-Telegram-Init-Data": raw}
            )
            assert response.status == 401
        assert redis.eval.await_count == calls
        assert users.get_by_telegram_id.await_count == lookups
        response = await c.options(prefix + "/export", headers={"Origin": "https://app.example"})
        assert response.status == 204 and redis.eval.await_count == calls
        if mounted:
            assert (await c.get("/health")).status == 200
            assert (await c.post("/webhook", data=b"{}")).status == 401
            assert (await c.get("/assets/ordinary.js")).status == 404
            assert redis.eval.await_count == calls
        business.assert_not_called()
        queue.enqueue_job.assert_not_awaited()
        audit.assert_not_awaited()


async def test_cancelled_error_is_not_swallowed():
    from aiohttp.test_utils import make_mocked_request

    from src.bot.webapp.dependencies import WEBAPP_LIMITS, WEBAPP_RATE_LIMITER, WEBAPP_USER
    from src.bot.webapp.rate_limits import rate_limit_middleware
    from src.db.models import User

    app = web.Application()
    limiter = create_autospec(ApiRateLimiter, instance=True)
    limiter.admit.side_effect = asyncio.CancelledError
    app[WEBAPP_RATE_LIMITER] = limiter
    app[WEBAPP_LIMITS] = Limits()
    request = make_mocked_request("GET", "/portfolio", app=app)
    request[WEBAPP_USER] = User(id=142)
    handler = AsyncMock(spec=api.portfolio)
    with pytest.raises(asyncio.CancelledError):
        await rate_limit_middleware(request, handler)
    handler.assert_not_awaited()


@pytest.mark.parametrize(
    "result", [None, [], [1], [1, 0, 0], [1, "0"], [0, 0], [-1, 0], [1, 1], [0, -1]]
)
async def test_script_result_validation(result):
    redis = create_autospec(Redis, instance=True)
    redis.eval = AsyncMock(spec=Redis.eval)
    redis.eval.return_value = result
    with pytest.raises(RateLimitUnavailableError):
        await RedisApiRateLimiter(redis).admit(1, (Budget("read", 1, 60),))


async def test_standalone_public_factory_without_redis_is_unavailable(monkeypatch):
    async with signed_client(monkeypatch, False) as (
        c,
        prefix,
        headers,
        users,
        business,
        queue,
        audit,
    ):
        response = await c.get("/domain/0", headers=headers)
        assert response.status == 503
        assert await response.json() == {"error": "rate_limit_unavailable"}
        assert response.headers["Retry-After"] == "5"
        business.assert_not_called()
        queue.enqueue_job.assert_not_awaited()
        audit.assert_not_awaited()


@pytest.mark.parametrize("mounted", [False, True])
async def test_admitted_router_errors_and_unregistered_verbs_keep_semantics(monkeypatch, mounted):
    limiter = create_autospec(ApiRateLimiter, instance=True)
    limiter.admit.return_value = Admission()
    async with signed_client(monkeypatch, mounted, limiter=limiter) as (
        c,
        prefix,
        headers,
        users,
        business,
        queue,
        audit,
    ):
        assert (await c.get(prefix + "/not-found", headers=headers)).status == 404
        assert (await c.put(prefix + "/export", headers=headers)).status == 405
        assert [b.name for b in limiter.admit.await_args.args[1]] == ["write"]
        count = limiter.admit.await_count
        assert (await c.request("TRACE", prefix + "/export", headers=headers)).status == 405
        assert limiter.admit.await_count == count
        business.assert_not_called()
        queue.enqueue_job.assert_not_awaited()
        audit.assert_not_awaited()
