"""One timer and one byte budget per approved CI tool. No network or daemon."""

import hashlib
import io
import json
import signal
import subprocess
from contextlib import nullcontext
from unittest.mock import create_autospec

import pytest

from scripts import ci_release

MIB = 1024**2
TOOLS = (ci_release.BUILDX, ci_release.COMPOSE, ci_release.BUILDKIT)


@pytest.mark.parametrize("asset", TOOLS, ids=["buildx", "compose", "buildkit"])
@pytest.mark.parametrize("excess", [0, 1])
def test_read_timeout_needs_room_for_the_entire_pinned_file(
    tmp_path, monkeypatch, capsys, asset, excess
):
    url, length, _, budget = asset
    discarded = budget * MIB - length + excess
    now = [0.0]
    original = TimeoutError("first read")
    final = TimeoutError("second read")

    class Partial(io.BytesIO):
        def read(self, size):
            if self.tell() == discarded:
                now[0] = 60.0
                raise original
            return super().read(size)

    class Restart(io.BytesIO):
        def read(self, size):
            raise final

    opened = create_autospec(
        ci_release.urllib.request.urlopen, side_effect=[Partial(b"a" * discarded), Restart()]
    )
    monkeypatch.setattr(ci_release.urllib.request, "urlopen", opened)
    monkeypatch.setattr(ci_release.time, "monotonic", lambda: now[0])
    with pytest.raises(TimeoutError) as caught:
        ci_release.download(tmp_path / "asset", asset)
    assert caught.value is (original if excess else final)
    assert opened.call_count == (1 if excess else 2)
    assert all(call.args == (url,) for call in opened.call_args_list)
    last = json.loads(
        capsys.readouterr().out.splitlines()[-1].removeprefix("Tool download failure: ")
    )
    assert last["attempt"] == opened.call_count
    assert last["total_bytes_returned"] == discarded
    assert last["bytes_returned"] == (discarded if excess else 0)


@pytest.mark.parametrize(
    "asset,threshold", [(ci_release.BUILDX, 8), (ci_release.COMPOSE, 4), (ci_release.BUILDKIT, 8)]
)
@pytest.mark.parametrize("delta", [-1, 0, 1])
def test_first_return_at_twenty_seconds_uses_strict_byte_threshold(
    tmp_path, monkeypatch, capsys, asset, threshold, delta
):
    boundary = threshold * MIB + delta
    now = [0.0]
    body = b"s" * (9 * MIB)

    class First(io.BytesIO):
        def read(self, size):
            if self.tell() < boundary:
                chunk = super().read(min(size, boundary - self.tell()))
                if self.tell() == boundary:
                    now[0] = 20.0
                return chunk
            # This later read is still under budget. Do not reassess progress.
            now[0] = 45.0
            return super().read(size)

    streams = [First(body), io.BytesIO(body)]
    fetch = create_autospec(ci_release.urllib.request.urlopen, side_effect=streams)
    monkeypatch.setattr(ci_release.urllib.request, "urlopen", fetch)
    monkeypatch.setattr(ci_release.time, "monotonic", lambda: now[0])
    target = tmp_path / "complete"
    ci_release.download(target, (asset[0], len(body), hashlib.sha256(body).hexdigest(), asset[3]))
    assert target.read_bytes() == body
    assert fetch.call_count == (2 if delta < 0 else 1)
    if delta < 0:
        line = capsys.readouterr().out.splitlines()[0]
        record = json.loads(line.removeprefix("Tool download retry: "))
        assert record["bytes_returned"] == boundary
        assert record["elapsed_seconds"] == 20.0


def test_compose_steady_105_second_fixture_finishes_in_one_attempt(tmp_path, monkeypatch, capsys):
    url, size, _, cap = ci_release.COMPOSE
    now = [0.0]
    body = b"c" * size

    class Steady(io.BytesIO):
        def read(self, length):
            chunk = super().read(length)
            now[0] = 105 * self.tell() / size
            return chunk

    fetch = create_autospec(ci_release.urllib.request.urlopen, side_effect=[Steady(body)])
    monkeypatch.setattr(ci_release.urllib.request, "urlopen", fetch)
    monkeypatch.setattr(ci_release.time, "monotonic", lambda: now[0])
    target = tmp_path / "compose"
    ci_release.download(target, (url, size, hashlib.sha256(body).hexdigest(), cap))
    fetch.assert_called_once_with(url, timeout=30)
    assert target.stat().st_size == size and target.stat().st_mode & 0o777 == 0o700
    record = json.loads(capsys.readouterr().out.removeprefix("Tool download verified: "))
    assert record["elapsed_seconds"] == 105 and record["total_bytes_returned"] == size


