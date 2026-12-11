"""Managed-only lifecycle evidence, independent of application/public auth routes."""

from __future__ import annotations

import asyncio
import importlib
import os
import uuid
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.config.settings import Settings

BOOT_NONCE = uuid.uuid4().hex
Role = Literal["bot", "worker", "scheduler"]


class Marker(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    role: Role
    pid: int = Field(gt=0)
    start: str
    nonce: str = Field(pattern=r"^[0-9a-f]{32}$")
    source: str = Field(pattern=r"^[0-9a-f]{40}$")
    payload: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    release: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    health_key: str | None


def start_identity(pid: int) -> str:
    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    return Path("/proc/sys/kernel/random/boot_id").read_text().strip() + ":" + fields[19]


def worker_health_key(settings: Settings) -> str | None:
    if settings.ww_release_manifest is None:
        return None
    if settings.ww_release_role == "bot":
        return None
    if settings.ww_release_role not in ("worker", "scheduler") or not settings.ww_release_id:
        raise ValueError("managed_role")
    return f"ww:release:{settings.ww_release_id}:{settings.ww_release_role}:{BOOT_NONCE}"


async def validate(settings: Settings, role: Role) -> None:
    if settings.ww_release_manifest is None:
        return
    if settings.ww_release_role != role or settings.ww_release_dir is None:
        raise ValueError("managed_role")

    def check() -> None:
        from scripts.release_lib.contracts import Manifest, load_json

        path = settings.ww_release_manifest
        if path is None:
            raise ValueError("managed_manifest")
        manifest = Manifest.read(load_json(path))
        build = importlib.import_module("src._build_info")
        if (
            manifest.payload.source != build.GIT_COMMIT
            or manifest.payload.identity != build.RELEASE_PAYLOAD
            or manifest.runtime_identity.adapter != build.RELEASE_RUNTIME_ADAPTER
            or settings.ww_release_id != manifest.release
        ):
            raise ValueError("managed_identity")

    await asyncio.to_thread(check)


async def start(settings: Settings, role: Role) -> Marker | None:
    await validate(settings, role)
    if settings.ww_release_manifest is None:
        return None

    def write() -> Marker:
        from scripts.release_lib.contracts import Manifest, load_json

        path = settings.ww_release_manifest
        if path is None:
            raise ValueError("managed_manifest")
        manifest = Manifest.read(load_json(path))
        directory = settings.ww_release_dir
        if directory is None or directory.is_symlink() or not directory.is_dir():
            raise ValueError("managed_directory")
        marker = Marker(
            role=role,
            pid=os.getpid(),
            start=start_identity(os.getpid()),
            nonce=BOOT_NONCE,
            source=manifest.payload.source,
            payload=manifest.payload.identity,
            release=manifest.release,
            health_key=None if role == "bot" else worker_health_key(settings),
        )
        path = directory / "ready.json"
        temporary = directory / ("." + BOOT_NONCE)
        with temporary.open("x", encoding="utf-8") as output:
            output.write(marker.model_dump_json())
            output.flush()
            os.fsync(output.fileno())
        temporary.chmod(0o600)
        os.replace(temporary, path)
        return marker

    return await asyncio.to_thread(write)


async def stop(settings: Settings) -> None:
    if settings.ww_release_manifest is None or settings.ww_release_dir is None:
        return
    path = settings.ww_release_dir / "ready.json"

    def remove_owned() -> None:
        if not path.exists():
            return
        marker = Marker.model_validate_json(path.read_bytes())
        if marker.nonce == BOOT_NONCE and marker.pid == os.getpid():
            path.unlink()

    await asyncio.to_thread(remove_owned)
