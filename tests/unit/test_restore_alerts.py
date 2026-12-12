"""Real AlertService/RUEN templates; stable existing Redis NX dedup boundary."""

from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import AsyncMock, create_autospec

import pytest
from aiogram import Bot
from redis.asyncio import Redis

from src.config.limits import Limits
from src.config.settings import Settings
from src.db.session import _get_engine
from src.services.restore_alerts import report_restore
from src.services.restore_control import AgentAttempt, AgentSuccess
from src.services.restore_dispatch import RestoreDrillService, RestoreTelemetry
from tests.unit.test_backup_store import HASH


@pytest.mark.parametrize("language", ["ru", "en"])
async def test_error_class_profile_dedup_and_one_recovery_with_actual_templates(language):
    settings = Settings(
        _env_file=None,
        bot_token="synthetic",
        webhook_base_url="https://own.invalid",
        webhook_secret="synthetic",
        admin_channel_id=-100123,
        restore_drill_enabled=True,
        restore_drill_control_profile=Path("/operator/private/profile.json"),
        default_language=language,
    )
    redis = create_autospec(Redis, instance=True, spec_set=True)
    seen = set()

    async def reserve(key, value, **kwargs):
        assert kwargs["nx"] is True and kwargs["ex"] > 0
        if key in seen:
            return None
        seen.add(key)
        return True

    redis.set = AsyncMock(spec=Redis.set, side_effect=reserve)
    bot = create_autospec(Bot, instance=True, spec_set=True)
    service = RestoreDrillService(
        settings, Limits(_env_file=None), redis, create_autospec(_get_engine)
    )
    now = datetime.now(UTC).isoformat()
    failed = RestoreTelemetry(1, True, now, HASH, None, None, None, None, "control_unavailable")
    await report_restore(service, bot, failed, None)
    await report_restore(service, bot, failed, None)
    assert bot.send_message.await_count == 1
    run = "1" * 32
    attempt = AgentAttempt(run, 10, "VERIFIED", None, now, now, HASH, now)
    success = AgentSuccess(run, "own", HASH, HASH, now)
    recovered = RestoreTelemetry(1, True, now, HASH, None, now, attempt, success, None)
    await report_restore(service, bot, recovered, failed)
    await report_restore(service, bot, recovered, failed)
    assert bot.send_message.await_count == 2
    for call in bot.send_message.await_args_list:
        text = call.kwargs["text"]
        assert "{" not in text and "/operator" not in text and run not in text
        assert "control_unavailable" in text or (
            "recovered" in text if language == "en" else "снова подтверждена" in text
        )
    settings.admin_channel_id = None
    await report_restore(service, bot, failed, recovered)
    assert bot.send_message.await_count == 2