@pytest.mark.parametrize("cause", ["slow", "timeout"])
def test_unrecognized_source_has_only_one_open(tmp_path, monkeypatch, capsys, cause):
    now = [0.0]
    body = b"ok"
    original = TimeoutError("private timeout")

    class First(io.BytesIO):
        def read(self, size):
            now[0] = 20.0
            if cause == "timeout":
                raise original
            return super().read(1)

    fetch = create_autospec(ci_release.urllib.request.urlopen, side_effect=[First(body)])
    monkeypatch.setattr(ci_release.urllib.request, "urlopen", fetch)
    monkeypatch.setattr(ci_release.time, "monotonic", lambda: now[0])
    # Even a near match must not select a policy or supply a diagnostic label.
    spec = (ci_release.COMPOSE[0] + "?private-url", len(body), hashlib.sha256(body).hexdigest(), 64)
    target = tmp_path / "private-target"
    if cause == "timeout":
        with pytest.raises(TimeoutError) as caught:
            ci_release.download(target, spec)
        assert caught.value is original
    else:
        ci_release.download(target, spec)
        assert target.read_bytes() == body
    fetch.assert_called_once()
    out = capsys.readouterr().out
    assert "private" not in out and "https:" not in out
    record = json.loads(out.split(": ", 1)[1])
    assert record["tool"] == "unknown" and record["attempt"] == 1


@pytest.mark.parametrize("event", [signal.SIGALRM, signal.SIGUSR1, signal.SIGTERM])
@pytest.mark.parametrize("attempt", [1, 2])
def test_actual_controller_signals_interrupt_either_read_without_another_open(
    tmp_path, monkeypatch, capsys, event, attempt
):
    class Interrupt(io.BytesIO):
        def read(self, size):
            if fetch.call_count < attempt:
                raise TimeoutError("first socket read")
            signal.raise_signal(event)
            raise AssertionError("entry signal did not interrupt read")

    fetch = create_autospec(
        ci_release.urllib.request.urlopen, side_effect=lambda *a, **k: Interrupt()
    )
    monkeypatch.setattr(ci_release.urllib.request, "urlopen", fetch)
    signals = (signal.SIGINT, signal.SIGTERM, signal.SIGALRM, signal.SIGUSR1)
    previous = {number: signal.getsignal(number) for number in signals}
    target = tmp_path / "owned"
    expected = KeyboardInterrupt if event == signal.SIGTERM else TimeoutError
    with (
        pytest.raises(expected),
        ci_release.cancellation_signals() as owner,
        ci_release.work_budget(),
    ):
        ci_release.download(target, ci_release.COMPOSE)
    assert fetch.call_count == attempt
    assert owner.requested == (event == signal.SIGTERM)
    assert {number: signal.getsignal(number) for number in signals} == previous
    assert signal.getitimer(signal.ITIMER_REAL)[0] == 0
    assert not target.stat().st_mode & 0o111
    (failure,) = (
        line
        for line in capsys.readouterr().out.splitlines()
        if line.startswith("Tool download failure: ")
    )
    record = json.loads(failure.split(": ", 1)[1])
    assert record["attempt"] == attempt
    assert (
        record["category"]
        == {
            signal.SIGALRM: "download_deadline",
            signal.SIGUSR1: "work_deadline",
            signal.SIGTERM: "cancelled",
        }[event]
    )


def test_timeout_budget_rechecked_after_closing_stream(tmp_path, monkeypatch):
    now = [0.0]
    original = TimeoutError("temporary read timeout")

    class DelayedClose(io.BytesIO):
        def read(self, size):
            now[0] = 60.0
            raise original

        def close(self):
            now[0] = 60.001
            super().close()

    fetch = create_autospec(ci_release.urllib.request.urlopen, side_effect=[DelayedClose()])
    monkeypatch.setattr(ci_release.urllib.request, "urlopen", fetch)
    monkeypatch.setattr(ci_release.time, "monotonic", lambda: now[0])
    with pytest.raises(TimeoutError) as caught:
        ci_release.download(tmp_path / "tool", ci_release.BUILDX)
    assert caught.value is original
    fetch.assert_called_once()


