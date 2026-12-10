"""Typed application dependencies shared by main app and its WebApp subapp."""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiohttp import web
from arq import ArqRedis
from redis.asyncio import Redis

from src.config.limits import Limits
from src.config.settings import Settings
from src.db.models import User
from src.services.webapp_rate_limits import ApiRateLimiter

if TYPE_CHECKING:
    from src.bot.webapp.auth import WebAppAuthResult

WEBAPP_LIMITS: web.AppKey[Limits] = web.AppKey("webapp_limits", Limits)

WEBAPP_ARQ_REDIS: web.AppKey[ArqRedis] = web.AppKey("webapp_arq_redis", ArqRedis)
WEBAPP_SETTINGS: web.AppKey[Settings] = web.AppKey("webapp_settings", Settings)

# Request-scoped context only; signed initData JSON still uses the string "user".
WEBAPP_USER: web.RequestKey[User] = web.RequestKey("user", User)
WEBAPP_AUTH: web.RequestKey[WebAppAuthResult] = web.RequestKey("webapp_auth")

# Borrowed from root; only the root lifecycle closes this Redis client.
WEBAPP_REDIS: web.AppKey[Redis[str]] = web.AppKey("webapp_redis", Redis)
WEBAPP_RATE_LIMITER: web.AppKey[ApiRateLimiter] = web.AppKey("webapp_rate_limiter")
