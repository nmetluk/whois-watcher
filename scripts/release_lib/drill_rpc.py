"""Fixed private restore endpoint. No caller path/DSN/command or restore replay."""

from __future__ import annotations

import asyncio
import dataclasses
import hashlib
import json
import os
import signal
import stat
import struct
import threading
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

from scripts.release_lib.contracts import canonical, digest, require, timestamp, unique
from scripts.release_lib.drill_execution import DrillExecution, read_pin, termination
from scripts.release_lib.drill_postgres import OwnedPostgres, Resource
from scripts.release_lib.drill_state import DrillStore
from scripts.release_lib.drill_transfer import FdReader, discard, emit
from scripts.release_lib.state import Store, process_identity
from scripts.release_lib.transport import agent_hash
from src.services.restore_control import (
    COMMAND,
    AgentAttempt,
    AgentProfile,
    AgentResponse,
    AgentSuccess,
    DrillRequest,
    frame,
    private_file,
    read_frame,
)
from src.services.restore_io import owned_task, owned_thread
from src.services.restore_process import confirmed_exit
from src.services.restore_schema import reference

ROOT = Path(__file__).resolve().parents[2]


@asynccontextmanager
async def guarded(store: Store | DrillStore) -> AsyncIterator[None]:
    """Transfer actual fd ownership inside the joined enter, even if cancelled."""
    guard, entered = store.exclusive(), False

    def enter() -> None:
        nonlocal entered
        guard.__enter__()
        entered = True

    try:
        await owned_thread(enter)
        yield
    finally:
        if entered:
            await owned_thread(guard.__exit__, None, None, None)


def admit_profile(path: Path) -> AgentProfile:
    parent = path.parent.lstat()
    require(
        path.is_absolute()
        and stat.S_ISDIR(parent.st_mode)
        and not path.parent.is_symlink()
        and parent.st_uid == os.getuid()
        and parent.st_mode & 0o077 == 0,
        "profile_directory",
    )
    profile = AgentProfile.read(json.loads(private_file(path, 65536), object_pairs_hook=unique))
    target = profile.target
    require(Path(target.agent).resolve() == ROOT / "scripts/release_agent.py", "agent_path")
    require(agent_hash(ROOT) == target.agent_hash, "agent_hash")
    require((ROOT / "CONTROL_SOURCE").read_text().strip() == target.agent_source, "agent_source")
    require(
        Path(target.state).is_dir()
        and (Path(target.state) / "runs").is_dir()
        and (Path(target.state) / "current.json").is_file(),
        "unmanaged_target",
    )
    require(os.environ.get("SSH_ORIGINAL_COMMAND", COMMAND) == COMMAND, "forced_command")
    return profile


def managed_source(profile: AgentProfile, request: DrillRequest) -> None:
    """Only a short stable049 read, released before auth/network/restore work."""
    require(request.archive is not None, "drill_archive")
    archive, target = request.archive, profile.target
    require(request.bounds is not None, "drill_bounds_required")
    bounds = request.bounds
    now = datetime.now(UTC)
    if request.ack == "automatic":
        expected = hashlib.sha256(
            (profile.identity + now.date().isoformat()).encode("ascii")
        ).hexdigest()[:32]
        require(request.run == expected, "automatic_run_day")
    store = Store(Path(target.state))
    with store.exclusive():
        current = store.current()
        require(
            current.target == target.id and current.active_run is None and not current.tainted,
            "source_transition",
        )
        manifest = store.manifest(current.release)
        require(
            manifest.toolchain.platform == "linux/amd64"
            and archive.producer.target == target.id
            and archive.producer.release == current.release
            and archive.producer.source == manifest.payload.source
            and archive.producer.runtime_adapter == manifest.runtime_identity.adapter
            and archive.producer.runtime_id == manifest.runtime_identity.id
            and archive.database.cluster == profile.source_cluster
            and archive.database.database == profile.source_database,
            "source_identity",
        )
        observed = timestamp(archive.snapshot_at)
        require(
            now - timedelta(seconds=bounds.source_max_age_seconds)
            <= observed
            <= now + timedelta(seconds=bounds.clock_skew_seconds),
            "source_age",
        )


