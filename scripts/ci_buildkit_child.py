"""CI-only namespace coordinator. Never invoked by the shipping release agent."""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path


def main() -> int:
    root = Path(sys.argv[1])
    config = json.loads((root / "namespace.json").read_text())
    # Broad descendant signalling is safe ONLY in this newly owned PID namespace.
    if os.getpid() != 1 or os.readlink("/proc/self/ns/pid") == config["parent_pidns"]:
        raise ValueError("private_pid_namespace_required")
    for name in ("user", "mnt", "net"):
        if os.readlink("/proc/self/ns/" + name) == config["parent_" + name]:
            raise ValueError("private_namespace_required")
    stopping = False

    def stop(signum: int, frame: object) -> None:
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    process = subprocess.Popen(
        [
            str(root / "bin/buildkitd"),
            "--root",
            str(root / "buildkit-state"),
            "--addr",
            "unix://" + str(root / "buildkit.sock"),
            "--oci-worker=true",
            "--containerd-worker=false",
            "--oci-worker-snapshotter=native",
            "--oci-worker-binary",
            str(root / "bin/buildkit-runc"),
            "--oci-worker-net=host",
            "--oci-max-parallelism=2",
        ],
        stdin=subprocess.DEVNULL,
    )
    (root / "namespace-ready.json").write_text(
        json.dumps({"pidns": os.readlink("/proc/self/ns/pid"), "nonce": config["nonce"]})
    )
    failed = False
    try:
        while not stopping and not (root / "stop").exists():
            if process.poll() is not None:
                failed = True
                break
            time.sleep(0.1)
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
        # PID1 owns this namespace; no host PID or process group can be targeted.
        os.kill(-1, signal.SIGTERM)
        until = time.monotonic() + 5
        while time.monotonic() < until:
            try:
                child, _ = os.waitpid(-1, os.WNOHANG)
            except ChildProcessError:
                break
            if child == 0:
                time.sleep(0.05)
        os.kill(-1, signal.SIGKILL)
        until = time.monotonic() + 5
        while True:
            try:
                child, _ = os.waitpid(-1, os.WNOHANG)
            except ChildProcessError:
                break
            if time.monotonic() >= until:
                raise ValueError("namespace_children_remain")
            if child == 0:
                time.sleep(0.05)
        # Mapped UID files can only be removed safely while owning this userns.
        state = root / "buildkit-state"
        if state.exists():
            shutil.rmtree(state)
        (root / "namespace-clean.json").write_text(json.dumps({"nonce": config["nonce"]}))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
