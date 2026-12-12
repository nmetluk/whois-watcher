"""One receipt has one verification time across wire, Redis and report."""

import json
import struct
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest

from scripts.release_lib.contracts import canonical
from src.config.settings import Settings
from src.locales import t
from src.services.restore_control import (
    AgentAttempt,
    AgentResponse,
    AgentSuccess,
    DrillRequest,
    decode_response,
    frame,
)
from src.services.restore_dispatch import RestoreTelemetry
from src.services.restore_reporting import format_restore_ops, report_state
from tests.unit.test_backup_store import HASH, NOW
from tests.unit.test_restore_control import profile


@pytest.mark.parametrize("language", ["ru", "en"])
@pytest.mark.parametrize("case", ["fresh", "stale", "contradiction", "failed_after_success"])
def test_wire_decode_redis_read_and_report_agree_on_receipt_time(tmp_path, language, case):
    client = profile(tmp_path)
    settings = Settings(
        _env_file=None,
        bot_token="synthetic",
        webhook_base_url="https://own.invalid",
        webhook_secret="synthetic",
        restore_drill_enabled=True,
        restore_drill_control_profile=Path("/operator/profile.json"),
        default_language=language,
    )
    now = NOW.isoformat()
    date = now if case == "fresh" else (NOW - timedelta(days=2)).isoformat()
    attempt = AgentAttempt("1" * 32, 10, "VERIFIED", None, date, date, HASH, date)
    success = AgentSuccess(attempt.run, client.target, client.remote_profile, HASH, date)
    if case == "failed_after_success":
        attempt = AgentAttempt(
            "2" * 32, 20, "FAILED", "source_invalid", now, now, "sha256:" + "c" * 64, None
        )
    request = DrillRequest(
        1,
        "restore_request_v1",
        "drill-status",
        client.target,
        client.remote_profile,
        "latest",
        "readonly",
        None,
        None,
    )
    response = AgentResponse(
        1,
        "restore_response_v1",
        request.operation,
        client.target,
        client.remote_profile,
        request.run,
        client.agent_source,
        client.agent_hash,
        now,
        attempt,
        success,
    )
    raw = frame(response)
    # Positive envelope first: no unrelated request/profile/time mismatch.
    decoded = decode_response(raw, request, client)
    value = RestoreTelemetry(
        1, True, now, client.remote_profile, None, now, decoded.attempt, decoded.last_verified, None
    )
    if case == "contradiction":
        wire = json.loads(raw[4:])
        wire["last_verified"]["verified_at"] = now
        data = canonical(wire)
        with pytest.raises(ValueError, match="success_receipt_binding"):
            decode_response(struct.pack("!I", len(data)) + data, request, client)
        contradictory = replace(value, last_verified=replace(success, verified_at=now))
        with pytest.raises(ValueError, match="success_receipt_binding"):
            RestoreTelemetry.read(contradictory.data())
        assert report_state(contradictory, settings, NOW) not in ("verified", "stale")
        text = format_restore_ops(contradictory, settings, now=NOW)
        assert not text.startswith("♻️ Restore drill: verified")
        assert not text.startswith("♻️ Проверка восстановления: подтверждена")
        assert t("restore.ops.none", language) in text
    else:
        saved = RestoreTelemetry.read(json.loads(canonical(value.data())))
        assert (
            report_state(saved, settings, NOW)
            == {
                "fresh": "verified",
                "stale": "stale",
                "failed_after_success": "failed",
            }[case]
        )
        assert saved.last_verified == success
