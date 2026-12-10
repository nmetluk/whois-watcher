"""Synthetic signed public factories; no limiter substitution unless explicitly requested."""

import json
import time
from contextlib import asynccontextmanager
from unittest.mock import create_autospec

from aiogram import Bot, Dispatcher
from aiohttp.test_utils import TestClient, TestServer
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot import webhook
from src.bot.webapp import api, auth
from src.bot.webapp.dependencies import WEBAPP_ARQ_REDIS
from src.config.settings import Settings
from src.db.models import User
from src.db.repositories.users import UserRepository
from tests.unit.test_webapp_auth import BOT_TOKEN, _build_init_data

BUSINESS_SESSION = api.get_session
AUDIT = api.audit


@asynccontextmanager
async def signed_client(
    monkeypatch, mounted, *, redis=None, limiter=None, limits=None, user_id=142
):
    user = User(id=user_id, telegram_id=user_id + 1000, language="ru")
    users = create_autospec(UserRepository, instance=True)
    users.get_by_telegram_id.return_value = user
    business = create_autospec(BUSINESS_SESSION)
    business.side_effect = AssertionError("business session must not run")
    audit = create_autospec(AUDIT)

    @asynccontextmanager
    async def session():
        yield create_autospec(AsyncSession, instance=True)

    monkeypatch.setattr(auth, "get_session", session)
    monkeypatch.setattr(auth, "UserRepository", create_autospec(UserRepository, return_value=users))
    monkeypatch.setattr(api, "get_session", business)
    monkeypatch.setattr(api, "get_whois_mutation_session", business)
    monkeypatch.setattr(api, "audit", audit)
    settings = Settings(bot_token=BOT_TOKEN, webapp_origin="https://app.example")
    bot = Bot(BOT_TOKEN)
    if mounted:
        app = webhook.create_app(
            bot=bot,
            dp=Dispatcher(),
            settings=settings,
            redis=redis if redis is not None else create_autospec(Redis, instance=True),
            rate_limiter=limiter,
            limits=limits,
        )
        app.on_startup.clear()
        app.on_shutdown.clear()
        app.on_cleanup.clear()
        prefix = "/api/webapp"
    else:
        app = api.create_webapp_app(
            settings=settings, redis=redis, rate_limiter=limiter, limits=limits
        )
        prefix = ""
    from arq import ArqRedis

    queue = create_autospec(ArqRedis, instance=True)
    app[WEBAPP_ARQ_REDIS] = queue
    data = _build_init_data(
        {"auth_date": str(int(time.time())), "user": json.dumps({"id": user.telegram_id})},
        BOT_TOKEN,
    )
    try:
        async with TestClient(TestServer(app)) as client:
            yield (
                client,
                prefix,
                {
                    "X-Telegram-Init-Data": data,
                    "Origin": settings.webapp_origin,
                },
                users,
                business,
                queue,
                audit,
            )
    finally:
        await bot.session.close()
