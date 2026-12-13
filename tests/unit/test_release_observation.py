"""Observations never turn an unacknowledged child or negative probe into success."""

import json
import sys
from unittest.mock import create_autospec

import pytest

from scripts.release_lib import probe_observation as release_probe_observation
from scripts.release_lib.chart_observation import chart_observation
from scripts.release_lib.contracts import ChartProof, canonical
from src import release_probe
from tests.unit.test_release_probe_entry import marker, probe_env


def chart_record():
    return ChartProof(
        1,
        "ww-chart-" + "a" * 32,
        "arq:queue",
        True,
        60000,
        30000,
        1,
        0,
        1,
        "PNG",
        "sha256:" + "b" * 64,
        50000,
        1400,
        900,
        -100123,
        "📈 Daily graphs (last 14 days, 21:00 MSK)",
    )


def timing(stage, ns, cpu):
    return b"OWNED_CHART_TIMING:" + canonical(
        {"version": 1, "stage": stage, "monotonic_ns": ns, "cpu_ns": cpu}
    )


@pytest.mark.parametrize("acknowledged", [False, True])
def test_valid_chart_result_is_separate_from_exit_and_stage_durations(acknowledged):
    proof = chart_record()
    raw = b"\n".join(
        [
            timing("driver_enter", 2_000_000_000, 10_000_000),
            timing("job_start", 4_000_000_000, 15_000_000),
            timing("worker_return", 34_000_000_000, 90_000_000),
            b"OWNED_CHART_FIRST_USE:" + canonical(proof.data()),
            timing("proof_written", 35_000_000_000, 100_000_000),
        ]
    )
    value = chart_observation(
        raw, proof.job, proof.queue, 1_000_000_000, 36_000_000_000, acknowledged
    )
    assert value["runner_acknowledged"] is acknowledged
    assert value["final_record"] == "valid_bound"
    assert value["controller_elapsed_ms"] == 35000
    assert [v["from_controller_ms"] for v in value["timings"]] == [1000, 3000, 33000, 34000]
    assert [v["stage"] for v in value["timings"]][-1] == "proof_written"
    assert [v["from_first_helper_ms"] for v in value["timings"]] == [0, 2000, 32000, 33000]
    # No success flag: final bytes cannot certify child exit or helper removal.
    assert "success" not in value


@pytest.mark.parametrize("kind", ["missing", "invalid", "foreign", "multiple", "oversize"])
def test_unknown_or_foreign_chart_output_is_bounded_and_never_echoed(kind):
    proof = chart_record()
    line = b"OWNED_CHART_FIRST_USE:" + canonical(proof.data())
    raw = {
        "missing": b"private-sentinel\nOWNED_CHART_STAGE:worker_return\n",
        "invalid": b'OWNED_CHART_FIRST_USE:{"private-sentinel":true}',
        "foreign": line,
        "multiple": line + b"\n" + line,
        "oversize": b"x" * (16 * 1024**2 + 1),
    }[kind]
    value = chart_observation(raw, "ww-chart-" + "c" * 32, proof.queue, 1, 2, False)
    assert value["final_record"] != "valid_bound"
    assert not value["runner_acknowledged"]
    assert "private-sentinel" not in json.dumps(value)
    assert len(json.dumps(value)) < 8192


def test_timing_uses_closed_records_and_marks_clock_domain_uncertainty():
    raw = b"\n".join(
        [
            timing("job_start", 1, 0),  # Outside controller clock window.
            timing("private-sentinel", 12, 0),
            b'OWNED_CHART_TIMING:{"version":1,"version":1}',
        ]
    )
    value = chart_observation(raw, "ww-chart-" + "a" * 32, "arq:queue", 10, 20, False)
    assert len(value["timings"]) == 1
    assert value["timings"][0]["from_controller_ms"] is None
    assert "private-sentinel" not in json.dumps(value)


@pytest.mark.parametrize("remote", [False, True])
def test_actual_cli_negative_retains_stdout_and_exit_but_distinguishes_origin(
    tmp_path, monkeypatch, capsys, remote
):
    for key, value in probe_env(tmp_path).items():
        monkeypatch.setenv(key, value)
    marker(tmp_path)
    monkeypatch.setattr("sys.argv", ["release_probe"])
    negative = {"ready": False, "stage": "managed_probe"}
    operation = create_autospec(
        release_probe.inspect_result,
        return_value=(2, negative),
        side_effect=None if remote else ValueError("private-sentinel"),
    )
    monkeypatch.setattr(release_probe, "inspect_result", operation)
    assert release_probe.main() == 2
    captured = capsys.readouterr()
    assert json.loads(captured.out) == negative
    notes = release_probe_observation.read(captured.err.encode())
    assert len(notes) == 1 and notes[0]["origin"] == "cli"
    assert notes[0]["boundary"] == ("resident_reply" if remote else "ipc")
    assert "private-sentinel" not in captured.err
    operation.assert_called_once()


