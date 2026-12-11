"""Actual daemon negative/positive guard using one small owned empty network."""

import json
import os
import re
import select
import shutil
import signal
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.release_lib.contracts import ReleaseError
from scripts.release_lib.sandbox_registry import Allocation, reconcile, save

pytestmark = pytest.mark.skipif(
    os.getenv("WW_RELEASE_NATIVE") != "1", reason="owned release-contract Linux job only"
)


def test_guardian_after_controller_cancel_removes_only_exact_allocation():
    owner = os.environ["WW_RELEASE_JOB_UUID"]
    root = Path(os.environ["WW_RELEASE_TARGET_ROOT"]) / ("sandbox-" + owner)
    root.mkdir(mode=0o700)
    allocation = Allocation(1, owner, str(root), (), (), ())
    save(root, allocation)  # Durable exact scope BEFORE daemon side effects.
    project = allocation.project

    def run(*args):
        return subprocess.run(list(args), check=True, capture_output=True, timeout=30).stdout

    # Controller exits by signal with no cleanup/finally; journal survives it.
    source = """
import subprocess,sys
owner,project=sys.argv[1:]
value=subprocess.check_output(['docker','network','create','--internal','--label','ww.release.sandbox='+owner,'--label','com.docker.compose.project='+project,'--label','com.docker.compose.network=owned',project+'_owned'],timeout=30)
print(value.decode().strip(),flush=True)
sys.stdin.buffer.read(1)
"""
    environment = {
        key: value
        for key, value in os.environ.items()
        if key in ("PATH", "DOCKER_HOST", "DOCKER_CONFIG", "RUNNER_TRACKING_ID")
    }
    controller = subprocess.Popen(
        [sys.executable, "-c", source, owner, project],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=environment,
    )
    fd = os.pidfd_open(controller.pid)
    identity = None
    try:
        assert select.select([controller.stdout], [], [], 45)[0]
        identity = controller.stdout.readline(128).decode().strip()
        assert re.fullmatch(r"[0-9a-f]{64}", identity)
        signal.pidfd_send_signal(fd, signal.SIGTERM)
        assert controller.wait(timeout=5) == -signal.SIGTERM
        assert (root / "allocation.json").exists()
        observed = json.loads(run("docker", "network", "inspect", identity))[0]
        assert observed["Id"] == identity and observed["Name"] == project + "_owned"
        with pytest.raises(ReleaseError, match="sandbox_registry_binding"):
            reconcile(root, "0" * 32)
        # Wrong binding did not touch the actual owned network.
        assert json.loads(run("docker", "network", "inspect", identity))[0]["Id"] == identity
        reconcile(root, owner)
        result = subprocess.run(
            ["docker", "network", "inspect", identity], capture_output=True, timeout=30
        )
        assert result.returncode != 0 and b"not found" in result.stderr.lower()
        identity = None
        reconcile(root, owner)  # Idempotent exact-owner cleanup, not mutation replay.
    finally:
        if controller.poll() is None:
            signal.pidfd_send_signal(fd, signal.SIGTERM)
            controller.wait(timeout=5)
        os.close(fd)
        controller.stdin.close()
        controller.stdout.close()
        controller.stderr.close()
        if identity is not None:
            observed = json.loads(run("docker", "network", "inspect", identity))[0]
            assert observed["Id"] == identity and observed["Labels"]["ww.release.sandbox"] == owner
            run("docker", "network", "rm", identity)
        shutil.rmtree(root)
