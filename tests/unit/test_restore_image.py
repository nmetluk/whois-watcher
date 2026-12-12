"""Offline primary-identity and parent-deadline guards, not native image proof."""

from __future__ import annotations

import base64
import json
import subprocess
import time
from unittest.mock import create_autospec, patch

import pytest

from scripts.release_lib import drill_image, runtime


def test_fixed_pg_metadata_is_one_platform_and_full_blob_graph() -> None:
    value = drill_image.metadata()
    assert value.platform == "linux/amd64"
    assert value.manifest == drill_image.PG_ID and value.config == drill_image.PG_CONFIG
    assert len(value.manifest_bytes) == 3453 and len(value.config_bytes) == 10165
    assert len(value.blobs) == 15 and len({b.name for b in value.blobs}) == 15
    assert value.manifest != value.config


@pytest.mark.parametrize("field", ["manifest", "config"])
def test_mutated_raw_metadata_cannot_reach_docker(field: str) -> None:
    original = drill_image.Path(__file__).parents[2] / "scripts/release_lib/drill_pg_image.json"
    data = json.loads(original.read_bytes())
    raw = bytearray(base64.b64decode(data[field]))
    raw[len(raw) // 2] ^= 1
    data[field] = base64.b64encode(raw).decode()
    with (
        patch.object(
            drill_image.Path, "read_bytes", autospec=True, return_value=json.dumps(data).encode()
        ),
        patch.object(drill_image, "engine", autospec=True) as engine,
        pytest.raises(ValueError, match="pg_profile_identity"),
    ):
        drill_image.attest(10)
    engine.assert_not_called()


def test_parent_deadline_is_enforced_before_first_command_and_propagated() -> None:
    version = {
        "Version": "29.10.1",
        "ApiVersion": "1.52",
        "MinAPIVersion": "1.44",
        "GitCommit": "observed",
        "Os": "linux",
        "Arch": "amd64",
    }
    info = {
        "DriverStatus": [["driver-type", "io.containerd.snapshotter.v1"]],
        "SecurityOptions": ["name=rootless"],
    }
    command = create_autospec(
        subprocess.run,
        side_effect=[
            subprocess.CompletedProcess([], 0, stdout=json.dumps(version).encode()),
            subprocess.CompletedProcess([], 0, stdout=json.dumps(info).encode()),
        ],
    )
    with patch.object(runtime.subprocess, "run", command):
        with pytest.raises(ValueError, match="runtime_metadata_deadline"):
            runtime.engine(deadline=time.monotonic() - 1)
        command.assert_not_called()
        assert runtime.engine(deadline=time.monotonic() + 10).architecture == "amd64"
    timeouts = [c.kwargs["timeout"] for c in command.call_args_list]
    assert 0 < timeouts[1] <= timeouts[0] <= 10


@pytest.mark.parametrize("stage", ["read", "wait"])
def test_stream_cancel_stops_and_joins_exact_child(stage: str) -> None:
    import sys
    import threading

    stop = threading.Event()
    program = (
        "import time; time.sleep(20)"
        if stage == "read"
        else "import os,time;os.close(1);os.close(2);time.sleep(20)"
    )
    with runtime.ProcessStream([sys.executable, "-c", program], 10, cancelled=stop) as child:
        if stage == "wait":
            assert child.read(1) == b""
        stop.set()
        with pytest.raises(ValueError, match="readback_cancelled"):
            child.read(1) if stage == "read" else child.finish()
    assert child.process.poll() is not None


def test_cancelled_image_admission_never_invokes_metadata_command() -> None:
    import threading

    stop = threading.Event()
    stop.set()
    with patch.object(runtime, "command", autospec=True) as command:
        with pytest.raises(ValueError, match="readback_cancelled"):
            runtime.engine(deadline=time.monotonic() + 10, cancelled=stop)
        command.assert_not_called()
