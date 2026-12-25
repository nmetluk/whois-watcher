"""Bounded CI transport/extraction controls, without installing or starting tools."""

import hashlib
import io
import subprocess
import tarfile
from unittest.mock import create_autospec

import pytest

from scripts import ci_release


def test_verified_download_and_checksum_rejection(tmp_path, monkeypatch):
    body = b"bounded public binary fixture"
    fetch = create_autospec(ci_release.urllib.request.urlopen)
    fetch.side_effect = lambda *a, **k: io.BytesIO(body)
    monkeypatch.setattr(ci_release.urllib.request, "urlopen", fetch)
    spec = ("https://example.invalid/tool", len(body), hashlib.sha256(body).hexdigest(), 1)
    good = tmp_path / "good"
    ci_release.download(good, spec)
    assert good.read_bytes() == body
    assert good.stat().st_mode & 0o777 == 0o700
    with pytest.raises(ValueError, match="tool_checksum"):
        ci_release.download(tmp_path / "wrong", (spec[0], spec[1], "0" * 64, 1))
    with pytest.raises(ValueError, match="tool_download_bound"):
        ci_release.download(tmp_path / "over", (*spec[:3], 0))


def archive(path, extra=None):
    with tarfile.open(path, "w:gz") as out:
        for name in ("bin/buildkitd", "bin/buildctl", "bin/buildkit-runc", "bin/not-selected"):
            member = tarfile.TarInfo(name)
            member.size = 3
            out.addfile(member, io.BytesIO(b"one"))
        if extra is not None:
            out.addfile(extra)


def test_named_extraction_positive_and_link_traversal_duplicate_controls(tmp_path):
    good = tmp_path / "good.tgz"
    archive(good)
    folder = tmp_path / "out"
    folder.mkdir()
    ci_release.extract(good, folder)
    assert {p.name for p in folder.iterdir()} == {"buildkitd", "buildctl", "buildkit-runc"}
    for i, name in enumerate(("../escape", "/absolute", "bin/buildkitd", "bin/link")):
        bad = tmp_path / f"bad{i}.tgz"
        member = tarfile.TarInfo(name)
        if name == "bin/link":
            member.type = tarfile.SYMTYPE
            member.linkname = "/etc/passwd"
        archive(bad, member)
        target = tmp_path / f"out{i}"
        target.mkdir()
        with pytest.raises(ValueError, match="tool_archive_member"):
            ci_release.extract(bad, target)
    assert not (tmp_path / "escape").exists()


def test_child_env_preserves_runner_cleanup_identity_only(tmp_path):
    original = {
        "PATH": "/usr/bin",
        "HOME": "/parent",
        "RUNNER_TRACKING_ID": "unchanged",
        "GH_TOKEN": "synthetic",
        "SSH_AUTH_SOCK": "/synthetic",
        "GITHUB_TOKEN": "synthetic",
    }
    env = ci_release.child_environment(tmp_path, original)
    assert env["RUNNER_TRACKING_ID"] == "unchanged"
    assert not {"GH_TOKEN", "SSH_AUTH_SOCK", "GITHUB_TOKEN"} & env.keys()
    assert env["HOME"] == str(tmp_path / "home")
    assert original["HOME"] == "/parent"
    assert "RUNNER_TRACKING_ID" not in ci_release.child_environment(tmp_path, {})


def test_compose_transport_permission_errors_do_not_allow_replacement():
    def failure(message, code=125):
        return subprocess.CalledProcessError(code, ["docker", "compose", "version"], stderr=message)

    assert ci_release.compose_missing(failure("unknown flag: --short"))
    for message in ("permission denied", "Cannot connect to Docker daemon", "context unavailable"):
        assert not ci_release.compose_missing(failure(message))


def test_expanded_stream_cap_applies_before_metadata_allocation():
    body = io.BytesIO(b"small normal data")
    reader = ci_release.ExpandedReader(body, limit=5)
    assert reader.read(3) == b"sma"
    with pytest.raises(ValueError, match="tool_archive_expansion"):
        reader.read(3)
    assert body.tell() == 3


