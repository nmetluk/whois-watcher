"""Typed application dependencies shared by main app and its WebApp subapp."""

from aiohttp import web
from arq import ArqRedis

from src.config.limits import Limits
from src.config.settings import Settings

WEBAPP_LIMITS: web.AppKey[Limits] = web.AppKey("webapp_limits", Limits)

WEBAPP_ARQ_REDIS: web.AppKey[ArqRedis] = web.AppKey("webapp_arq_redis", ArqRedis)
WEBAPP_SETTINGS: web.AppKey[Settings] = web.AppKey("webapp_settings", Settings)
