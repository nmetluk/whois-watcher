"""Actual daemon negative/positive guard using one small owned empty network."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from scripts.release_lib.contracts import ReleaseError
from scripts.release_lib.sandbox_registry import Allocation, reconcile, save

pytestmark = pytest.mark.skipif(
    os.getenv("WW_RELEASE_NATIVE") != "1", reason="owned release-contract Linux job only"
)


def test_owned_network_guard_rejects_mismatch_and_removes_only_exact_allocation():
    owner = os.environ["WW_RELEASE_JOB_UUID"]
    root = Path(os.environ["WW_RELEASE_TARGET_ROOT"]) / ("sandbox-" + owner)
    root.mkdir(mode=0o700)
    allocation = Allocation(1, owner, str(root), (), (), ())
    save(root, allocation)  # Durable exact scope BEFORE daemon side effects.
    project = allocation.project

    def run(*args):
        return subprocess.run(list(args), check=True, capture_output=True, timeout=30).stdout

    identity = (
        run(
            "docker",
            "network",
            "create",
            "--internal",
            "--label",
            "ww.release.sandbox=" + owner,
            "--label",
            "com.docker.compose.project=" + project,
            "--label",
            "com.docker.compose.network=owned",
            project + "_owned",
        )
        .decode()
        .strip()
    )
    try:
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
        if identity is not None:
            observed = json.loads(run("docker", "network", "inspect", identity))[0]
            assert observed["Id"] == identity and observed["Labels"]["ww.release.sandbox"] == owner
            run("docker", "network", "rm", identity)
        shutil.rmtree(root)