def test_controlled_work_deadline_is_independent_of_download_timer():
    import signal
    import time

    previous = signal.getsignal(signal.SIGUSR1)
    with pytest.raises(TimeoutError, match="ci_work_deadline"), ci_release.work_budget(0.03):
        assert signal.getitimer(signal.ITIMER_REAL)[0] == 0
        time.sleep(2)
    assert signal.getsignal(signal.SIGUSR1) == previous
    with ci_release.work_budget(0.03) as budget:
        budget.cancel()
        time.sleep(0.05)
    assert signal.getsignal(signal.SIGUSR1) == previous


def test_historical_inventory_requires_source_and_window_and_never_mutates(tmp_path, capsys):
    import json
    import os

    from scripts import ci_release_diagnostics as audit

    root = tmp_path / "ww-release-abcdefgh"
    root.mkdir()
    metadata = root / "namespace.json"
    metadata.write_text(json.dumps({"kit_hash": audit.KIT_HASH, "nonce": "a" * 32}))
    os.utime(metadata, (audit.START + 1, audit.START + 1))
    source = root / "pytest/test_owned_real_image0/ww-build-owned/source/src/_build_info.py"
    source.parent.mkdir(parents=True)
    source.write_text("GIT_COMMIT = '" + audit.SOURCE + "'\n")
    sentinel = root / "keep-untouched"
    sentinel.write_bytes(b"owned private fixture")
    audit.inspect(tmp_path)
    assert '"deleted": false' in capsys.readouterr().out
    assert sentinel.read_bytes() == b"owned private fixture" and source.exists()
    source.write_text("GIT_COMMIT = '" + "f" * 40 + "'\n")
    audit.inspect(tmp_path)
    assert "matched roots: 0" in capsys.readouterr().out
    source.write_text("GIT_COMMIT = '" + audit.SOURCE + "'\n")
    os.utime(metadata, (audit.END + 1, audit.END + 1))
    audit.inspect(tmp_path)
    assert "matched roots: 0" in capsys.readouterr().out
    assert sentinel.exists()


@pytest.mark.parametrize("owner", ["ww-release-" + "a" * 32, "ww-release-" + "f" * 32])
def test_unknown_historical_network_matching_all_heuristics_is_not_removed(monkeypatch, owner):
    import json

    from scripts import ci_release_cleanup as cleanup

    identity = "b" * 64
    unknown = {
        "id": identity,
        "name": owner + "_default",
        "containers": 0,
        "created": "2026-12-11T05:00:21.123456789Z",
        "driver": "bridge",
        "scope": "local",
        "internal": False,
        "attachable": False,
        "labels": {
            "com.docker.compose.project": owner,
            "com.docker.compose.network": "default",
            "com.docker.compose.version": "5.8.1",
        },
    }

    def reply(args, env):
        if args[:2] == ["docker", "events"]:
            return ""
        if args[:3] == ["docker", "network", "ls"]:
            return identity + "\n"
        if args[:3] == ["docker", "network", "inspect"]:
            return json.dumps(unknown)
        raise AssertionError("Unexpected Docker mutation")

    command = create_autospec(cleanup.command, side_effect=reply)
    removal = create_autospec(cleanup.network)
    monkeypatch.setattr(cleanup, "command", command)
    monkeypatch.setattr(cleanup, "network", removal)
    cleanup.historical_956_network({})
    removal.assert_not_called()
    command.assert_not_called()  # No automatic historical discovery without an own record.