@pytest.mark.parametrize("stage", ["open", "write", "cleanup", "foreign", "existing"])
def test_open_and_local_failures_are_never_socket_retries(tmp_path, monkeypatch, stage):
    target = tmp_path / "tool"
    error = TimeoutError("local timeout")
    now = [0.0]
    body = b"ordinary"
    if stage == "existing":
        target.write_bytes(b"untouched")

    class Incoming(io.BytesIO):
        def read(self, length):
            if stage == "cleanup":
                raise TimeoutError("transient read")
            if stage == "foreign" and self.tell() == len(body):
                target.rename(tmp_path / "moved")
                target.write_bytes(b"untouched")
            if stage == "write":
                now[0] = 20
            return super().read(length)

    path_type = type(target)
    if stage == "write":
        original_open = path_type.open

        class FailingWriter(io.BufferedWriter):
            def write(self, data):
                raise error

        def open_output(path, mode):
            return FailingWriter(original_open(path, mode, buffering=0))

        monkeypatch.setattr(
            path_type, "open", create_autospec(original_open, side_effect=open_output)
        )
    if stage == "cleanup":
        monkeypatch.setattr(
            path_type, "unlink", create_autospec(path_type.unlink, side_effect=error)
        )
    fetch = create_autospec(
        ci_release.urllib.request.urlopen,
        side_effect=[error if stage == "open" else Incoming(body)],
    )
    monkeypatch.setattr(ci_release.urllib.request, "urlopen", fetch)
    monkeypatch.setattr(ci_release.time, "monotonic", lambda: now[0])
    spec = (ci_release.COMPOSE[0], len(body), hashlib.sha256(body).hexdigest(), 64)
    expected = {"foreign": ValueError, "existing": FileExistsError}.get(stage, TimeoutError)
    with pytest.raises(expected) as caught:
        ci_release.download(target, spec)
    fetch.assert_called_once()
    if stage in ("existing", "foreign"):
        assert target.read_bytes() == b"untouched" and not target.stat().st_mode & 0o111
    else:
        assert caught.value is error


@pytest.mark.parametrize(
    "mode", ["installed", "missing", "unknown_path", "permission denied", "connection refused"]
)
def test_plugin_requests_compose_only_for_approved_missing_cli(tmp_path, monkeypatch, mode):
    from pathlib import Path

    monkeypatch.setattr(ci_release.sys, "platform", "linux")
    monkeypatch.setattr(ci_release.platform, "machine", lambda: "x86_64")
    monkeypatch.delenv("DOCKER_CONFIG", raising=False)
    monkeypatch.delenv("DOCKER_CONTEXT", raising=False)
    monkeypatch.delenv("RUNNER_TEMP", raising=False)
    monkeypatch.setenv("DOCKER_HOST", "unix:///synthetic")
    local = tmp_path / "installed"
    local.write_bytes(b"keep")
    version = ci_release.COMPOSE[0].split("/download/")[1].split("/")[0]
    buildx = ci_release.BUILDX[0].split("/download/")[1].split("/")[0]
    error = subprocess.CalledProcessError(
        125,
        ["docker", "compose", "version"],
        stderr="unknown flag: --short" if mode == "missing" else mode,
    )

    def respond(args, env):
        if args[1] == "compose":
            if "DOCKER_CONFIG" in env:
                return version if mode == "missing" else "v2.99.0"
            if mode not in ("installed", "unknown_path"):
                raise error
            return "v2.99.0"
        if args[1] == "buildx":
            return buildx + " synthetic"
        if "json" in args[-1]:
            return json.dumps(
                [{"Name": "compose", "Path": str(local)}] if mode == "installed" else []
            )
        return "owned"

    monkeypatch.setattr(
        ci_release, "command", create_autospec(ci_release.command, side_effect=respond)
    )
    monkeypatch.setattr(
        ci_release,
        "builder",
        create_autospec(ci_release.builder, side_effect=lambda root, env, owner: nullcontext(env)),
    )
    monkeypatch.setattr(ci_release, "download", download := create_autospec(ci_release.download))
    owner = ci_release.Cancellation()
    if mode in ("permission denied", "connection refused"):
        with pytest.raises(subprocess.CalledProcessError) as caught, ci_release.plugin(owner):
            pytest.fail("unavailable CLI admitted")
        assert caught.value is error
        download.assert_not_called()
    elif mode == "unknown_path":
        with (
            pytest.raises(ValueError, match="existing_compose_path_unknown"),
            ci_release.plugin(owner),
        ):
            pytest.fail("unverified local CLI admitted")
        assert [c.args[1] for c in download.call_args_list] == [ci_release.BUILDX]
    else:
        with ci_release.plugin(owner) as env:
            plugin = Path(env["DOCKER_CONFIG"]) / "cli-plugins" / "docker-compose"
            if mode == "installed":
                assert plugin.is_symlink() and plugin.samefile(local)
            assert [c.args[1] for c in download.call_args_list] == (
                [ci_release.BUILDX, ci_release.COMPOSE]
                if mode == "missing"
                else [ci_release.BUILDX]
            )
        assert local.read_bytes() == b"keep"


