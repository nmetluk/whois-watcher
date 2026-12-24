"""Private same-CLI inspection entry; no healthy cache or unbudgeted full work."""

from __future__ import annotations

import json
import os
import re
import stat
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from scripts.release_lib.probe_observation import Boundary, emit
from src.release_ipc import (
    WINDOW_NS,
    Context,
    Identity,
    Stage,
    inspect_client,
    private_file,
    remaining,
)

KEYS = ("WW_RELEASE_MANIFEST", "WW_RELEASE_DIR", "WW_RELEASE_ROLE", "WW_RELEASE_ID")


def negative(stage: Stage, status: int) -> int:
    sys.stdout.write(json.dumps({"ready": False, "stage": stage}) + "\n")
    sys.stdout.flush()
    return status


def legacy() -> int:
    import asyncio

    from src.services.release_probe import main as operation

    return asyncio.run(operation())


def inspect_result(
    context: Context, identity: Identity, deadline_ns: int
) -> tuple[int, dict[str, object]]:
    return inspect_client(context, identity, deadline_ns)


@dataclass(frozen=True)
class Configuration:
    path: Path
    role: str
    release: str


def configuration() -> Configuration:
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
        role, release = settings.ww_release_role, settings.ww_release_id
    if not stat.S_ISREG(manifest_path.lstat().st_mode):
        raise ValueError("managed_configuration")
    if role not in ("bot", "worker", "scheduler") or release is None:
        raise ValueError("managed_configuration")
    return Configuration(path.absolute(), role, release)


def main() -> int:
    if sys.argv[1:] not in ([], ["inspect"]):
        return legacy()  # schema/reset/dump unchanged, never socket RPC methods.
    deadline_ns = time.monotonic_ns() + WINDOW_NS
    context = None
    boundary: Boundary = "configuration"
    try:
        active = configuration()
        boundary = "context"
        context = Context(active.path)
        boundary = "marker"
        try:
            marker = os.stat("ready.json", dir_fd=context.parent, follow_symlinks=False)
        except FileNotFoundError:
            context.check()
            remaining(deadline_ns)
            return negative("starting", 1)
        private_file(marker)
        boundary = "lock"
        if not context.acquire():
            remaining(deadline_ns)
            return negative("busy", 1)
        context.release()  # Authoritative FULL lock is acquired/owned by resident server.
        boundary = "identity"
        identity = context.marker()
        if identity.role != active.role or identity.release != active.release:
            raise ValueError("managed_identity")
        boundary = "ipc"
        status, packet = inspect_result(context, identity, deadline_ns)
        boundary = "recheck"
        context.check()
        if context.marker() != identity:
            raise ValueError("probe_marker_changed")
        data = json.dumps(packet) + "\n"
        boundary = "output"
        remaining(deadline_ns)  # No late positive, including configuration/codec cost.
        sys.stdout.write(data)
        sys.stdout.flush()
        if status in (1, 2) and packet.get("stage") == "managed_probe":
            emit("cli", "resident_reply", status)
        return status
    except Exception as error:
        if boundary == "ipc" and context is not None and context.probe_step is not None:
            boundary = context.probe_step
        emit("cli", boundary, 2, error)
        return negative("managed_probe", 2)
    finally:
        if context is not None:
            context.close()


if __name__ == "__main__":
    raise SystemExit(main())