def test_exact_persisted_allocation_allows_only_its_empty_network_cleanup(tmp_path, monkeypatch):
    import json

    from scripts.release_lib import sandbox_registry as registry
    from scripts.release_lib.contracts import ReleaseError

    owner = "a" * 32
    root = tmp_path / "owned"
    root.mkdir(mode=0o700)
    from tests.unit.test_release_topology import observations, pair

    record = registry.Allocation(1, owner, str(root), (), (), (), pair(), None)
    identity = "b" * 64
    networks = observations(record.networks)
    network = networks[0]
    identity = network["Id"]

    def reply(args, **kwargs):
        if args[:3] == ["docker", "network", "ls"]:
            output = (identity + "\n").encode()
        elif args[:3] == ["docker", "network", "inspect"]:
            output = json.dumps([next(n for n in networks if n["Id"] == args[3])]).encode()
        else:
            output = b""
        return subprocess.CompletedProcess(args, 0, output, b"")

    process = create_autospec(registry.subprocess.run, side_effect=reply)
    monkeypatch.setattr(registry.subprocess, "run", process)
    with pytest.raises(ReleaseError, match="invalid_record_file"):
        registry.reconcile(root, owner)
    process.assert_not_called()  # A guessed owner/name cannot substitute the private record.
    registry.save(root, record)
    registry.reconcile(root, owner)
    mutations = [
        call.args[0]
        for call in process.call_args_list
        if call.args[0][:3] == ["docker", "network", "rm"]
    ]
    assert mutations == [["docker", "network", "rm", n.identity] for n in record.networks]
    process.reset_mock()
    network["Labels"]["com.docker.compose.project"] = "foreign"
    with pytest.raises(ReleaseError, match="sandbox_network_ownership"):
        registry.reconcile(root, owner)
    assert not any(
        call.args[0][:3] == ["docker", "network", "rm"] for call in process.call_args_list
    )


def test_q127_download_accepts_progress_between_old_and_new_deadlines(tmp_path, monkeypatch):
    import signal

    body = b"controlled-transfer"
    now = [1000.0]

    class Progress(io.BytesIO):
        def read(self, size):
            now[0] = 1130.0  # Old120s rejects; approved180s admits this returned chunk.
            return super().read(size)

    fetch = create_autospec(
        ci_release.urllib.request.urlopen, side_effect=lambda *a, **k: Progress(body)
    )
    timer = create_autospec(signal.setitimer)
    monkeypatch.setattr(ci_release.urllib.request, "urlopen", fetch)
    monkeypatch.setattr(ci_release.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(ci_release.signal, "setitimer", timer)
    spec = (ci_release.BUILDX[0], len(body), hashlib.sha256(body).hexdigest(), 1)
    target = tmp_path / "tool"
    ci_release.download(target, spec)
    assert target.read_bytes() == body and target.stat().st_mode & 0o777 == 0o700
    assert timer.call_args_list[0].args == (signal.ITIMER_REAL, 180)
    assert timer.call_args_list[-1].args == (signal.ITIMER_REAL, 0)
    fetch.assert_called_once_with(spec[0], timeout=30)


def test_q127_download_monotonic_guard_rejects_late_returned_chunk(tmp_path, monkeypatch, capsys):
    import json
    import signal

    now = [1000.0]

    class Late(io.BytesIO):
        def read(self, size):
            now[0] = 1181.0
            return super().read(size)

    fetch = create_autospec(
        ci_release.urllib.request.urlopen, side_effect=lambda *a, **k: Late(b"xx")
    )
    monkeypatch.setattr(ci_release.urllib.request, "urlopen", fetch)
    monkeypatch.setattr(ci_release.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(ci_release.signal, "setitimer", create_autospec(signal.setitimer))
    target = tmp_path / "partial"
    with pytest.raises(ValueError, match="tool_download_bound"):
        ci_release.download(
            target, (ci_release.COMPOSE[0], 2, hashlib.sha256(b"xx").hexdigest(), 1)
        )
    line = capsys.readouterr().out.splitlines()
    assert len(line) == 1
    record = json.loads(line[0].removeprefix("Tool download failure: "))
    assert record == {
        "attempt": 1,
        "total_bytes_returned": 2,
        "tool": "compose",
        "bytes_returned": 2,
        "expected_bytes": 2,
        "elapsed_seconds": 181.0,
        "stage": "bounds",
        "category": "validation",
    }
    assert target.stat().st_mode & 0o111 == 0 and target.read_bytes() == b""
    fetch.assert_called_once()


def test_q127_real_short_alarm_counts_returned_chunks_and_restores_handler(
    tmp_path, monkeypatch, capsys
):
    import json
    import signal
    import time

    calls = [0]

    class Interrupted(io.BytesIO):
        def read(self, size):
            calls[0] += 1
            if calls[0] == 1:
                return b"ok"
            if calls[0] == 2:
                time.sleep(0.5)  # Actual SIGALRM, not a fake timeout exception.
                return b"not-returned"
            return b""

    fetch = create_autospec(
        ci_release.urllib.request.urlopen, side_effect=lambda *a, **k: Interrupted()
    )
    monkeypatch.setattr(ci_release.urllib.request, "urlopen", fetch)
    monkeypatch.setattr(ci_release, "TOOL_DOWNLOAD_SECONDS", 0.03, raising=False)
    original = signal.getsignal(signal.SIGALRM)

    def previous(signum, frame):
        raise AssertionError("previous alarm must not run")

    signal.signal(signal.SIGALRM, previous)
    target = tmp_path / "partial"
    try:
        with pytest.raises(TimeoutError, match="tool_download_deadline"):
            ci_release.download(target, (ci_release.BUILDKIT[0], 14, "0" * 64, 1))
        assert signal.getsignal(signal.SIGALRM) is previous
        assert signal.getitimer(signal.ITIMER_REAL)[0] == 0
    finally:
        signal.signal(signal.SIGALRM, original)
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0].removeprefix("Tool download failure: "))
    assert record["tool"] == "buildkit" and record["bytes_returned"] == 2
    assert record["expected_bytes"] == 14 and record["category"] == "download_deadline"
    assert record["stage"] == "read" and 0 < record["elapsed_seconds"] < 0.5
    assert target.read_bytes() == b"ok" and target.stat().st_mode & 0o111 == 0
    fetch.assert_called_once()


