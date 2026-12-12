#!/usr/bin/env python3
"""Bounded CI-only controller; no production profile, credentials or adoption."""

from __future__ import annotations

import asyncio
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.ci_release import cancellation_signals, work_budget
from scripts.ci_release_ownership import close, descendants, stop
from scripts.release_lib.contracts import load_json, require
from scripts.release_lib.drill_fixture import FixtureNetwork, SourceFixture
from scripts.release_lib.drill_postgres import OwnedPostgres, Resource
from scripts.release_lib.state import secure_dir
from src.services.restore_process import environment


async def reconcile(root: Path) -> bool:
    """Only exact durable allocation records; unknown/lost CID is retained."""
    complete = True
    for role, cls in (("target", OwnedPostgres), ("source", SourceFixture)):
        folder = root / role
        record = folder / "resource.json"
        network = folder / "network.json"
        if not record.exists() and not network.exists():
            continue
        # No discovery by name/label/time, no replacement of missing IDs.
        resource = Resource.read(load_json(record)) if record.exists() else None
        net = FixtureNetwork.read(load_json(network)) if network.exists() else None
        run = resource.run if resource is not None else net.owner
        owner = cls(folder, run, time.monotonic() + 60)
        owner.resource = resource
        if isinstance(owner, SourceFixture):
            owner.network = net
        complete = await owner.cleanup(reviewed=True) and complete
    return complete


def main() -> int:
    require(sys.platform == "linux", "restore_ci_linux_only")
    root = Path(tempfile.mkdtemp(prefix="ww-restore-ci-"))
    secure_dir(root)
    env = environment()
    for key in ("HOME", "DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_CONFIG", "XDG_RUNTIME_DIR"):
        if key in os.environ:
            env[key] = os.environ[key]
    env.update(WW_RESTORE_NATIVE="1", WW_RESTORE_TEST_ROOT=str(root))
    tracked = []
    child = None
    fd = None
    clean = False
    try:
        with cancellation_signals() as cancellation, work_budget(25 * 60) as timer:
            try:
                child = subprocess.Popen(
                    [
                        sys.executable,
                        "-u",
                        "-m",
                        "pytest",
                        "tests/unit/test_restore_process.py",
                        "tests/unit/test_restore_io.py",
                        "tests/unit/test_restore_control.py",
                        "tests/unit/test_restore_image.py",
                        "tests/unit/test_restore_postgres.py",
                        "tests/unit/test_restore_target_inspection.py",
                        "tests/release/entry_signals.py",
                        "tests/restore",
                        "--capture=tee-sys",
                        "-v",
                        "-x",
                        "-rP",
                        "--basetemp",
                        str(root / "pytest"),
                    ],
                    env=env,
                    start_new_session=True,
                )
                fd = os.pidfd_open(child.pid)
                return child.wait()
            except BaseException:
                cancellation.cleaning = True
                if child is not None and child.poll() is None:
                    tracked = descendants(child.pid)
                    if fd is not None:
                        signal.pidfd_send_signal(fd, signal.SIGTERM)
                    try:
                        child.wait(timeout=30)
                    except subprocess.TimeoutExpired:
                        if fd is not None:
                            signal.pidfd_send_signal(fd, signal.SIGKILL)
                        child.wait(timeout=5)
                raise
            finally:
                cancellation.cleaning = True
                timer.cancel()
                print("Restore owned cleanup started:", datetime.now(UTC).isoformat(), flush=True)
                try:
                    stop(tracked)
                    clean = asyncio.run(reconcile(root))
                    require(clean, "restore_ci_cleanup_unknown")
                finally:
                    close(tracked)
                    if fd is not None:
                        os.close(fd)
                    print(
                        "Restore cleanup outcome:",
                        "CONFIRMED" if clean else "UNKNOWN",
                        datetime.now(UTC).isoformat(),
                        flush=True,
                    )
    finally:
        if clean:
            shutil.rmtree(root)
        else:
            # Keep durable records; never turn unknown ownership into guessed repair.
            print("Restore evidence retained:", str(root), flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
