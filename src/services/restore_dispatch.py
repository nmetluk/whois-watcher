"""Typed default-off source dispatcher. Redis is telemetry, never ownership."""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import ExitStack, suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine

from scripts.release_lib.contracts import Manifest, Record, hash_value, require, timestamp, unique
from scripts.release_lib.state import Child, file_guard, process_identity, secure_dir
from src.config.limits import Limits
from src.config.settings import Settings
from src.services.backup_producer import SnapshotEnrichment
from src.services.backup_store import BackupStore, PinnedArchive
from src.services.restore_contracts import DrillBounds, ProducerIdentity
from src.services.restore_control import (
    AgentAttempt,
    AgentResponse,
    AgentSuccess,
    ClientProfile,
    DrillRequest,
    decode_response,
    frame,
    private_file,
    validate_success_receipt,
)
from src.services.restore_io import owned_thread
from src.services.restore_process import environment, execute
from src.services.restore_schema import reference

KEY = "ops:restore_drill:v1"
TTL = 172800
DispatchError = Literal["control_unavailable", "source_unavailable", "telemetry_unavailable"]


def request_bounds(limits: Limits) -> DrillBounds:
    value = DrillBounds(
        limits.restore_drill_max_archive_bytes,
        limits.restore_drill_max_source_db_bytes,
        limits.restore_drill_max_oracle_bytes,
        limits.restore_drill_max_oracle_rows,
        limits.restore_drill_max_row_bytes,
        limits.restore_drill_max_metadata_bytes,
        limits.restore_drill_max_diagnostic_bytes,
        limits.restore_drill_source_max_age_seconds,
        limits.restore_drill_clock_skew_seconds,
        limits.restore_drill_receive_timeout_seconds,
        limits.restore_drill_restore_timeout_seconds,
        limits.restore_drill_inspect_timeout_seconds,
        limits.restore_drill_total_timeout_seconds,
        limits.restore_drill_cleanup_timeout_seconds,
    )
    value.validate()
    return value


@dataclass(frozen=True)
class LastDispatch(Record):
    at: str
    run: str
    error: DispatchError | None

    def validate(self) -> None:
        timestamp(self.at)
        require(
            len(self.run) == 32 and all(c in "0123456789abcdef" for c in self.run), "dispatch_run"
        )


@dataclass(frozen=True)
class RestoreTelemetry(Record):
    version: Literal[1]
    configured: bool
    as_of: str
    profile: str | None
    last_dispatch: LastDispatch | None
    agent_as_of: str | None
    agent_last_attempt: AgentAttempt | None
    last_verified: AgentSuccess | None
    error: DispatchError | None

    def validate(self) -> None:
        timestamp(self.as_of)
        if self.profile is not None:
            hash_value(self.profile)
        if self.last_dispatch is not None:
            self.last_dispatch.validate()
        if self.agent_as_of is not None:
            timestamp(self.agent_as_of)
        if self.agent_last_attempt is not None:
            self.agent_last_attempt.validate()
        if self.last_verified is not None:
            self.last_verified.validate()
        validate_success_receipt(self.agent_last_attempt, self.last_verified)


def load_client(settings: Settings) -> ClientProfile:
    path = settings.restore_drill_control_profile
    require(settings.restore_drill_enabled and path is not None, "restore_disabled")
    assert path is not None
    value = ClientProfile.read(json.loads(private_file(path, 65536), object_pairs_hook=unique))
    value.admit_files()
    return value


def producer_identity(settings: Settings, client: ClientProfile) -> ProducerIdentity:
    path = settings.ww_release_manifest
    require(
        path is not None and settings.ww_release_role in ("worker", "scheduler"), "unmanaged_source"
    )
    assert path is not None
    manifest = Manifest.read(json.loads(path.read_bytes(), object_pairs_hook=unique))
    require(
        manifest.release == settings.ww_release_id and manifest.toolchain.platform == "linux/amd64",
        "source_release",
    )
    result = ProducerIdentity(
        client.target,
        manifest.payload.source,
        manifest.release,
        manifest.runtime_identity.adapter,
        manifest.runtime_identity.id,
    )
    result.validate()
    return result