@pytest.mark.parametrize(
    "error_type,category",
    [
        (TimeoutError, "read_timeout"),
        (OSError, "io"),
        (ValueError, "validation"),
        (RuntimeError, "unexpected"),
        (KeyboardInterrupt, "cancelled"),
    ],
)
def test_q127_failure_observation_preserves_exception_and_privacy(
    tmp_path,
    monkeypatch,
    capsys,
    error_type,
    category,
):
    import json
    import signal

    attempts = 2 if error_type is TimeoutError else 1
    error = error_type("SENSITIVE provider/path/header/body")

    class Failing(io.BytesIO):
        def read(self, size):
            raise error

    fetch = create_autospec(
        ci_release.urllib.request.urlopen, side_effect=lambda *a, **k: Failing()
    )
    monkeypatch.setattr(ci_release.urllib.request, "urlopen", fetch)
    previous = signal.getsignal(signal.SIGALRM)
    target = tmp_path / "private-path"
    with pytest.raises(error_type) as caught:
        ci_release.download(target, ci_release.BUILDX)
    assert caught.value is error
    assert signal.getsignal(signal.SIGALRM) is previous
    assert signal.getitimer(signal.ITIMER_REAL)[0] == 0
    output = capsys.readouterr().out
    lines = output.splitlines()
    assert len(lines) == attempts
    assert lines[-1].startswith("Tool download failure: ")
    record = json.loads(lines[-1].removeprefix("Tool download failure: "))
    assert set(record) == {
        "tool",
        "attempt",
        "total_bytes_returned",
        "bytes_returned",
        "expected_bytes",
        "elapsed_seconds",
        "stage",
        "category",
    }
    assert record["tool"] == "buildx" and record["category"] == category
    assert (
        record["attempt"] == attempts
        and record["total_bytes_returned"] == 0
        and record["bytes_returned"] == 0
        and record["expected_bytes"] == ci_release.BUILDX[1]
        and record["stage"] == "read"
    )
    assert all(
        value not in output for value in ("SENSITIVE", "https://", str(tmp_path), "provider")
    )
    assert target.stat().st_mode & 0o111 == 0
    assert fetch.call_count == attempts