def status(profile: AgentProfile, request: DrillRequest) -> AgentResponse:
    root = Path(profile.target.state) / "restore-drill-v1"
    store = DrillStore(root) if root.exists() or root.is_symlink() else None
    attempt, latest = None, None
    if store is not None:
        value = store.last_attempt() if request.run == "latest" else None
        if request.run != "latest":
            path = store.path(request.run)
            if path.exists() or path.is_symlink():
                value = store.read(request.run)
        if value is not None:
            require(value.profile == profile.identity, "drill_profile_changed")
            observed = store.status(value.run)
            attempt = AgentAttempt(
                value.run,
                value.sequence,
                observed["state"],
                observed["error"],
                value.started_at,
                value.finished_at,
                value.receipt,
                observed["verifiedAt"],
            )
        success = store.latest()
        if success is not None:
            receipt = store.receipt(success.run)
            require(
                receipt.state == "VERIFIED"
                and digest(canonical(receipt.data())) == success.receipt
                and receipt.verified_at == success.verified_at,
                "latest_receipt",
            )
            require(receipt.profile == profile.identity, "drill_profile_changed")
            latest = AgentSuccess(
                success.run, receipt.target, receipt.profile, success.receipt, success.verified_at
            )
    result = AgentResponse(
        1,
        "restore_response_v1",
        request.operation,
        profile.target.id,
        profile.identity,
        request.run,
        profile.target.agent_source,
        profile.target.agent_hash,
        datetime.now(UTC).isoformat(),
        attempt,
        latest,
    )
    result.validate()
    return result


def drain_duplicate(reader: FdReader, request: DrillRequest) -> None:
    """An acknowledged run is status-only; consume bounded input without a spool."""
    archive = request.archive
    require(archive is not None, "drill_archive")
    require(struct.unpack("!I", reader.exact(4))[0] == 32, "drill_key_length")
    reader.exact(32)
    require(struct.unpack("!Q", reader.exact(8))[0] == archive.size, "drill_archive_length")
    remaining, value = archive.size, hashlib.sha256()
    while remaining:
        chunk = reader.read(min(remaining, 65536))
        require(bool(chunk), "drill_archive_truncated")
        remaining -= len(chunk)
        value.update(chunk)
    reader.eof()
    require("sha256:" + value.hexdigest() == archive.sha256, "drill_archive_hash")


async def retire(store: DrillStore, request: DrillRequest, deadline: float) -> None:
    value = await owned_thread(store.read, request.run)
    require(value.profile == request.profile, "drill_profile_changed")
    if value.state in ("VERIFIED", "FAILED", "CANCELLED", "RETIRED"):
        return
    require(
        confirmed_exit(value.owner_pid, value.owner_start, process_identity(value.owner_pid)),
        "drill_owner_alive",
    )
    root = store.path(value.run)
    resource = Resource.read(
        json.loads(
            await owned_thread(private_file, root / "resource.json", 65536),
            object_pairs_hook=unique,
        )
    )
    require(
        resource.run == value.run
        and resource.cid is not None
        and (value.resource is None or value.resource == resource),
        "drill_retire_unknown_identity",
    )
    owner = await owned_thread(OwnedPostgres, root, value.run, deadline, existing=True)
    owner.resource = resource
    require(await owner.cleanup(reviewed=True), "cleanup_unknown")
    proof = await owned_thread(termination, root, reviewed=True)
    pin = await owned_thread(read_pin, root)
    if pin is not None:
        await owned_thread(discard, root, pin, completed=False)
    # The exact acknowledged resource is retained in the journal before the
    # retirement receipt; a lost create acknowledgement never reaches this path.
    value = await owned_thread(
        store.advance, value, "UNKNOWN", resource=resource, error=value.error or "owner_lost"
    )
    value = await owned_thread(store.finish, value, owner.resource, proof, "RETIRED", value.error)
    await owned_thread(store.compact, value)


