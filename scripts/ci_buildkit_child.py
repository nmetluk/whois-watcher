"""CI-only namespace coordinator. Never invoked by the shipping release agent."""

from __future__ import annotations

import ctypes
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path


def main() -> int:
    root = Path(sys.argv[1])
    config = json.loads((root / "namespace.json").read_text())
    # RootlessKit itself is PID1 and forks the coordinator (upstream createCmd).
    # Prove this is that private namespace, not host procfs, before any signalling.
    if (
        os.getpid() <= 1
        or os.getppid() != 1
        or os.readlink("/proc/self/ns/pid") == config["parent_pidns"]
        or os.readlink("/proc/1/ns/pid") != os.readlink("/proc/self/ns/pid")
        or hashlib.sha256(Path("/proc/1/exe").read_bytes()).hexdigest() != config["kit_hash"]
    ):
        raise ValueError("private_pid_namespace_required")
    for name in ("user", "mnt", "net"):
        if os.readlink("/proc/self/ns/" + name) == config["parent_" + name]:
            raise ValueError("private_namespace_required")
    # Adopt/reap ONLY our descendants; RootlessKit remains the namespace PID1.
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(36, 1, 0, 0, 0) != 0:  # Linux PR_SET_CHILD_SUBREAPER
        raise OSError(ctypes.get_errno(), "subreaper")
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
        # The verified private PID namespace scopes signals; PID1 and self are excluded.
        with suppress(ProcessLookupError):
            os.kill(-1, signal.SIGTERM)
        until = time.monotonic() + 5
        while time.monotonic() < until:
            try:
                child, _ = os.waitpid(-1, os.WNOHANG)
            except ChildProcessError:
                break
            if child == 0:
                time.sleep(0.05)
        with suppress(ProcessLookupError):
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
