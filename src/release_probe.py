"""Private same-CLI inspection entry; no healthy cache or unbudgeted full work."""

from __future__ import annotations

import json
import os
import re
import stat
import sys
from pathlib import Path
from typing import Literal

Stage = Literal["starting", "busy", "managed_probe"]
KEYS = ("WW_RELEASE_MANIFEST", "WW_RELEASE_DIR", "WW_RELEASE_ROLE", "WW_RELEASE_ID")


def negative(stage: Stage, status: int) -> int:
    sys.stdout.write(json.dumps({"ready": False, "stage": stage}) + "\n")
    sys.stdout.flush()
    return status


def legacy() -> int:
    import asyncio

    from src.services.release_probe import main as operation

    return asyncio.run(operation())


def inspect_result() -> tuple[int, dict[str, object]]:
    import asyncio

    from src.services.release_probe import inspect_result as operation

    return asyncio.run(operation())


def directory() -> Path:
    values = tuple(os.environ.get(key) for key in KEYS)
    if all(values):
        manifest, root, role, release = values
        if (
            role not in ("bot", "worker", "scheduler")
            or release is None
            or re.fullmatch(r"sha256:[0-9a-f]{64}", release) is None
            or manifest is None
            or root is None
        ):
            raise ValueError("managed_configuration")
        manifest_path, path = Path(manifest), Path(root)
    else:
        # Preserve Settings/dotenv resolution, but still use the SAME fd gate.
        from src.config.settings import get_settings

        settings = get_settings()
        if settings.ww_release_manifest is None or settings.ww_release_dir is None:
            raise ValueError("unmanaged")
        manifest_path, path = settings.ww_release_manifest, settings.ww_release_dir
    if not stat.S_ISREG(manifest_path.lstat().st_mode):
        raise ValueError("managed_configuration")
    return path.absolute()


def private_parent(info: os.stat_result) -> None:
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("probe_parent")


def private_file(info: os.stat_result) -> None:
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_nlink != 1
        or info.st_uid != os.getuid()
        or stat.S_IMODE(info.st_mode) != 0o600
    ):
        raise ValueError("probe_lock")


def parent_binding(path: Path, parent: int) -> None:
    current, opened = path.lstat(), os.fstat(parent)
    private_parent(current)
    private_parent(opened)
    if (current.st_dev, current.st_ino) != (opened.st_dev, opened.st_ino):
        raise ValueError("probe_parent_replaced")


def binding(path: Path, parent: int, lock: int) -> None:
    parent_binding(path, parent)
    current = os.stat(".probe.lock", dir_fd=parent, follow_symlinks=False)
    opened = os.fstat(lock)
    private_file(current)
    private_file(opened)
    if (current.st_dev, current.st_ino) != (opened.st_dev, opened.st_ino):
        raise ValueError("probe_lock_replaced")
    if os.get_inheritable(parent) or os.get_inheritable(lock):
        raise ValueError("probe_fd_inherited")


def main() -> int:
    if sys.argv[1:] not in ([], ["inspect"]):
        return legacy()  # schema/reset/dump unchanged; no marker/flock dependency.
    parent = lock = None
    try:
        path = directory()
        parent = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        os.set_inheritable(parent, False)
        parent_binding(path, parent)
        try:
            marker = os.stat("ready.json", dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            parent_binding(path, parent)
            return negative("starting", 1)
        private_file(marker)
        import fcntl  # Native managed runtime is Linux, control remains portable.

        lock = os.open(".probe.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600, dir_fd=parent)
        os.set_inheritable(lock, False)
        binding(path, parent, lock)
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            binding(path, parent, lock)
            return negative("busy", 1)
        binding(path, parent, lock)
        from scripts.release_lib.contracts import ProbeNegative, ProbeSnapshot

        status, packet = inspect_result()
        binding(path, parent, lock)  # No positive bytes before the post-observation inode check.
        if status == 0:
            packet = ProbeSnapshot.read(packet).data()
        else:
            rejection = ProbeNegative.read(packet)
            if status not in (1, 2) or rejection.stage != "managed_probe":
                raise ValueError("probe_protocol")
        sys.stdout.write(json.dumps(packet) + "\n")
        sys.stdout.flush()
        return status
    except Exception:
        return negative("managed_probe", 2)  # No exception/SQL/env text; unknown is fatal.
    finally:
        for fd in (lock, parent):
            if fd is not None:
                os.close(fd)


if __name__ == "__main__":
    raise SystemExit(main())
