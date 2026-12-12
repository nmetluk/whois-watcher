"""Busy private observations retry inside the same absolute renewal deadline."""

import json
import subprocess
from unittest.mock import create_autospec

import pytest

from scripts.release_lib import native
from scripts.release_lib.contracts import ReleaseError
from scripts.release_lib.state import Store
from tests.release_helpers import bundle
from tests.unit.test_release_portable import target

READONLY = native.readonly


@pytest.mark.parametrize("renewal", ["busy_then_valid", "changed_process", "always_busy"])
def test_renewal_busy_observation_never_relaxes_identity_or_absolute_deadline(
    tmp_path, monkeypatch, renewal
):
    artifact = bundle(tmp_path)
    adapter = native.Native(target(tmp_path), Store(tmp_path / "private"))
    item = {
        "Id": "a" * 64,
        "Image": artifact.manifest.runtime_identity.id,
        "State": {"Running": True},
        "Config": {"Labels": {"ww.release.id": artifact.manifest.release}},
    }
    monkeypatch.setattr(adapter, "one", create_autospec(adapter.one, return_value=item))
    clock = [0.0]
    monkeypatch.setattr(
        native.time,
        "monotonic",
        create_autospec(native.time.monotonic, side_effect=lambda: clock[0]),
    )
    monkeypatch.setattr(
        native.time,
        "sleep",
        create_autospec(
            native.time.sleep, side_effect=lambda seconds: clock.__setitem__(0, clock[0] + seconds)
        ),
    )
    calls = []

    def observe(args, timeout=30):
        calls.append(args)
        if len(calls) == 2 or (renewal == "always_busy" and len(calls) > 1):
            raise subprocess.CalledProcessError(1, args, b'{"ready":false,"stage":"busy"}')
        nonce = "c" * 32 if renewal == "changed_process" and len(calls) > 2 else "b" * 32
        return json.dumps(
            {
                "ready": True,
                "role": "worker",
                "pid": 7,
                "start": "boot:7",
                "nonce": nonce,
                "release": artifact.manifest.release,
                "source": artifact.manifest.payload.source,
                "payload": artifact.manifest.payload.identity,
                "schema": artifact.manifest.payload.schema_head,
                "profile": artifact.manifest.payload.profile,
                "health_key": f"ww:release:{artifact.manifest.release}:worker:{nonce}",
                "ttl": 5000,
            }
        ).encode()

    monkeypatch.setattr(native, "readonly", create_autospec(native.readonly, side_effect=observe))
    if renewal == "busy_then_valid":
        result = adapter._readiness(("worker",), artifact, 12)
        assert len(calls) == 3 and result[0]["heartbeat_renewed"] is True
        assert clock[0] >= 6.1
    else:
        code = "readiness_process_changed" if renewal == "changed_process" else "readiness_timeout"
        with pytest.raises(ReleaseError, match=code):
            adapter._readiness(("worker",), artifact, 12)
    assert clock[0] <= 12


@pytest.fixture
def observations(tmp_path, monkeypatch):
    artifact = bundle(tmp_path)
    adapter = native.Native(target(tmp_path), Store(tmp_path / "private"))
    clock = [0.0]
    calls = []
    plan = {"worker": [], "scheduler": []}

    def one(role, *, deadline=None):
        assert deadline is not None
        return {
            "Id": role * 8,
            "Image": artifact.manifest.runtime_identity.id,
            "State": {"Running": True},
            "Config": {"Labels": {"ww.release.id": artifact.manifest.release}},
        }

    def observe(args, timeout=30):
        role = "worker" if args[2].startswith("worker") else "scheduler"
        calls.append((role, timeout))
        event = plan[role].pop(0) if plan[role] else "valid"
        if isinstance(event, float):
            clock[0] += event
        if event == "timeout":
            raise subprocess.TimeoutExpired(args, timeout)
        if event in ("busy", "starting", "managed_probe", "fatal", "malformed"):
            body = {"ready": False, "stage": event}
            status = 1
            if event == "fatal":
                body["stage"] = "managed_probe"
                status = 2
            if event == "malformed":
                body.pop("stage")
            raise subprocess.CalledProcessError(status, args, json.dumps(body).encode())
        nonce = ("a" if role == "worker" else "b") * 32
        return json.dumps(
            {
                "ready": True,
                "role": role,
                "pid": 7,
                "start": "boot:7",
                "nonce": nonce,
                "release": artifact.manifest.release,
                "source": artifact.manifest.payload.source,
                "payload": artifact.manifest.payload.identity,
                "schema": artifact.manifest.payload.schema_head,
                "profile": artifact.manifest.payload.profile,
                "health_key": f"ww:release:{artifact.manifest.release}:{role}:{nonce}",
                "ttl": 5000,
            }
        ).encode()

    monkeypatch.setattr(adapter, "one", create_autospec(adapter.one, side_effect=one))
    monkeypatch.setattr(native, "readonly", create_autospec(native.readonly, side_effect=observe))
    monkeypatch.setattr(
        native.time,
        "monotonic",
        create_autospec(native.time.monotonic, side_effect=lambda: clock[0]),
    )
    monkeypatch.setattr(
        native.time,
        "sleep",
        create_autospec(
            native.time.sleep, side_effect=lambda n: clock.__setitem__(0, clock[0] + n)
        ),
    )
    return adapter, artifact, clock, calls, plan


