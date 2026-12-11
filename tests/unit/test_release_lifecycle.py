"""Actual bot and both ARQ role hooks retain typed ownership before awaits."""

import asyncio
from unittest.mock import AsyncMock, create_autospec

import pytest
from aiogram import Bot, Dispatcher
from aiogram.client.session.base import BaseSession
from arq.connections import ArqRedis
from redis.asyncio import Redis

from src.config.settings import Settings
from src.services import release_diagnostics as diag
from tests.release_helpers import bundle
from tests.webapp_helpers import admitted_limiter


@pytest.mark.parametrize("role", ["bot", "worker", "scheduler"])
@pytest.mark.parametrize("outcome", ["ok", "cancel_start", "unknown_stop"])
async def test_real_owner_hooks_capture_before_await_and_join_before_resources(
    tmp_path, monkeypatch, role, outcome
):
    from src.bot import webhook
    from src.db import session as database
    from src.services.alerts import AlertService
    from src.tasks import arq_config as arq

    artifact = bundle(tmp_path)
    root = tmp_path / "runtime"
    root.mkdir(mode=0o700)
    settings = Settings(
        _env_file=None,
        bot_token="123:TEST",
        webhook_base_url="https://local.example",
        webhook_secret="synthetic-secret",
        ww_release_manifest=artifact.root / "manifest.json",
        ww_release_dir=root,
        ww_release_role=role,
        ww_release_id=artifact.manifest.release,
    )
    handle = create_autospec(diag.ManagedDiagnostics, instance=True)
    factory = create_autospec(diag.create, return_value=handle)
    monkeypatch.setattr(diag, "create", factory)
    events = []
    transport = create_autospec(BaseSession, instance=True)
    bot = Bot(token="123:TEST", session=transport)
    redis = create_autospec(Redis, instance=True)
    redis.close = AsyncMock(spec=Redis.close, side_effect=lambda: events.append("redis"))
    pool = create_autospec(ArqRedis, instance=True)
    pool.close = AsyncMock(spec=ArqRedis.close, side_effect=lambda: events.append("arq"))
    transport.close.side_effect = lambda: events.append("bot")
    dispose = create_autospec(database.dispose_engine, side_effect=lambda: events.append("engine"))
    monkeypatch.setattr(database, "dispose_engine", dispose)
    monkeypatch.setattr(webhook, "dispose_engine", dispose)
    alerts = create_autospec(AlertService, instance=True)
    monkeypatch.setattr(
        "src.services.alerts.AlertService", create_autospec(AlertService, return_value=alerts)
    )
    monkeypatch.setattr(webhook, "_try_send_info", create_autospec(webhook._try_send_info))
    monkeypatch.setattr(
        webhook, "create_pool", create_autospec(webhook.create_pool, return_value=pool)
    )
    monkeypatch.setattr(
        arq, "get_settings", create_autospec(arq.get_settings, return_value=settings)
    )
    monkeypatch.setattr(arq, "create_bot", create_autospec(arq.create_bot, return_value=bot))
    monkeypatch.setattr(
        arq.AsyncRedis, "from_url", create_autospec(arq.AsyncRedis.from_url, return_value=redis)
    )
    bot.set_webhook = create_autospec(bot.set_webhook)
    bot.delete_webhook = create_autospec(bot.delete_webhook)
    bot.set_my_commands = create_autospec(bot.set_my_commands)
    context = {}
    if role == "bot":
        app = webhook.create_app(
            bot=bot,
            dp=Dispatcher(),
            settings=settings,
            redis=redis,
            rate_limiter=admitted_limiter(),
        )
        assert app[webhook.RELEASE_DIAGNOSTICS] is handle
        startup = app.on_startup[-1]

        async def shutdown(owner):
            # Include SimpleRequestHandler.close and dispatcher FSM shutdown,
            # not only the last application callback.
            for callback in app.on_shutdown:
                await callback(owner)

        owner = app
    else:
        # Both actual role entrypoints use these real registered ARQ hooks.
        startup, shutdown = arq.WorkerSettings.on_startup, arq.WorkerSettings.on_shutdown
        owner = context

    def captured():
        if role == "bot":
            assert owner[webhook.RELEASE_DIAGNOSTICS] is handle
        else:
            assert owner["release_diagnostics"] is handle

    async def validate(active, expected):
        assert active is settings and expected == role
        captured()  # Typed owner is stored BEFORE even the first validation await.

    monkeypatch.setattr(diag, "validate", create_autospec(diag.validate, side_effect=validate))

    async def begin():
        captured()
        if outcome == "cancel_start":
            raise asyncio.CancelledError()

    async def end():
        captured()
        assert events == []
        events.append("joined")
        if outcome == "unknown_stop":
            raise RuntimeError("actual_join_unknown")

    handle.start.side_effect, handle.stop.side_effect = begin, end
    if outcome == "cancel_start":
        with pytest.raises(asyncio.CancelledError):
            await startup(owner)
    else:
        await startup(owner)
    factory.assert_called_once_with(settings, role)
    handle.start.assert_awaited_once()
    if outcome == "unknown_stop":
        with pytest.raises(RuntimeError, match="actual_join_unknown"):
            await shutdown(owner)
        assert events == ["joined"]
        dispose.assert_not_awaited()
        captured()  # Unknown ownership is retained, no false resource disposal.
    else:
        await shutdown(owner)
        assert events[0] == "joined" and events[-1] == "engine"
        dispose.assert_awaited_once()
        if role != "bot":
            assert "release_diagnostics" not in context
    handle.stop.assert_awaited_once()
