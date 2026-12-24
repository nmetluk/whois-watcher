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
    from scripts.release_lib import native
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
    inspect = create_autospec(native.readonly, return_value=canonical([item]))
    monkeypatch.setattr(native, "readonly", inspect)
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
        process.assert_called_once()
        assert process.call_args.args == ("c" * 64,)
        assert process.call_args.kwargs["since"] is None
        assert 0 < process.call_args.kwargs["timeout"] <= 10
        inspect.assert_called_once_with(["docker", "inspect", "c" * 64], timeout=10)
        assert failure.role_observations[0]["state"] == "running"
        notes = "\n".join(getattr(caught.value, "__notes__", ()))
        assert "private-sentinel" not in notes
        assert ("schema" in notes) == (condition == "valid")
    assert adapter._readiness_seen is None
    operation.assert_called_once()


@pytest.mark.parametrize(
    "status,packet,expected,code",
    [
        (2, b"x" * 4097, "oversize", "probe_protocol"),
        (2, b"unstructured-private", "invalid_json", "probe_protocol"),
        (2, b'{"ready":false,"private":true}', "invalid_shape", "record_fields"),
        (2, b'{"ready":false,"stage":"starting"}', "exit_body_mismatch", "probe_protocol"),
        (2, b'{"ready":false,"stage":"managed_probe"}', "accepted", "readiness_fatal"),
        (0, b'{"ready":false,"stage":"busy"}', "exit_body_mismatch", "record_fields"),
    ],
)
def test_native_probe_diagnostics_keep_rejected_stdout_and_closed_stderr(
    monkeypatch, capsys, status, packet, expected, code
):
    import subprocess

    from scripts.release_lib import native

    release_probe_observation.emit("cli", "ipc_connect", 2, FileNotFoundError("private path"))
    stderr = capsys.readouterr().err.encode() + b"private stderr\n"
    probe = create_autospec(native.readonly)
    if status:
        probe.side_effect = subprocess.CalledProcessError(status, [], packet, stderr)
    else:
        probe.return_value = packet
    monkeypatch.setattr(native, "readonly", probe)
    result = native._read_probe("c" * 64, 10)
    assert result.snapshot is None and result.negative is None
    assert str(result.error) == code and result.error.__cause__ is None
    record = result.error.probe_observation
    assert record["stdout"] == expected and record["exit_status"] == status
    assert [r["boundary"] for r in record["stderr"]] == (["ipc_connect"] if status else [])
    assert "private" not in str(record)
    probe.assert_called_once()


def test_actor_diagnostic_closed_values_and_missing_record(tmp_path):
    from scripts.release_lib.contracts import ReleaseError

    absent = tmp_path / "absent"
    path = tmp_path / "outcome"
    failure = ReleaseError("probe_protocol")
    failure.add_note("private-sentinel")
    failure.probe_observation = {"stdout": "private-sentinel"}
    release_probe_observation.write_actor(path, failure)
    assert release_probe_observation.read_actor(path) == {
        "version": 1,
        "code": "probe_protocol",
        "probe": None,
        "roles": [],
    }
    assert b"private-sentinel" not in path.read_bytes()
    assert release_probe_observation.read_actor(absent) is None
    absent.symlink_to(path)
    assert release_probe_observation.read_actor(absent) is None
    path.write_text('{"version":1,"code":"private-sentinel","probe":null,"roles":[]}')
    assert release_probe_observation.read_actor(path) is None


@pytest.mark.parametrize("case", ["different_code", "generic_code", "implicit", "nested", "own"])
def test_actor_ignores_unrelated_observations(tmp_path, case):
    from scripts.release_lib.contracts import ReleaseError

    code = "release_error" if case == "generic_code" else "probe_protocol"
    outer = ReleaseError(code)
    inner = ReleaseError("readiness_fatal" if case == "different_code" else code)
    release_probe_observation.probe_failure(inner, 137, b"", b"private-sentinel")
    if case == "implicit":
        outer.__context__ = inner
    elif case == "nested":
        wrapper = ReleaseError(code)
        wrapper.__cause__ = inner
        outer.__cause__ = wrapper
    else:
        outer.__cause__ = inner
    if case == "own":
        outer.role_observations = []
    path = tmp_path / "outcome"
    release_probe_observation.write_actor(path, outer)
    assert release_probe_observation.read_actor(path) == {
        "version": 1,
        "code": code,
        "probe": None,
        "roles": [],
    }


