"""Read-only diagnostics drain bounded pipes without retaining raw caller data."""

import json
import subprocess
import sys
from unittest.mock import create_autospec

import pytest

from scripts.release_lib import probe_observation as observer
from scripts.release_lib import runtime


@pytest.mark.parametrize("stream", ["stdout", "stderr"])
def test_actual_log_child_returns_only_closed_records(tmp_path, monkeypatch, stream):
    packet = {
        "version": 1,
        "origin": "resident",
        "boundary": "work",
        "status": 2,
        "kind": "ValueError",
        "reason": "schema",
    }
    path = tmp_path / "source.bin"
    path.write_bytes(
        b"private-sentinel\n" * 400 + observer.PREFIX.encode() + json.dumps(packet).encode() + b"\n"
    )
    original = subprocess.Popen

    def process(args, **kwargs):
        assert args == ["docker", "logs", "--tail", "30", "c" * 64]
        return original(
            [
                sys.executable,
                "-c",
                "import sys;from pathlib import Path;getattr(sys,sys.argv[2]).buffer.write(Path(sys.argv[1]).read_bytes())",
                str(path),
                stream,
            ],
            **kwargs,
        )

    factory = create_autospec(original, side_effect=process)
    monkeypatch.setattr(subprocess, "Popen", factory)
    value = observer.role_log_observation("c" * 64)
    assert value == {"capture_state": "read", "records": [packet]}
    assert "private-sentinel" not in repr(value)
    factory.assert_called_once()


def test_role_transfer_is_bounded_before_accumulation(monkeypatch):
    constructor = create_autospec(runtime.ProcessStream)
    source = constructor.return_value
    source.__enter__.return_value = source
    source.__exit__.return_value = False
    source.read.side_effect = [b"x" * 4096] * 4097
    monkeypatch.setattr(runtime, "ProcessStream", constructor)
    value = observer.role_log_observation("c" * 64)
    assert value == {"capture_state": "oversize", "records": []}
    assert source.read.call_count == 4097
    assert all(call.args == (4096,) for call in source.read.call_args_list)
    assert constructor.call_args.kwargs["stderr_cap"] == 16 * 1024**2
    source.finish.assert_not_called()
    source.__exit__.assert_called_once()
