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
from scripts.release_lib.sandbox_registry import Allocation, network_intents, reconcile, save

pytestmark = pytest.mark.skipif(
    os.getenv("WW_RELEASE_NATIVE") != "1", reason="owned release-contract Linux job only"
)


def test_guardian_after_controller_cancel_removes_only_exact_allocation():
    owner = os.environ["WW_RELEASE_JOB_UUID"]
    root = Path(os.environ["WW_RELEASE_TARGET_ROOT"]) / ("sandbox-" + owner)
    root.mkdir(mode=0o700)
    allocation = Allocation(1, owner, str(root), (), (), (), network_intents(owner), None)
    save(root, allocation)  # Durable exact scope BEFORE daemon side effects.
    project = allocation.project

    def run(*args):
        return subprocess.run(list(args), check=True, capture_output=True, timeout=30).stdout

    # Controller exits by signal with no cleanup/finally; journal survives it.
    source = """
import dataclasses,subprocess,sys
from pathlib import Path
from scripts.release_lib.contracts import load_json
from scripts.release_lib.sandbox_registry import Allocation,save
root=Path(sys.argv[1])
value=Allocation.read(load_json(root/'allocation.json'))
for i,n in enumerate(value.networks):
    args=['docker','network','create','--driver','bridge']
    if n.internal: args.append('--internal')
    for key,v in [('ww.release.sandbox',value.owner),('com.docker.compose.project',value.project),('com.docker.compose.network',n.kind)]:
        args+=['--label',key+'='+v]
    identity=subprocess.check_output([*args,n.name],timeout=30).decode().strip()
    networks=list(value.networks)
    networks[i]=dataclasses.replace(n,identity=identity)
    value=dataclasses.replace(value,networks=tuple(networks))
    save(root,value)
print('confirmed',flush=True)
sys.stdin.buffer.read(1)
"""
    environment = {
        key: value
        for key, value in os.environ.items()
        if key in ("PATH", "DOCKER_HOST", "DOCKER_CONFIG", "RUNNER_TRACKING_ID")
    }
    controller = subprocess.Popen(
        [sys.executable, "-c", source, str(root)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=environment,
    )
    fd = os.pidfd_open(controller.pid)
    identities = []
    try:
        assert select.select([controller.stdout], [], [], 45)[0]
        assert controller.stdout.readline(128).decode().strip() == "confirmed"
        from scripts.release_lib.contracts import load_json

        confirmed = Allocation.read(load_json(root / "allocation.json"))
        identities = [n.identity for n in confirmed.networks]
        assert all(re.fullmatch(r"[0-9a-f]{64}", i) for i in identities)
        signal.pidfd_send_signal(fd, signal.SIGTERM)
        assert controller.wait(timeout=5) == -signal.SIGTERM
        for network in confirmed.networks:
            observed = json.loads(run("docker", "network", "inspect", network.identity))[0]
            assert network.matches(observed, project)
        with pytest.raises(ReleaseError, match="sandbox_registry_binding"):
            reconcile(root, "0" * 32)
        for identity in identities:
            assert json.loads(run("docker", "network", "inspect", identity))[0]["Id"] == identity
        reconcile(root, owner)
        for identity in identities:
            result = subprocess.run(
                ["docker", "network", "inspect", identity], capture_output=True, timeout=30
            )
            assert result.returncode != 0 and b"not found" in result.stderr.lower()
        identities = []
        reconcile(root, owner)  # Absent exact IDs never trigger name replacement lookup.
    finally:
        if controller.poll() is None:
            signal.pidfd_send_signal(fd, signal.SIGTERM)
            controller.wait(timeout=5)
        os.close(fd)
        controller.stdin.close()
        controller.stdout.close()
        controller.stderr.close()
        if identities:
            reconcile(root, owner)
        shutil.rmtree(root)