@pytest.mark.skipif(sys.platform != "linux", reason="actual Linux fork+pidfd ownership")
def test_real_actor_transfers_cause_and_never_uses_stale_record(tmp_path, monkeypatch):
    from scripts.release_lib.contracts import ReleaseError
    from scripts.release_lib.owned import OwnedSandbox

    owner = object.__new__(OwnedSandbox)
    owner.root = tmp_path
    previous = tmp_path / "actor-outcome.json"
    release_probe_observation.write_actor(previous, ReleaseError("readiness_fatal"))

    def fail():
        error = ReleaseError("probe_protocol")
        error.probe_observation = {
            "exit_status": "other",
            "stdout": "exit_body_mismatch",
            "stderr": [],
        }
        error.add_note("private-sentinel")
        raise error

    with pytest.raises(ReleaseError, match="synthetic_actor_failed:probe_protocol") as first:
        owner._actor(fail)
    assert "exit_body_mismatch" in first.value.__notes__[0]
    assert "private-sentinel" not in first.value.__notes__[0]
    assert list(tmp_path.iterdir()) == [previous]
    monkeypatch.setattr(
        release_probe_observation,
        "write_actor",
        create_autospec(
            release_probe_observation.write_actor,
            side_effect=OSError("private-sentinel"),
        ),
    )
    with pytest.raises(ReleaseError, match="synthetic_actor_failed:probe_protocol") as missing:
        owner._actor(fail)
    assert missing.value.__notes__ == ["Synthetic actor observation unavailable"]
    assert list(tmp_path.iterdir()) == [previous]
    assert owner._actor(lambda: None) == 0


@pytest.mark.parametrize(
    "mode", ["running", "exited", "oom", "missing_start", "different_id", "wrong_owner", "missing"]
)
def test_role_observation_uses_exact_owned_container_and_confirmed_exit(monkeypatch, mode):
    from scripts.release_lib import native

    target = "a" * 64
    item = {
        "Id": "b" * 64 if mode == "different_id" else target,
        "Config": {
            "Labels": {
                "ww.release.sandbox": "foreign" if mode == "wrong_owner" else "owner",
                "com.docker.compose.project": "own-project",
                "com.docker.compose.service": "worker",
                "com.docker.compose.oneoff": "False",
            }
        },
        "State": {
            "Running": mode == "running",
            "ExitCode": 1,
            "OOMKilled": mode == "oom",
            "StartedAt": None if mode == "missing_start" else "2026-12-24T05:30:55.005231731Z",
        },
    }
    inspect = create_autospec(
        native.readonly,
        return_value=canonical([item]),
        side_effect=OSError("private-sentinel") if mode == "missing" else None,
    )
    capture = create_autospec(
        release_probe_observation.role_log_observation,
        return_value={
            "capture_state": "read",
            "records": [],
            "watch_timeout_role": "worker",
        },
    )
    monkeypatch.setattr(native, "readonly", inspect)
    monkeypatch.setattr(release_probe_observation, "role_log_observation", capture)
    result = release_probe_observation.role_observation(target, "owner", "own-project", "worker")
    inspect.assert_called_once_with(["docker", "inspect", target], timeout=10)
    if mode in ("running", "exited", "oom", "missing_start"):
        assert result["state"] == ("running" if mode == "running" else "exited")
        capture.assert_called_once()
        assert capture.call_args.args == (target,)
        assert capture.call_args.kwargs["since"] == item["State"]["StartedAt"]
        assert 0 < capture.call_args.kwargs["timeout"] <= 10
    else:
        assert result["state"] == "unavailable"
        capture.assert_not_called()
    assert result["cause"] == (
        release_probe_observation.REDIS_WATCH_TIMEOUT if mode == "exited" else "unknown"
    )
    assert "private-sentinel" not in str(result)


@pytest.mark.parametrize("cron_path", [True, False])
async def test_role_failure_classifies_actual_arq_watch_connect_stack(
    monkeypatch, capsys, cron_path
):
    from datetime import UTC, datetime

    from arq import cron
    from arq.connections import ArqRedis
    from arq.worker import Worker
    from redis.asyncio.connection import Connection
    from redis.exceptions import TimeoutError as RedisTimeout

    async def cron_task(ctx):
        raise AssertionError("only cron admission is under test")

    connect = create_autospec(Connection._connect, side_effect=TimeoutError("private-endpoint"))
    monkeypatch.setattr(Connection, "_connect", connect)
    with pytest.raises(RedisTimeout) as caught:
        async with ArqRedis() as pool:
            if cron_path:
                worker = Worker(
                    [],
                    cron_jobs=[cron(cron_task, run_at_startup=True)],
                    redis_pool=pool,
                    handle_signals=False,
                )
                await worker.run_cron(datetime.now(UTC), 1)
            else:
                await pool.enqueue_job("ordinary", _job_id="single")
    release_probe_observation.role_failure("scheduler", caught.value)
    raw = ("\n".join(getattr(caught.value, "__notes__", ())) + "\n").encode()
    assert b"private-endpoint" not in raw
    cause = release_probe_observation.role_cause(raw, "scheduler")
    assert cause == (release_probe_observation.REDIS_WATCH_TIMEOUT if cron_path else "unknown")
    assert release_probe_observation.role_cause(raw + raw, "scheduler") == "unknown"
    assert release_probe_observation.role_cause(raw, "worker") == "unknown"
    assert connect.await_count == 1