def child_directory(backup_root: Path) -> Path:
    store = BackupStore(backup_root)
    root = store.root / ".restore-control"
    secure_dir(root)
    children = root / "children"
    secure_dir(children)
    for number, path in enumerate(children.iterdir()):
        require(number < 128, "restore_control_capacity")
        value = Child.read(json.loads(private_file(path, 65536), object_pairs_hook=unique))
        require(path.name == value.operation + ".json", "restore_control_binding")
        require(
            value.rc is not None and process_identity(value.pid) != value.start,
            "restore_control_unknown",
        )
        # Only a persisted actual wait result; never TTL/name/age discovery.
        path.unlink()
    return children


class RestoreDrillService:
    def __init__(
        self,
        settings: Settings,
        limits: Limits,
        redis: Redis[str],
        engine: Callable[[], AsyncEngine],
    ) -> None:
        self.settings, self.limits, self.redis, self.engine = settings, limits, redis, engine

    async def enrichment(self) -> SnapshotEnrichment | None:
        if not self.settings.restore_drill_enabled:
            return None
        try:
            client = await owned_thread(load_client, self.settings)
            producer = await owned_thread(producer_identity, self.settings, client)
            expected = await owned_thread(reference)
            return SnapshotEnrichment(self.engine(), producer, expected)
        except Exception:
            return None  # Ordinary backup remains available; never a second dump.

    async def cached(self) -> RestoreTelemetry | None:
        async with asyncio.timeout(1):
            raw = await self.redis.get(KEY)
        if raw is None:
            return None
        require(len(raw.encode("utf8")) <= 65536, "restore_telemetry_limit")
        return RestoreTelemetry.read(json.loads(raw, object_pairs_hook=unique))

    async def remember(self, value: RestoreTelemetry) -> None:
        value.validate()
        raw = json.dumps(value.data(), ensure_ascii=False, separators=(",", ":"))
        require(len(raw.encode("utf8")) <= 65536, "restore_telemetry_limit")
        async with asyncio.timeout(1):
            await self.redis.set(KEY, raw, ex=TTL)

    async def _rpc(
        self,
        client: ClientProfile,
        request: DrillRequest,
        pinned: PinnedArchive | None,
        timeout: float,
    ) -> AgentResponse:
        deadline = time.monotonic() + timeout
        locks = ExitStack()
        try:
            root = Path(self.settings.backup_dir) / ".restore-control"
            # Admission is serialized before old evidence pruning. A second
            # process must never unlink another live SSH child's marker.
            await owned_thread(secure_dir, root)
            await owned_thread(
                locks.enter_context, file_guard(root, "ownership.guard", "restore_control_busy")
            )
            children = await owned_thread(child_directory, Path(self.settings.backup_dir))
            operation = "control_" + uuid.uuid4().hex
            args = await owned_thread(client.argv)
            header = frame(request)
            require(
                len(header) <= self.limits.restore_drill_max_metadata_bytes + 4,
                "restore_request_limit",
            )
            if pinned is not None:
                await owned_thread(pinned.verify)

            async def chunks() -> AsyncIterator[bytes]:
                yield header
                if pinned is not None:
                    import struct

                    key = await owned_thread(pinned.key)
                    yield struct.pack("!I", 32) + key
                    yield struct.pack("!Q", pinned.manifest.size)
                    while chunk := await owned_thread(pinned.archive.read, 65536):
                        yield chunk

            raw = await execute(
                "/usr/bin/ssh",
                args,
                marker=children / (operation + ".json"),
                operation=operation,
                env=environment(),
                deadline=deadline,
                stdout_cap=self.limits.restore_drill_max_metadata_bytes + 4,
                stderr_cap=self.limits.restore_drill_max_diagnostic_bytes,
                input_stream=chunks(),
            )
            if pinned is not None:
                await owned_thread(pinned.verify)
            result = decode_response(raw, request, client)
            require(time.monotonic() < deadline, "control_deadline")
            now = datetime.now(UTC)
            require(
                (timestamp(result.as_of) - now).total_seconds()
                <= self.limits.restore_drill_clock_skew_seconds,
                "agent_future",
            )
            return result
        finally:
            await owned_thread(locks.close)

    async def _previous(self, client: ClientProfile) -> RestoreTelemetry | None:
        try:
            value = await self.cached()
            return value if value is not None and value.profile == client.remote_profile else None
        except Exception:
            return None

    async def dispatch(self, *, run: str | None = None, manual: bool = False) -> RestoreTelemetry:
        now = datetime.now(UTC)
        if not self.settings.restore_drill_enabled:
            return RestoreTelemetry(1, False, now.isoformat(), None, None, None, None, None, None)
        client = await owned_thread(load_client, self.settings)
        if manual:
            require(run is not None, "manual_run_required")
        else:
            require(run is None, "automatic_run_override")
            run = hashlib.sha256(
                (client.remote_profile + now.date().isoformat()).encode("ascii")
            ).hexdigest()[:32]
        assert run is not None
        dispatch = LastDispatch(now.isoformat(), run, None)
        dispatch.validate()
        previous = await self._previous(client)
        value = RestoreTelemetry(
            1,
            True,
            now.isoformat(),
            client.remote_profile,
            dispatch,
            previous.agent_as_of if previous else None,
            previous.agent_last_attempt if previous else None,
            previous.last_verified if previous else None,
            None,
        )
        # Redis loss is not permission or a fabricated agent attempt. Dispatch
        # still relies exclusively on the durable authenticated agent journal.
        with suppress(Exception):
            await self.remember(value)
        pinned: PinnedArchive | None = None
        error: DispatchError = "control_unavailable"

        def pin() -> None:
            nonlocal pinned
            root = Path(self.settings.backup_dir)
            require(root.is_dir(), "backup_absent")
            pinned = BackupStore(root).pin(
                now,
                self.limits.restore_drill_source_max_age_seconds,
                self.limits.restore_drill_clock_skew_seconds,
            )

        try:
            probe = DrillRequest(
                1,
                "restore_request_v1",
                "drill-status",
                client.target,
                client.remote_profile,
                run,
                "readonly",
                None,
            )
            result = await self._rpc(client, probe, None, 5)
            require(result.availability == "available", "control_unavailable")
            if result.attempt is None:
                error = "source_unavailable"
                await owned_thread(pin)
                assert pinned is not None
                require(
                    pinned.manifest.size <= self.limits.restore_drill_max_archive_bytes,
                    "archive_limit",
                )
                request = DrillRequest(
                    1,
                    "restore_request_v1",
                    "drill",
                    client.target,
                    client.remote_profile,
                    run,
                    "manual" if manual else "automatic",
                    pinned.manifest,
                    request_bounds(self.limits),
                )
                request.validate()
                error = "control_unavailable"
                result = await self._rpc(
                    client, request, pinned, self.limits.restore_drill_total_timeout_seconds + 20
                )
                require(result.availability == "available", "control_unavailable")
            value = RestoreTelemetry(
                1,
                True,
                datetime.now(UTC).isoformat(),
                client.remote_profile,
                dispatch,
                result.as_of,
                result.attempt,
                result.last_verified,
                None,
            )
        except Exception:
            value = dataclass_error(value, error, dispatch_failed=True)
        finally:
            if pinned is not None:
                await owned_thread(pinned.close)
        try:
            await self.remember(value)
        except Exception:
            value = dataclass_error(value, "telemetry_unavailable")
        return value

    async def refresh(self) -> RestoreTelemetry:
        now = datetime.now(UTC).isoformat()
        if not self.settings.restore_drill_enabled:
            return RestoreTelemetry(1, False, now, None, None, None, None, None, None)
        client = await owned_thread(load_client, self.settings)
        previous = await self._previous(client)
        request = DrillRequest(
            1,
            "restore_request_v1",
            "drill-status",
            client.target,
            client.remote_profile,
            "latest",
            "readonly",
            None,
        )
        try:
            result = await self._rpc(client, request, None, 5)
            require(result.availability == "available", "control_unavailable")
            value = RestoreTelemetry(
                1,
                True,
                datetime.now(UTC).isoformat(),
                client.remote_profile,
                previous.last_dispatch if previous else None,
                result.as_of,
                result.attempt,
                result.last_verified,
                None,
            )
        except Exception:
            value = RestoreTelemetry(
                1,
                True,
                now,
                client.remote_profile,
                previous.last_dispatch if previous else None,
                previous.agent_as_of if previous else None,
                previous.agent_last_attempt if previous else None,
                previous.last_verified if previous else None,
                "control_unavailable",
            )
        try:
            await self.remember(value)
        except Exception:
            value = dataclass_error(value, "telemetry_unavailable")
        return value


def dataclass_error(
    value: RestoreTelemetry, error: DispatchError, *, dispatch_failed: bool = False
) -> RestoreTelemetry:
    from dataclasses import replace

    dispatch = value.last_dispatch
    if dispatch is not None and dispatch_failed:
        dispatch = replace(dispatch, error=error)
    return replace(value, as_of=datetime.now(UTC).isoformat(), last_dispatch=dispatch, error=error)