def test_q127_bad_hash_and_size_never_make_tool_executable(tmp_path, monkeypatch, capsys):
    import json

    body = b"bounded"
    fetch = create_autospec(
        ci_release.urllib.request.urlopen, side_effect=lambda *a, **k: io.BytesIO(body)
    )
    monkeypatch.setattr(ci_release.urllib.request, "urlopen", fetch)
    for i, size, expected in (
        (0, len(body) + 1, hashlib.sha256(body).hexdigest()),
        (1, len(body), "0" * 64),
    ):
        target = tmp_path / str(i)
        with pytest.raises(ValueError, match="tool_checksum"):
            ci_release.download(target, (ci_release.COMPOSE[0], size, expected, 1))
        assert target.stat().st_mode & 0o111 == 0
        record = json.loads(capsys.readouterr().out.removeprefix("Tool download failure: "))
        assert record["stage"] == "checksum" and record["category"] == "validation"
        assert record["bytes_returned"] == len(body) and record["expected_bytes"] == size
    assert fetch.call_count == 2  # Each failed download is single-shot.


def test_q127_broken_diagnostic_cannot_replace_original_exception(tmp_path, monkeypatch):
    original = OSError("private original")
    monkeypatch.setattr(
        ci_release.urllib.request,
        "urlopen",
        create_autospec(
            ci_release.urllib.request.urlopen,
            side_effect=original,
        ),
    )
    monkeypatch.setattr(
        ci_release, "print", create_autospec(print, side_effect=BrokenPipeError), raising=False
    )
    with pytest.raises(OSError) as caught:
        ci_release.download(tmp_path / "not-created", ci_release.BUILDX)
    assert caught.value is original


def test_q127_actual_cancellation_signal_during_download_is_not_success(
    tmp_path, monkeypatch, capsys
):
    import json
    import os
    import signal

    class Cancelled(io.BytesIO):
        def read(self, size):
            os.kill(os.getpid(), signal.SIGINT)  # Only this test process; entry owns handler.
            raise AssertionError("signal did not interrupt the read")

    fetch = create_autospec(
        ci_release.urllib.request.urlopen, side_effect=lambda *a, **k: Cancelled()
    )
    monkeypatch.setattr(ci_release.urllib.request, "urlopen", fetch)
    numbers = (signal.SIGINT, signal.SIGTERM, signal.SIGUSR1, signal.SIGALRM)
    previous = {number: signal.getsignal(number) for number in numbers}
    target = tmp_path / "partial"
    with pytest.raises(KeyboardInterrupt), ci_release.cancellation_signals() as owner:
        ci_release.download(target, (ci_release.COMPOSE[0], 1, "0" * 64, 1))
    assert owner.requested
    assert {number: signal.getsignal(number) for number in numbers} == previous
    assert signal.getitimer(signal.ITIMER_REAL)[0] == 0
    record = json.loads(capsys.readouterr().out.removeprefix("Tool download failure: "))
    assert record["category"] == "cancelled" and record["stage"] == "read"
    assert record["bytes_returned"] == 0 and target.stat().st_mode & 0o111 == 0
    fetch.assert_called_once()


