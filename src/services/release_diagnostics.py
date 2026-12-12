"""Managed-only lifecycle evidence, independent of application/public auth routes."""

from __future__ import annotations

import asyncio
import importlib
import logging
import os
import uuid
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field

from src.config.settings import Settings
from src.services.release_probe_work import Work, to_thread

if TYPE_CHECKING:
    from src.services.release_probe_server import ProbeServer

logger = logging.getLogger(__name__)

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

    await to_thread(check)


def create(settings: Settings, role: Role) -> ManagedDiagnostics | None:
    if settings.ww_release_manifest is None:
        return None
    if settings.ww_release_role != role or settings.ww_release_dir is None:
        raise ValueError("managed_role")
    return ManagedDiagnostics(settings, role)


async def stop(handle: ManagedDiagnostics | None) -> None:
    if handle is not None:
        await handle.stop()


class ManagedDiagnostics:
    """Stored by the real owner BEFORE the first startup await/effect."""

    def __init__(self, settings: Settings, role: Role) -> None:
        self.settings, self.role = settings, role
        self.marker: Marker | None = None
        self.marker_inode: tuple[int, int] | None = None
        self.temporary_inode: tuple[int, int] | None = None
        self.server: ProbeServer | None = None
        self.startup: Work[None] | None = None
        self.closing: Work[None] | None = None
        self.closed = False

    def build(self) -> Marker:
        from scripts.release_lib.contracts import Manifest, load_json

        path = self.settings.ww_release_manifest
        if path is None:
            raise ValueError("managed_manifest")
        manifest = Manifest.read(load_json(path))
        return Marker(
            role=self.role,
            pid=os.getpid(),
            start=start_identity(os.getpid()),
            nonce=BOOT_NONCE,
            source=manifest.payload.source,
            payload=manifest.payload.identity,
            release=manifest.release,
            health_key=None if self.role == "bot" else worker_health_key(self.settings),
        )

    def publish(self) -> None:
        # Atomic no-replacement publication: neither overwrite a foreign ready
        # entry nor expose partial JSON/hardlink-count2 to a concurrent inspector.
        import ctypes

        from src.release_ipc import Context, private_file, require

        assert self.marker is not None and self.settings.ww_release_dir is not None
        context = Context(self.settings.ww_release_dir)
        temporary = "." + BOOT_NONCE
        try:
            fd = os.open(
                temporary,
                os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW,
                0o600,
                dir_fd=context.parent,
            )
            with os.fdopen(fd, "wb") as output:
                value = os.fstat(output.fileno())
                self.temporary_inode = value.st_dev, value.st_ino
                os.fchmod(output.fileno(), 0o600)  # Only this newly created exclusive FD.
                private_file(os.fstat(output.fileno()))
                output.write(self.marker.model_dump_json().encode())
                output.flush()
                os.fsync(output.fileno())
            context.check()
            current = os.stat(temporary, dir_fd=context.parent, follow_symlinks=False)
            require((current.st_dev, current.st_ino) == self.temporary_inode)
            private_file(current)
            assert self.server is not None and self.temporary_inode is not None
            self.server.expect_publication(self.temporary_inode)
            library = ctypes.CDLL(None, use_errno=True)
            rename = library.renameat2
            rename.argtypes = [
                ctypes.c_int,
                ctypes.c_char_p,
                ctypes.c_int,
                ctypes.c_char_p,
                ctypes.c_uint,
            ]
            rename.restype = ctypes.c_int
            if rename(context.parent, os.fsencode(temporary), context.parent, b"ready.json", 1):
                raise OSError(ctypes.get_errno(), "managed_publication")
            self.marker_inode = self.temporary_inode
            self.temporary_inode = None
            os.fsync(context.parent)
            context.check()
        finally:
            context.close()

    def remove_owned(self) -> None:
        from src.release_ipc import Context, private_file, require

        if self.marker_inode is None and self.temporary_inode is None:
            return  # Failed before any publication/temp effect; no foreign entry lookup.
        assert self.settings.ww_release_dir is not None
        context = Context(self.settings.ww_release_dir)
        try:
            for name, inode in (
                ("ready.json", self.marker_inode),
                ("." + BOOT_NONCE, self.temporary_inode),
            ):
                if inode is None:
                    continue
                try:
                    current = os.stat(name, dir_fd=context.parent, follow_symlinks=False)
                except FileNotFoundError:
                    continue  # Known captured entry absent; never look up replacement.
                private_file(current)
                require((current.st_dev, current.st_ino) == inode)
                if name == "ready.json":
                    assert self.marker is not None
                    require(context.marker().data() == self.marker.model_dump())
                context.check()
                os.unlink(name, dir_fd=context.parent)
        finally:
            context.close()

    async def _start(self) -> None:
        from src.release_ipc import Identity
        from src.services.release_probe_server import ProbeServer

        await validate(self.settings, self.role)
        self.marker = await to_thread(self.build)
        assert self.settings.ww_release_dir is not None
        self.server = ProbeServer(
            self.settings.ww_release_dir, Identity.read(self.marker.model_dump()), self.settings
        )
        await self.server.bind()
        await to_thread(self.publish)  # Actual atomic marker is the publication gate.

    async def start(self) -> None:
        if self.startup is not None:
            raise ValueError("managed_already_started")
        self.startup = Work(self._start)
        try:
            await asyncio.shield(self.startup.task)
        except BaseException as error:
            self.startup.cancel()
            try:
                await self.stop()
            except BaseException:
                logger.warning("managed_probe_start_cleanup_unknown")
                if isinstance(error, asyncio.CancelledError):
                    raise error from None
                raise
            raise

    async def _stop(self) -> None:
        if self.startup is not None:
            self.startup.cancel()
            await self.startup.join()  # Including actual late publication thread.
        try:
            await to_thread(self.remove_owned)
        except Exception:
            if self.server is not None:
                await self.server.stop()
            raise  # Retain foreign marker/report UNKNOWN even if own socket joined.
        if self.server is not None:
            await self.server.stop()
        self.closed = True

    async def stop(self) -> None:
        if self.server is not None:
            self.server.quiesce()
        if self.closing is None:
            self.closing = Work(self._stop)
        try:
            await asyncio.shield(self.closing.task)
            await self.closing.join()
        except BaseException:
            logger.warning("managed_probe_shutdown_unknown")
            raise  # Owner must not dispose borrowed resources after an unknown join.