@pytest.mark.parametrize("event", ["managed_probe", "timeout"])
def test_three_full_attempts_total_across_startup_and_renewal(observations, event):
    adapter, artifact, _, calls, plan = observations
    plan["worker"] = [event, "valid", event, "valid"]
    with pytest.raises(ReleaseError, match="readiness_attempts"):
        adapter._readiness(("worker",), artifact, 120)
    assert len(calls) == 3  # Includes first success, failed startup and failed renewal; no fourth.
    assert plan["worker"] == ["valid"]


def test_first_role_snapshot_is_not_resampled_while_another_starts(observations):
    adapter, artifact, _, calls, plan = observations
    plan["scheduler"] = ["starting", "busy", "valid"]
    result = adapter._readiness(("worker", "scheduler"), artifact, 120)
    assert len(result) == 2
    assert [r for r, _ in calls].count("worker") == 2
    assert [r for r, _ in calls].count("scheduler") == 4  # Two certified non-FULL exemptions.


@pytest.mark.parametrize(
    "event,code", [("fatal", "readiness_fatal"), ("malformed", "record_fields")]
)
def test_unknown_or_fatal_negative_is_not_retried(observations, event, code):
    adapter, artifact, _, calls, plan = observations
    plan["worker"] = [event]
    with pytest.raises(ReleaseError):
        adapter._readiness(("worker",), artifact, 120)
    assert len(calls) == 1


@pytest.mark.parametrize("timeout", [10, 30, 120, 200])
def test_global_renewal_window_includes_ttl_wait_and_busy_poll(observations, timeout):
    adapter, artifact, clock, calls, plan = observations
    plan["worker"] = ["valid"] + ["busy"] * 200
    with pytest.raises(ReleaseError, match="readiness_timeout"):
        adapter._readiness(("worker",), artifact, timeout)
    assert clock[0] == min(timeout, 20)
    assert all(0 < cap <= 10 for _, cap in calls)


def test_late_positive_output_is_rejected_without_retry(observations):
    adapter, artifact, clock, calls, plan = observations
    plan["worker"] = [11.0]
    with pytest.raises(ReleaseError, match="readiness_timeout"):
        adapter._readiness(("worker",), artifact, 10)
    assert clock[0] == 11 and len(calls) == 1


@pytest.mark.parametrize(
    "body,status",
    [
        (b'{"ready":false,"stage":"busy","extra":1}', 1),
        (b'{"ready":false,"stage":"busy","ready":false}', 1),
        (b'{"ready":false,"stage":"starting"}', 2),
        (b'{"ready":true,"stage":"busy"}', 1),
        (b'{"ready":false,"stage":"unknown"}', 1),
        (b'{"ready":NaN,"stage":"busy"}', 1),
        (b'{"ready":false,"stage":"busy"}', 0),
        (b'{"ready":false,"stage":"busy"}', 3),
    ],
)
def test_exit_body_mismatch_duplicate_extra_or_unknown_packet_is_fatal(
    observations, monkeypatch, body, status
):
    adapter, artifact, _, _, _ = observations

    def malformed(args, timeout=30):
        if status:
            raise subprocess.CalledProcessError(status, args, body)
        return body

    command = create_autospec(READONLY, side_effect=malformed)
    monkeypatch.setattr(native, "readonly", command)
    with pytest.raises(ReleaseError):
        adapter._readiness(("worker",), artifact, 120)
    assert command.call_count == 1


def test_exhausted_budget_reports_only_bounded_actual_outcome_counts(observations):
    adapter, artifact, _, calls, plan = observations
    plan["worker"] = ["timeout", "managed_probe", "timeout"]
    with pytest.raises(ReleaseError, match="readiness_attempts") as caught:
        adapter._readiness(("worker",), artifact, 120)
    assert len(calls) == 3
    assert caught.value.__notes__ == [
        'Managed observation counts: {"worker": {"busy": 0, "managed_probe": 1, "starting": 0, "success": 0, "timeout": 2}}'
    ]
