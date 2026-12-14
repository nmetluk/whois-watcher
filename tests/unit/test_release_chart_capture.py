"""The real unknown path distinguishes missing proof from unavailable capture."""

import json
import os
from unittest.mock import create_autospec

import pytest

from scripts.release_lib import runner
from scripts.release_lib.contracts import ReleaseError
from scripts.release_lib.native import Native
from scripts.release_lib.owned import OwnedSandbox
from scripts.release_lib.state import Store
from tests.release_helpers import bundle
from tests.unit.test_release_portable import target


@pytest.mark.parametrize(
    "kind,expected,state",
    [
        ("empty", "missing", "read"),
        ("absent", "capture_unavailable", "absent"),
        ("oversize", "capture_oversize", "oversize"),
        ("unreadable", "capture_unavailable", "unreadable"),
    ],
)
def test_first_chart_capture_outcomes_preserve_original_unknown(
    tmp_path, monkeypatch, capsys, kind, expected, state
):
    artifact = bundle(tmp_path)
    store = Store(tmp_path / "private")
    adapter = Native(target(tmp_path), store)
    monkeypatch.setattr(
        adapter, "compose", create_autospec(adapter.compose, return_value=["docker", "compose"])
    )
    sandbox = object.__new__(OwnedSandbox)
    sandbox.owner, sandbox.project, sandbox.run_ids = "a" * 32, "own-project", set()
    sandbox._save = create_autospec(sandbox._save)
    sandbox.command = create_autospec(
        sandbox.command, side_effect=RuntimeError("metadata unavailable")
    )
    failure = ReleaseError("native_outcome_unknown")
    actual_open = os.open

    def execute(args, operation, timeout, *, container=None, **kwargs):
        [run] = sandbox.run_ids
        output = store.runs / (run + "-chart_first.stdout")
        assert timeout == 135
        if kind != "absent":
            with output.open("wb") as stream:
                if kind == "oversize":
                    stream.truncate(16 * 1024**2 + 1)  # Small own sparse file, no disk filling.
        if kind == "unreadable":

            def opened(path, flags, *args, **kwargs):
                if os.fspath(path) == str(output):
                    raise PermissionError("private-sentinel")
                return actual_open(path, flags, *args, **kwargs)

            monkeypatch.setattr(os, "open", create_autospec(actual_open, side_effect=opened))
        raise failure

    constructor = create_autospec(runner.Runner)
    constructor.return_value.execute.side_effect = execute
    monkeypatch.setattr(runner, "Runner", constructor)
    with pytest.raises(ReleaseError) as caught:
        sandbox.first_chart(adapter, artifact)
    assert caught.value is failure
    output = capsys.readouterr().out
    observation = json.loads(output.split("Owned chart observation: ", 1)[1].splitlines()[0])
    assert observation["final_record"] == expected
    assert observation["capture_state"] == state
    assert not observation["runner_acknowledged"]
    assert "private-sentinel" not in output
    constructor.return_value.execute.assert_called_once()
    assert all(call.args[0][:2] != ["docker", "rm"] for call in sandbox.command.call_args_list)


def test_capture_read_is_bounded_once_and_closes_descriptor(tmp_path, monkeypatch):
    import io

    from scripts.release_lib import chart_observation as observer

    path = tmp_path / "captured.stdout"
    path.write_bytes(b"ordinary bounded capture")
    original = os.fdopen
    streams = []
    readers = []

    def opened(fd, mode):
        source = original(fd, mode)
        streams.append(source)
        reader = create_autospec(io.BufferedReader, instance=True)
        reader.__enter__.return_value = reader
        reader.__exit__.side_effect = lambda *args: source.close()
        reader.read.side_effect = source.read
        readers.append(reader)
        return reader

    monkeypatch.setattr(os, "fdopen", create_autospec(original, side_effect=opened))
    value = observer.capture_chart(path, "ww-chart-" + "a" * 32, "arq:queue", 1, 2)
    assert value["capture_state"] == "read" and value["final_record"] == "missing"
    assert len(readers) == 1 and streams[0].closed
    readers[0].read.assert_called_once_with(16 * 1024**2 + 1)


@pytest.mark.parametrize("cancelled", [False, True])
def test_first_chart_diagnostic_bug_cannot_replace_original_error(
    tmp_path, monkeypatch, capsys, cancelled
):
    import asyncio

    from scripts.release_lib import chart_observation as observer

    artifact = bundle(tmp_path)
    adapter = Native(target(tmp_path), Store(tmp_path / "private"))
    monkeypatch.setattr(
        adapter, "compose", create_autospec(adapter.compose, return_value=["docker", "compose"])
    )
    sandbox = object.__new__(OwnedSandbox)
    sandbox.owner, sandbox.project, sandbox.run_ids = "a" * 32, "own-project", set()
    sandbox._save = create_autospec(sandbox._save)
    sandbox.command = create_autospec(
        sandbox.command, side_effect=RuntimeError("metadata unavailable")
    )
    failure = asyncio.CancelledError() if cancelled else ReleaseError("native_outcome_unknown")
    constructor = create_autospec(runner.Runner)
    constructor.return_value.execute.side_effect = failure
    monkeypatch.setattr(runner, "Runner", constructor)
    diagnostic = create_autospec(
        observer.capture_chart, side_effect=RuntimeError("private-sentinel")
    )
    monkeypatch.setattr(observer, "capture_chart", diagnostic)
    with pytest.raises(type(failure)) as caught:
        sandbox.first_chart(adapter, artifact)
    assert caught.value is failure
    assert "private-sentinel" not in capsys.readouterr().out
    diagnostic.assert_called_once()
    constructor.return_value.execute.assert_called_once()


@pytest.mark.parametrize("cancelled", [False, True])
def test_first_chart_closed_stdout_never_replaces_primary_outcome(tmp_path, monkeypatch, cancelled):
    import asyncio
    import sys

    artifact = bundle(tmp_path)
    adapter = Native(target(tmp_path), Store(tmp_path / "private"))
    monkeypatch.setattr(
        adapter, "compose", create_autospec(adapter.compose, return_value=["docker", "compose"])
    )
    sandbox = object.__new__(OwnedSandbox)
    sandbox.owner, sandbox.project, sandbox.run_ids = "a" * 32, "own-project", set()
    sandbox._save = create_autospec(sandbox._save)
    sandbox.command = create_autospec(
        sandbox.command, side_effect=RuntimeError("metadata unavailable")
    )
    failure = asyncio.CancelledError() if cancelled else ReleaseError("native_outcome_unknown")
    constructor = create_autospec(runner.Runner)
    constructor.return_value.execute.side_effect = failure
    monkeypatch.setattr(runner, "Runner", constructor)
    read_fd, write_fd = os.pipe()
    os.close(read_fd)
    with os.fdopen(write_fd, "wb", buffering=0) as pipe:
        import io

        closed_peer = io.TextIOWrapper(pipe, write_through=True)
        with monkeypatch.context() as context:
            context.setattr(sys, "stdout", closed_peer)
            with pytest.raises(type(failure)) as caught:
                sandbox.first_chart(adapter, artifact)
            assert caught.value is failure
    constructor.return_value.execute.assert_called_once()
    assert all(call.args[0][:2] != ["docker", "rm"] for call in sandbox.command.call_args_list)
