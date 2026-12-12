"""One default-off scheduled dispatch; host journal owns dedup and outcomes."""

from __future__ import annotations

from contextlib import suppress
from datetime import UTC, datetime

from aiogram import Bot

from src.config.settings import Settings, get_settings
from src.services.restore_alerts import report_restore
from src.services.restore_dispatch import RestoreDrillService, RestoreTelemetry


async def restore_drill(
    ctx: dict[str, object], run: str | None = None, manual: bool = False
) -> dict[str, object]:
    settings = ctx.get("settings")
    if not isinstance(settings, Settings):
        settings = get_settings()
    if not settings.restore_drill_enabled:
        return {"status": "disabled"}
    service = ctx.get("restore_drill_service")
    if not isinstance(service, RestoreDrillService):
        return {"status": "unavailable", "error": "control_unavailable"}
    previous = None
    with suppress(Exception):
        previous = await service.cached()
    try:
        value = await service.dispatch(run=run, manual=manual)
    except Exception:
        value = RestoreTelemetry(
            1,
            True,
            datetime.now(UTC).isoformat(),
            None,
            None,
            None,
            None,
            None,
            "control_unavailable",
        )
    bot = ctx.get("bot")
    with suppress(Exception):
        await report_restore(service, bot if isinstance(bot, Bot) else None, value, previous)
    # Reporting cannot relabel a durable result or cause a replay.
    # Dispatch / a missing channel / an accepted queue entry is never VERIFIED.
    if value.error is not None:
        return {"status": "unavailable", "error": value.error}
    attempt = value.agent_last_attempt
    return {"status": attempt.state if attempt is not None else "unavailable"}
