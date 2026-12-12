"""Read-only operational projection; no SQL, probes or queue acceptance success."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from scripts.release_lib.contracts import timestamp
from src.config.settings import Settings
from src.locales import t
from src.services.restore_dispatch import RestoreTelemetry
from src.utils.timezone import format_in_user_tz

ReportState = Literal[
    "disabled", "unavailable", "never", "running", "verified", "failed", "unknown", "stale"
]


def report_state(value: RestoreTelemetry | None, settings: Settings, now: datetime) -> ReportState:
    if not settings.restore_drill_enabled:
        return "disabled"
    if value is None or value.error is not None or not value.configured:
        return "unavailable"
    try:
        value.validate()
        if timestamp(value.as_of) > now or (now - timestamp(value.as_of)).total_seconds() > 129600:
            return "unavailable"
        if value.agent_as_of is None or timestamp(value.agent_as_of) > now:
            return "unknown"
        attempt = value.agent_last_attempt
        success = value.last_verified
        if success is not None and timestamp(success.verified_at) > now:
            return "unknown"
        if attempt is None:
            return "never" if success is None else "unknown"
        if timestamp(attempt.started_at) > now:
            return "unknown"
        if attempt.state == "UNKNOWN":
            return "unknown"
        if attempt.state in ("FAILED", "CANCELLED", "RETIRED"):
            return "failed"
        if attempt.state != "VERIFIED":
            return "running"
        if success is None or success.run != attempt.run or success.receipt != attempt.receipt:
            return "unknown"
        if (
            now - timestamp(success.verified_at)
        ).total_seconds() > settings.restore_drill_stale_after_seconds:
            return "stale"
        return "verified"
    except (ValueError, TypeError):
        return "unavailable"


def format_restore_ops(
    value: RestoreTelemetry | None, settings: Settings, *, now: datetime | None = None
) -> str:
    moment = now if now is not None else datetime.now(UTC)
    state = report_state(value, settings, moment)
    language = settings.default_language
    empty = t("restore.ops.none", language)
    verified = attempt = empty
    try:
        if value is not None:
            value.validate()  # Never display a contradictory receipt's date as verified.
            if value.last_verified is not None:
                verified = format_in_user_tz(
                    timestamp(value.last_verified.verified_at), settings.default_timezone
                )
            if value.agent_last_attempt is not None:
                attempt = format_in_user_tz(
                    timestamp(value.agent_last_attempt.started_at), settings.default_timezone
                )
    except (ValueError, TypeError):
        state, verified, attempt = "unavailable", empty, empty
    return t("restore.ops." + state, language, attempt=attempt, verified=verified)