def test_verified_download_observation_is_separate_from_failures_and_never_echoes_path(
    tmp_path, monkeypatch, capsys
):
    import json

    body = b"ordinary-small-fixture"
    fetch = create_autospec(
        ci_release.urllib.request.urlopen, side_effect=lambda *a, **k: io.BytesIO(body)
    )
    monkeypatch.setattr(ci_release.urllib.request, "urlopen", fetch)
    target = tmp_path / "private-sentinel"
    spec = (ci_release.BUILDX[0], len(body), hashlib.sha256(body).hexdigest(), 1)
    ci_release.download(target, spec)
    output = capsys.readouterr().out
    record = json.loads(output.removeprefix("Tool download verified: "))
    assert record["tool"] == "buildx" and record["bytes_returned"] == len(body)
    assert record["expected_bytes"] == len(body) and record["elapsed_seconds"] >= 0
    assert target.read_bytes() == body and target.stat().st_mode & 0o777 == 0o700
    assert "private-sentinel" not in output and "https:" not in output
    with pytest.raises(ValueError, match="tool_checksum"):
        ci_release.download(tmp_path / "bad", (spec[0], spec[1], "0" * 64, 1))
    output = capsys.readouterr().out
    assert "Tool download verified:" not in output
    assert "Tool download failure:" in output


