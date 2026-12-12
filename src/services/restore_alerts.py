"""One stable error-class/profile alert, plus a known recovery transition."""

from __future__ import annotations

from datetime import UTC, datetime

from aiogram import Bot

from src.locales import t
from src.services.alerts import AlertService
from src.services.restore_dispatch import RestoreDrillService, RestoreTelemetry
from src.services.restore_reporting import report_state


def event(value: RestoreTelemetry, service: RestoreDrillService) -> str | None:
    if value.error is not None:
        return value.error
    state = report_state(value, service.settings, datetime.now(UTC))
    if state in ("unknown", "failed", "stale", "unavailable"):
        attempt = value.agent_last_attempt
        detail = attempt.error if attempt is not None and attempt.error is not None else state
        return state + ":" + detail
    return None


async def report_restore(
    service: RestoreDrillService,
    bot: Bot | None,
    value: RestoreTelemetry,
    previous: RestoreTelemetry | None,
) -> None:
    if bot is None or service.settings.admin_channel_id is None:
        return
    kind = event(value, service)
    recovered = (
        previous is not None
        and previous.profile == value.profile
        and event(previous, service) is not None
        and kind is None
        and report_state(value, service.settings, datetime.now(UTC)) == "verified"
    )
    if kind is None and not recovered:
        return
    language = service.settings.default_language
    alerts = AlertService(
        bot=bot, redis=service.redis, settings=service.settings, limits=service.limits
    )
    title = t("restore.alert.title", language)
    profile = value.profile or "unavailable"
    # No dates/run IDs in dedup details: repeats are stable within the existing
    # AlertService TTL. No raw provider exception, SQL, keys, row data or path.
    if kind is not None:
        await alerts.send_anomaly(
            title, t("restore.alert.failure", language, kind=kind, profile=profile)
        )
    elif recovered:
        await alerts.send_info(title, t("restore.alert.recovery", language, profile=profile))
