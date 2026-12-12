"""Real RU/EN templates, configured timezone and private-data-free status."""

from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest

from src.config.settings import Settings
from src.services.restore_control import AgentAttempt, AgentSuccess
from src.services.restore_dispatch import RestoreTelemetry
from src.services.restore_reporting import format_restore_ops, report_state
from tests.unit.test_backup_store import HASH, NOW


@pytest.mark.parametrize("language", ["ru", "en"])
@pytest.mark.parametrize(
    "case",
    [
        "disabled",
        "unavailable",
        "never",
        "running",
        "verified",
        "failed",
        "unknown",
        "stale",
        "future",
    ],
)
def test_actual_locales_and_no_false_success_for_other_states(language, case):
    settings = Settings(
        _env_file=None,
        bot_token="synthetic",
        webhook_base_url="https://own.invalid",
        webhook_secret="synthetic",
        restore_drill_enabled=True,
        restore_drill_control_profile=Path("/operator/private/profile.json"),
        default_language=language,
        default_timezone="Europe/Moscow",
    )
    date = NOW.isoformat()
    run = "1" * 32
    attempt = AgentAttempt(run, 10, "VERIFIED", None, date, date, HASH, date)
    success = AgentSuccess(run, "own", HASH, HASH, date)
    value = RestoreTelemetry(1, True, date, HASH, None, date, attempt, success, None)
    expected = case
    if case == "disabled":
        settings.restore_drill_enabled = False
    elif case == "unavailable":
        value = replace(value, error="control_unavailable")
    elif case == "never":
        value = replace(value, agent_last_attempt=None, last_verified=None)
    elif case in ("running", "failed", "unknown"):
        state = {"running": "RESTORING", "failed": "FAILED", "unknown": "UNKNOWN"}[case]
        error = None if case == "running" else "restore_failed"
        attempt = replace(
            attempt, run="2" * 32, state=state, error=error, receipt=None, verified_at=None
        )
        value = replace(value, agent_last_attempt=attempt)
    elif case == "stale":
        old = (NOW - timedelta(days=2)).isoformat()
        value = replace(
            value,
            agent_last_attempt=replace(attempt, started_at=old, finished_at=old, verified_at=old),
            last_verified=replace(success, verified_at=old),
        )
    elif case == "future":
        expected = "unknown"
        future = (NOW + timedelta(days=1)).isoformat()
        value = replace(
            value,
            agent_last_attempt=replace(
                attempt, started_at=future, finished_at=future, verified_at=future
            ),
            last_verified=replace(success, verified_at=future),
        )
    assert report_state(value, settings, NOW) == expected
    text = format_restore_ops(value, settings, now=NOW)
    assert "Restore drill" in text if language == "en" else "Проверка восстановления" in text
    assert "{" not in text and "}" not in text
    assert HASH not in text and run not in text and "/operator" not in text
    if case in ("running", "verified", "failed", "unknown", "unavailable"):
        assert "15:00" in text  # Known12:00UTC rendered in configured Moscow.
    if case not in ("verified", "stale", "disabled"):
        assert not text.startswith("♻️ Restore drill: verified")
        assert not text.startswith("♻️ Проверка восстановления: подтверждена")


def test_missing_or_expired_telemetry_is_unavailable_not_never_or_success():
    settings = Settings(
        _env_file=None,
        bot_token="synthetic",
        webhook_base_url="https://own.invalid",
        webhook_secret="synthetic",
        restore_drill_enabled=True,
        restore_drill_control_profile=Path("/operator/profile.json"),
    )
    assert report_state(None, settings, NOW) == "unavailable"