async def operate(
    profile: AgentProfile, request: DrillRequest, reader: FdReader, start: float
) -> AgentResponse:
    request.validate()
    profile.validate()
    require(
        request.target == profile.target.id and request.profile == profile.identity,
        "drill_profile_binding",
    )
    if request.operation == "drill-status":
        await owned_thread(reader.eof)
        return await owned_thread(status, profile, request)
    root = Path(profile.target.state) / "restore-drill-v1"
    store = await owned_thread(DrillStore, root, create=request.operation == "drill")
    async with guarded(store):
        if request.operation == "drill-retire":
            await owned_thread(reader.eof)
            task = asyncio.create_task(
                retire(store, request, min(start + 900, time.monotonic() + 60))
            )
            await owned_task(task)
        else:
            require(request.archive is not None, "drill_archive")
            require(request.bounds is not None, "drill_bounds_required")
            bounds = request.bounds
            total = start + bounds.total_timeout_seconds
            work = total - bounds.cleanup_timeout_seconds
            require(time.monotonic() < work, "drill_deadline")
            reader.deadline = min(reader.deadline, start + bounds.receive_timeout_seconds, work)
            existing = store.path(request.run)
            if existing.exists() or existing.is_symlink():
                # No source probe, auth child, container or SQL on a repeated run.
                await owned_thread(store.admit, request.run, request.profile, request.archive)
                await owned_thread(drain_duplicate, reader, request)
            else:
                await owned_thread(managed_source, profile, request)
                expected = await owned_thread(reference)
                value, created = await owned_thread(
                    store.admit, request.run, request.profile, request.archive
                )
                require(created, "drill_duplicate")
                execution = DrillExecution(store, expected, work, total, bounds)
                await execution.drive(value, reader)
    return await owned_thread(status, profile, request)


async def rpc(profile_path: Path, input_fd: int = 0, output_fd: int = 1) -> None:
    start = time.monotonic()
    stop = threading.Event()
    reader = FdReader(input_fd, start + 120, stop)
    profile = await owned_thread(admit_profile, profile_path)
    task = asyncio.create_task(asyncio.to_thread(read_frame, reader))
    request = DrillRequest.read(await owned_task(task, stop.set))
    try:
        response = await operate(profile, request, reader, start)
    except ValueError as error:
        if str(error) != "drill_busy":
            raise
        response = dataclasses.replace(
            await owned_thread(
                status,
                profile,
                dataclasses.replace(
                    request, run="latest", operation="drill-status", ack="readonly", archive=None
                ),
            ),
            operation=request.operation,
            requested_run=request.run,
            attempt=None,
            availability="busy",
            error="drill_busy",
        )
    total = start + (request.bounds.total_timeout_seconds if request.bounds is not None else 900)
    emitting = asyncio.create_task(
        asyncio.to_thread(emit, output_fd, frame(response), min(total, time.monotonic() + 5), stop)
    )
    await owned_task(emitting, stop.set)


def entry(profile_path: Path) -> int:
    """The existing private agent installs no server, key or endpoint here."""

    async def run() -> None:
        loop, task = asyncio.get_running_loop(), asyncio.current_task()
        assert task is not None
        previous = {
            sig: signal.getsignal(sig) for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
        }
        try:
            for sig in previous:
                loop.add_signal_handler(sig, task.cancel)
            await rpc(profile_path)
        finally:
            for sig, handler in previous.items():
                loop.remove_signal_handler(sig)
                signal.signal(sig, handler)

    try:
        asyncio.run(run())
        return 0
    except (asyncio.CancelledError, KeyboardInterrupt):
        return 130  # No late response or cancellation-as-success.
    except Exception:
        return 1  # No raw SQL, DSN, stderr or private profile diagnostics.
