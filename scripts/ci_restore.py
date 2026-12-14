#!/usr/bin/env python3
"""Bounded CI-only controller; no production profile, credentials or adoption."""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.ci_release import cancellation_signals, work_budget
from scripts.ci_release_ownership import close, descendants, stop
from scripts.release_lib.contracts import require, unique
from scripts.release_lib.drill_fixture import FixtureNetwork, SourceFixture, case_job, role_run
from scripts.release_lib.drill_postgres import OwnedPostgres, Resource
from scripts.release_lib.drill_state import DrillStore
from scripts.release_lib.state import Child, process_identity, secure_dir
from src.services.restore_control import private_file
from src.services.restore_process import environment


async def reconcile(root: Path, job: str) -> bool:
    complete = await _reconcile_root(root, job)
    for case in ("empty", "populated"):
        path = root / case
        if not path.exists() and not path.is_symlink():
            continue
        st = path.lstat()
        require(
            stat.S_ISDIR(st.st_mode)
            and not path.is_symlink()
            and st.st_uid == os.getuid()
            and st.st_mode & 0o077 == 0,
            "restore_ci_case_root",
        )
        complete = await _reconcile_root(path, case_job(job, case)) and complete
    return complete


async def _reconcile_root(root: Path, job: str) -> bool:
    """Only exact durable allocation records; unknown/lost CID is retained."""
    complete = True
    allocations = [
        (root / "target", "target", OwnedPostgres),
        (root / "source", "source", SourceFixture),
    ]
    agent = root / "agent"
    if agent.exists() or agent.is_symlink():
        # A single predetermined native execution run; no directory discovery,
        # arbitrary journal adoption or replacement of a missing resource ID.
        store = DrillStore(agent)
        run = role_run(job, "target")
        path = store.path(run)
        if path.exists() or path.is_symlink():
            value = store.read(run)
            require(value.run == run, "restore_ci_foreign_allocation")
            allocations.insert(0, (path, "target", OwnedPostgres))
    for folder, role, cls in allocations:
        if folder.exists() or folder.is_symlink():
            st = folder.lstat()
            require(
                stat.S_ISDIR(st.st_mode)
                and not folder.is_symlink()
                and st.st_uid == os.getuid()
                and st.st_mode & 0o077 == 0,
                "restore_ci_role_root",
            )
        expected = role_run(job, role)
        record = folder / "resource.json"
        network = folder / "network.json"
        has_resource = record.exists() or record.is_symlink()
        has_network = network.exists() or network.is_symlink()
        if not has_resource and not has_network:
            children = folder / "children"
            if children.exists() or children.is_symlink():
                st = children.lstat()
                require(
                    stat.S_ISDIR(st.st_mode)
                    and not children.is_symlink()
                    and st.st_uid == os.getuid()
                    and st.st_mode & 0o077 == 0,
                    "restore_ci_children",
                )
                for path in children.iterdir():
                    value = Child.read(
                        json.loads(private_file(path, 65536), object_pairs_hook=unique)
                    )
                    if value.rc is None or process_identity(value.pid) == value.start:
                        complete = False  # Even pre-allocation child UNKNOWN is retained.
            continue
        # No discovery by name/label/time, no replacement of missing IDs.
        resource = (
            Resource.read(json.loads(private_file(record, 65536), object_pairs_hook=unique))
            if has_resource
            else None
        )
        net = (
            FixtureNetwork.read(json.loads(private_file(network, 65536), object_pairs_hook=unique))
            if has_network
            else None
        )
        require(
            (resource is None or resource.run == expected)
            and (net is None or net.owner == expected),
            "restore_ci_foreign_allocation",
        )
        run = resource.run if resource is not None else net.owner
        owner = cls(folder, run, time.monotonic() + 60, existing=True)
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
    job = uuid.uuid4().hex
    env.update(WW_RESTORE_NATIVE="1", WW_RESTORE_TEST_ROOT=str(root), WW_RESTORE_JOB_UUID=job)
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
                        "tests/unit/test_backup_postgres_task.py",
                        "tests/unit/test_restore_native_source_tools.py",
                        "tests/unit/test_restore_control.py",
                        "tests/unit/test_restore_image.py",
                        "tests/unit/test_restore_postgres.py",
                        "tests/unit/test_restore_target_inspection.py",
                        "tests/unit/test_restore_inspection_diagnostics.py",
                        "tests/unit/test_restore_snapshot_ownership.py",
                        "tests/unit/test_restore_readback.py",
                        "tests/unit/test_restore_state.py",
                        "tests/unit/test_restore_transfer.py",
                        "tests/unit/test_restore_ci_ownership.py",
                        "tests/unit/test_restore_redis_fixture.py",
                        "tests/unit/test_restore_execution.py",
                        "tests/unit/test_restore_authorization.py",
                        "tests/unit/test_restore_rpc.py",
                        "tests/unit/test_restore_receipt_coherence.py",
                        "tests/unit/test_restore_dispatch.py",
                        "tests/unit/test_restore_arq_registration.py",
                        "tests/unit/test_restore_reporting.py",
                        "tests/unit/test_restore_alerts.py",
                        "tests/unit/test_restore_retention.py",
                        "tests/unit/test_restore_runtime_inventory.py",
                        "tests/release/entry_signals.py",
                        "tests/restore",
                        "tests/unit/test_restore_schema_reference.py",
                        "tests/unit/test_restore_pg16_forms.py",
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
                    clean = asyncio.run(reconcile(root, job))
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