@pytest.mark.parametrize(
    "tool,trigger,first_mib,checkpoint,cap,expected_attempts",
    [
        ("buildkit", "slow", 6, 20, 128, 2),
        ("buildkit", "slow", 7, 60, 128, 2),
        ("buildkit", "slow", 8, 20, 128, 1),
        ("buildkit", "slow", 6, 19.999, 128, 1),
        ("buildkit", "slow", 6, 60.001, 128, 1),
        ("buildkit", "slow", 6, 20, 15, 1),
        ("buildkit", "timeout", 6, 30, 128, 2),
        ("buildkit", "timeout", 6, 60.001, 128, 1),
        ("buildkit", "timeout", 6, 30, 15, 1),
        ("compose", "slow", 3, 20, 64, 2),
        ("compose", "timeout", 6, 30, 64, 2),
        ("buildx", "slow", 6, 20, 80, 2),
        ("buildx", "timeout", 6, 30, 80, 2),
        ("buildx", "slow", 8, 20, 80, 1),
        ("buildx", "slow", 7, 19.999, 80, 1),
        ("buildx", "slow", 7, 60, 80, 2),
        ("buildx", "timeout", 6, 60.001, 80, 1),
        ("compose", "slow", 4, 20, 64, 1),
        ("compose", "slow", 3, 19.999, 64, 1),
        ("compose", "slow", 3, 60.001, 64, 1),
        ("compose", "timeout", 6, 60, 64, 2),
    ],
)
def test_tool_restart_with_early_progress_and_both_budgets(
    tmp_path, monkeypatch, capsys, tool, trigger, first_mib, checkpoint, cap, expected_attempts
):
    import json
    import signal

    mib = 1024**2
    body = b"x" * (10 * mib)
    now = [0.0]
    original_error = TimeoutError("private timeout")
    target = tmp_path / "tool"

    class First(io.BytesIO):
        def read(self, size):
            at_checkpoint = self.tell() == (first_mib - (trigger == "slow")) * mib
            if at_checkpoint:
                now[0] = checkpoint
                if trigger == "timeout":
                    raise original_error
            return super().read(size)

    first, second = First(body), io.BytesIO(body)

    def open_tool(url, timeout):
        assert timeout == 30
        if fetch.call_count == 1:
            return first
        assert first.closed and not target.exists()
        return second

    fetch = create_autospec(ci_release.urllib.request.urlopen, side_effect=open_tool)
    monkeypatch.setattr(ci_release.urllib.request, "urlopen", fetch)
    monkeypatch.setattr(ci_release.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(signal, "setitimer", timer := create_autospec(signal.setitimer))
    url = getattr(ci_release, tool.upper())[0]
    spec = (url, len(body), hashlib.sha256(body).hexdigest(), cap)
    if trigger == "timeout" and expected_attempts == 1:
        with pytest.raises(TimeoutError) as caught:
            ci_release.download(target, spec)
        assert caught.value is original_error
    else:
        ci_release.download(target, spec)
        assert target.read_bytes() == body
    assert fetch.call_count == expected_attempts
    assert all(call.args == (url,) for call in fetch.call_args_list)
    assert [call.args for call in timer.call_args_list] == [
        (signal.ITIMER_REAL, 180),
        (signal.ITIMER_REAL, 0),
    ]
    output = capsys.readouterr().out.splitlines()
    if expected_attempts == 2:
        retry, end = (json.loads(line.split(": ", 1)[1]) for line in output)
        assert retry["tool"] == end["tool"] == tool
        assert retry["attempt"] == 1 and end["attempt"] == 2
        assert retry["elapsed_seconds"] == checkpoint
        assert retry["total_bytes_returned"] == retry["bytes_returned"]
        assert end["bytes_returned"] == len(body)
        assert all("https:" not in line and "private timeout" not in line for line in output)
        assert retry["category"] == ("read_timeout" if trigger == "timeout" else "slow_progress")
        assert retry["bytes_returned"] == first_mib * mib
        assert end["total_bytes_returned"] == first_mib * mib + len(body)
        assert second.closed
    else:
        assert len(output) == 1 and "retry:" not in output[0]
    assert first.closed


@pytest.mark.parametrize(
    "failure",
    [
        "second_timeout",
        "second_corrupt",
        "second_extra",
        "second_late",
        "replacement",
        "tls",
        "cancel",
    ],
)
@pytest.mark.parametrize("asset", [ci_release.BUILDKIT, ci_release.BUILDX, ci_release.COMPOSE])
def test_tool_restart_does_not_skip_integrity_or_take_foreign_partial(
    tmp_path, monkeypatch, failure, asset
):
    import signal
    import ssl

    mib = 1024**2
    body = b"x" * (10 * mib)
    now = [0.0]
    target = tmp_path / "tool"

    class First(io.BytesIO):
        def read(self, size):
            if self.tell() == mib:
                now[0] = 20
                if failure == "replacement":
                    target.rename(tmp_path / "owned-moved")
                    target.write_bytes(b"other owner")
                if failure == "tls":
                    raise ssl.SSLCertVerificationError("synthetic certificate")
                if failure == "cancel":
                    raise KeyboardInterrupt
            return super().read(size)

    class Second(io.BytesIO):
        reads = 0

        def read(self, size):
            self.reads += 1
            if failure == "second_timeout":
                raise TimeoutError("synthetic second timeout")
            if failure == "second_late" and self.tell() == len(body) - mib:
                now[0] = 180.001
            return super().read(size)

    payload = {
        "second_corrupt": b"y" * len(body),
        "second_extra": body + b"!",
    }.get(failure, body)
    second = Second(payload)
    fetch = create_autospec(ci_release.urllib.request.urlopen, side_effect=[First(body), second])
    monkeypatch.setattr(ci_release.urllib.request, "urlopen", fetch)
    monkeypatch.setattr(ci_release.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(signal, "setitimer", create_autospec(signal.setitimer))
    # Leave room for an extra byte after the discarded 2 MiB and the entire archive.
    spec = (asset[0], len(body), hashlib.sha256(body).hexdigest(), 13)
    errors = {
        "second_timeout": TimeoutError,
        "second_corrupt": ValueError,
        "second_extra": ValueError,
        "second_late": ValueError,
        "replacement": ValueError,
        "tls": ssl.SSLCertVerificationError,
        "cancel": KeyboardInterrupt,
    }
    with pytest.raises(errors[failure]) as caught:
        ci_release.download(target, spec)
    if failure == "second_extra":
        # Reject the first excess byte before writing it or asking for EOF.
        assert str(caught.value) == "tool_checksum"
        assert second.reads == 11 and target.read_bytes() == body
    elif failure == "second_late":
        assert str(caught.value).startswith("tool_download_bound ")
        assert second.reads == 10 and target.stat().st_size == len(body) - mib
    elif failure == "second_corrupt":
        assert str(caught.value) == "tool_checksum"
        assert second.reads == 11 and target.read_bytes() == payload
    assert fetch.call_count == (2 if failure.startswith("second_") else 1)
    if failure == "replacement":
        assert target.read_bytes() == b"other owner"
    assert not target.stat().st_mode & 0o111
