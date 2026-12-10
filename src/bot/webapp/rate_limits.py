"""Authenticated WebApp admission before body parsing and business I/O."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

from aiohttp import web

from src.bot.webapp.dependencies import WEBAPP_LIMITS, WEBAPP_RATE_LIMITER, WEBAPP_USER
from src.config.limits import Limits, get_limits
from src.services.webapp_rate_limits import Budget


def budgets_for(method: str, route_name: str | None, limits: Limits) -> tuple[Budget, ...]:
    if method in {"GET", "HEAD"}:
        result: tuple[Budget, ...] = (
            Budget("read", limits.webapp_read_requests, limits.webapp_read_window_seconds),
        )
        if route_name == "webapp-export":
            result += (
                Budget(
                    "export", limits.webapp_export_requests, limits.webapp_export_window_seconds
                ),
            )
        return result
    if method in {"POST", "PATCH", "PUT", "DELETE"}:
        result = (
            Budget("write", limits.webapp_write_requests, limits.webapp_write_window_seconds),
        )
        if method == "POST":
            if route_name in {"webapp-add", "webapp-wishlist-add"}:
                result += (Budget("add", limits.max_add_per_hour, 3600),)
            elif route_name == "webapp-upload":
                result += (Budget("import", limits.max_downloads_per_day, 86400),)
        return result
    return ()


@web.middleware
async def rate_limit_middleware(
    request: web.Request, handler: Callable[[web.Request], Awaitable[web.StreamResponse]]
) -> web.StreamResponse:
    limits = request.config_dict.get(WEBAPP_LIMITS) or get_limits()
    route_name = request.match_info.route.name
    budgets = budgets_for(request.method, route_name, limits)
    if not budgets:
        return await handler(request)
    limiter = request.config_dict.get(WEBAPP_RATE_LIMITER)
    try:
        if limiter is None:
            raise RuntimeError("missing limiter")
        async with asyncio.timeout(limits.webapp_rate_timeout_seconds):
            admission = await limiter.admit(request[WEBAPP_USER].id, budgets)
        retry = admission.retry_after
        if not isinstance(retry, int) or isinstance(retry, bool) or retry < 0:
            raise ValueError("invalid admission")
    except Exception:
        # Includes ambiguous network outcomes: fail closed, no refund or replay.
        return web.json_response(
            {"error": "rate_limit_unavailable"},
            status=503,
            headers={
                "Retry-After": str(limits.webapp_rate_unavailable_retry_seconds),
                "Cache-Control": "no-store",
            },
        )
    if retry:
        return web.json_response(
            {"error": "rate_limited"},
            status=429,
            headers={"Retry-After": str(retry), "Cache-Control": "no-store"},
        )
    return await handler(request)