def test_last_allowed_byte_on_restart_then_cap_rejection(tmp_path, monkeypatch, capsys):
    body = b"x" * MIB
    target = tmp_path / "asset"

    class Interrupted(io.BytesIO):
        def read(self, size):
            if self.tell():
                raise TimeoutError("transient read")
            return super().read(size)

    class Extra(io.BytesIO):
        def read(self, size):
            if self.tell() == len(body):
                assert size == 1
            return super().read(size)

    spec = (ci_release.COMPOSE[0], len(body), hashlib.sha256(body).hexdigest(), 2)

    fetch = create_autospec(
        ci_release.urllib.request.urlopen, side_effect=[Interrupted(body), Extra(body + b"!")]
    )
    monkeypatch.setattr(ci_release.urllib.request, "urlopen", fetch)
    with pytest.raises(ValueError, match="^tool_download_bound ") as caught:
        ci_release.download(target, spec)
    assert f"bytes={2*MIB+1} " in str(caught.value)
    assert fetch.call_count == 2 and target.read_bytes() == body
    assert target.stat().st_mode & 0o111 == 0
    line = capsys.readouterr().out.splitlines()[-1]
    record = json.loads(line.removeprefix("Tool download failure: "))
    assert record["attempt"] == 2 and record["stage"] == "bounds"
    assert record["total_bytes_returned"] == 2 * MIB + 1 and record["bytes_returned"] == MIB + 1


@pytest.mark.parametrize("event", ["read_timeout", "slow_progress"])
def test_changed_owner_cannot_be_removed_for_retry(tmp_path, monkeypatch, event):
    import os

    target = tmp_path / "tool"
    now = [0.0]

    class Incoming(io.BytesIO):
        def read(self, length):
            now[0] = 20.0
            if event == "read_timeout":
                raise TimeoutError("socket read")
            return super().read(length)

    original = type(target).lstat

    def different_owner(path):
        actual = original(path)
        fields = list(actual)
        fields[4] = actual.st_uid + 1
        return os.stat_result(fields)

    source = Incoming(b"partial")
    fetch = create_autospec(ci_release.urllib.request.urlopen, side_effect=[source])
    monkeypatch.setattr(ci_release.urllib.request, "urlopen", fetch)
    monkeypatch.setattr(ci_release.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(
        type(target), "lstat", create_autospec(original, side_effect=different_owner)
    )
    with pytest.raises(ValueError, match="tool_download_partial_identity"):
        ci_release.download(target, ci_release.BUILDX)
    assert source.closed and target.is_file() and not target.stat().st_mode & 0o111
    fetch.assert_called_once()


@pytest.mark.parametrize("end_time", [179.999, 180.001])
def test_valid_second_body_must_finish_inside_original_window(tmp_path, monkeypatch, end_time):
    now = [0.0]
    body = b"valid full archive"

    class Reopened(io.BytesIO):
        def read(self, size):
            if self.tell():
                now[0] = end_time  # Count time waiting for the end of the second stream.
            return super().read(size)

    class First(io.BytesIO):
        def read(self, size):
            now[0] = 60.0
            raise TimeoutError("transient")

    fetch = create_autospec(
        ci_release.urllib.request.urlopen, side_effect=[First(), Reopened(body)]
    )
    monkeypatch.setattr(ci_release.urllib.request, "urlopen", fetch)
    monkeypatch.setattr(ci_release.time, "monotonic", lambda: now[0])
    target = tmp_path / "tool"
    asset = (ci_release.BUILDX[0], len(body), hashlib.sha256(body).hexdigest(), 80)
    if end_time > 180:
        with pytest.raises(ValueError, match="^tool_download_bound "):
            ci_release.download(target, asset)
        assert not target.stat().st_mode & 0o111
    else:
        ci_release.download(target, asset)
        assert target.stat().st_mode & 0o777 == 0o700
    assert target.read_bytes() == body and fetch.call_count == 2