def test_probe_diagnostic_is_best_effort_and_uses_closed_values(monkeypatch, capsys):
    release_probe_observation.emit("resident", "work", 2, ValueError("schema"))
    captured = capsys.readouterr()
    notes = release_probe_observation.read(captured.err.encode())
    assert notes[0]["reason"] == "schema"
    assert not release_probe_observation.read(b"arbitrary private-sentinel")
    assert not release_probe_observation.read(captured.err.encode() * 100)
    writer = create_autospec(sys.stderr.write, side_effect=OSError("private-sentinel"))
    monkeypatch.setattr("sys.stderr.write", writer)
    release_probe_observation.emit("resident", "work", 2, RuntimeError("private-sentinel"))


def test_actual_chart_stage_contains_its_own_time_before_delayed_capture(monkeypatch, capsys):
    from tests.release import chart_first_use as driver

    monkeypatch.setattr(driver.time, "monotonic_ns", lambda: 5_000_000_000)
    monkeypatch.setattr(driver.time, "process_time_ns", lambda: 20_000_000)
    driver.stage("job_start")
    raw = capsys.readouterr().out.encode()
    value = chart_observation(
        raw, "ww-chart-" + "a" * 32, "arq:queue", 1_000_000_000, 120_000_000_000, False
    )
    assert value["timings"] == [
        {
            "stage": "job_start",
            "from_controller_ms": 4000,
            "from_first_helper_ms": 0,
            "process_cpu_ms": 20,
        }
    ]
    assert value["final_record"] == "missing" and not value["runner_acknowledged"]


def test_cli_source_cancellation_has_no_negative_or_success_output(tmp_path, monkeypatch, capsys):
    import asyncio

    for key, value in probe_env(tmp_path).items():
        monkeypatch.setenv(key, value)
    marker(tmp_path)
    monkeypatch.setattr("sys.argv", ["release_probe"])
    operation = create_autospec(release_probe.inspect_result, side_effect=asyncio.CancelledError)
    monkeypatch.setattr(release_probe, "inspect_result", operation)
    with pytest.raises(asyncio.CancelledError):
        release_probe.main()
    captured = capsys.readouterr()
    assert not captured.out and not captured.err


@pytest.mark.parametrize("condition", ["valid", "foreign", "ambiguous", "log_error"])
def test_owned_readiness_logs_only_exact_observed_ids_without_masking_original(
    tmp_path, monkeypatch, capsys, condition
):
    from scripts.release_lib.contracts import ReleaseError
    from scripts.release_lib.native import Native
    from scripts.release_lib.owned import OwnedSandbox, _OwnedNative
    from scripts.release_lib.state import Store
    from tests.release_helpers import bundle
    from tests.unit.test_release_portable import target

    artifact = bundle(tmp_path)
    sandbox = object.__new__(OwnedSandbox)
    sandbox.owner, sandbox.project = "a" * 32, "owned-project"
    sandbox.profile = create_autospec(sandbox.profile, return_value=target(tmp_path))
    sandbox.store = create_autospec(sandbox.store, return_value=Store(tmp_path / "private"))
    adapter = _OwnedNative(sandbox)
    item = {
        "Id": "c" * 64,
        "Config": {
            "Labels": {
                "ww.release.sandbox": sandbox.owner if condition != "foreign" else "b" * 32,
                "com.docker.compose.project": sandbox.project,
                "com.docker.compose.service": "worker",
                "com.docker.compose.oneoff": "False",
            }
        },
        "HostConfig": {"NanoCpus": 400000000, "Memory": 402653184, "PidsLimit": 128},
        "State": {"Running": True},
    }
    monkeypatch.setattr(
        Native,
        "containers",
        create_autospec(
            Native.containers, return_value=[item, item] if condition == "ambiguous" else [item]
        ),
    )
    failure = ReleaseError("readiness_fatal")

    def fail(actual, roles, bundle, timeout, renew=True):
        assert roles == ("worker",) and timeout == 120 and renew
        actual.containers("worker")
        raise failure

    operation = create_autospec(Native._readiness, side_effect=fail)
    monkeypatch.setattr(Native, "_readiness", operation)
    release_probe_observation.emit("resident", "work", 2, ValueError("schema"))
    record = capsys.readouterr().err.encode()
    process = create_autospec(
        release_probe_observation.role_log_observation,
        return_value={"capture_state": "read", "records": release_probe_observation.read(record)},
        side_effect=OSError("private-sentinel") if condition == "log_error" else None,
    )
    monkeypatch.setattr(release_probe_observation, "role_log_observation", process)
    with pytest.raises(ReleaseError) as caught:
        adapter._readiness(("worker",), artifact, 120)
    if condition == "foreign":
        assert str(caught.value) == "sandbox_resource_identity"
        process.assert_not_called()
    elif condition == "ambiguous":
        assert caught.value is failure
        process.assert_not_called()
    else:
        assert caught.value is failure
        process.assert_called_once_with("c" * 64)
        notes = "\n".join(caught.value.__notes__)
        assert "private-sentinel" not in notes
        assert ("schema" in notes) == (condition == "valid")
    assert adapter._readiness_seen is None
    operation.assert_called_once()
