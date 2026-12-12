"""One ordinary backup; optional enrichment never triggers a second dump."""

from __future__ import annotations

import asyncio
import hashlib
import os
import re
import time
import uuid
from contextlib import AsyncExitStack, ExitStack
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncEngine

from scripts.release_lib.contracts import canonical, load_json, require
from scripts.release_lib.state import Child, file_guard
from src.config.limits import Limits
from src.config.settings import Settings
from src.db.repositories.restore_inspection import exported_snapshot
from src.services.backup_store import BackupStore, Draft
from src.services.restore_contracts import CompletedArchive, ProducerIdentity
from src.services.restore_io import owned_thread
from src.services.restore_oracle import OracleBudget
from src.services.restore_process import ChildOutcomeUnknownError, environment, execute
from src.services.restore_schema import SchemaReference


@dataclass(frozen=True)
class SnapshotEnrichment:
    engine: AsyncEngine
    producer: ProducerIdentity
    reference: SchemaReference


@dataclass
class BackupResult:
    ts: str
    path: str = ""
    size: int = 0
    ok: bool = False
    error: str | None = None
    drill_eligible: bool = False
    drill_error: str | None = None
    retained_unsafe: int = 0


class _Toc:
    """Ordinary readability is time-bounded, not a drill metadata-size gate.

    Never retain the complete listing: one existing <=64KiB transport chunk is
    consumed in an owned thread, with an incremental count/hash/nonempty flag.
    The drill-specific byte ceiling controls eligibility after successful exit.
    """

    def __init__(self) -> None:
        self.size = 0
        self.meaningful = False
        self.value = hashlib.sha256()

    def feed(self, chunk: bytes) -> None:
        self.size += len(chunk)
        self.meaningful = self.meaningful or bool(chunk.strip())
        self.value.update(chunk)


def _children(store: BackupStore) -> Path:
    path = store.root / ".backup-children"
    require(not path.is_symlink(), "backup_children")
    path.mkdir(mode=0o700, exist_ok=True)
    store._directory(path, private=True)
    for index, marker in enumerate(path.iterdir()):
        require(index < 128, "backup_children_limit")
        require(
            bool(re.fullmatch(r"[0-9a-f]{32}-(?:dump|toc)\.json", marker.name)),
            "backup_children_unknown",
        )
        before = store._file(marker, private=True)
        child = Child.read(load_json(marker))
        require(child.rc is not None, "backup_outcome_unknown")
        require(child.operation == marker.stem.rsplit("-", 1)[-1], "backup_child_binding")
        after = store._file(marker, private=True)
        require(
            (before.st_dev, before.st_ino) == (after.st_dev, after.st_ino), "backup_child_changed"
        )
        marker.unlink()  # A persisted terminal wait result, never a PID/age guess.
    return path


def _hash(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(65536):
            value.update(chunk)
    return "sha256:" + value.hexdigest()


def _discard_confirmed(store: BackupStore, draft: Draft, markers: list[Path]) -> None:
    if not draft.partial.exists() and not draft.partial.is_symlink():
        return
    # Missing/unknown durable wait evidence is retained, never inferred from age.
    for path in markers:
        store._file(path, private=True)
        child = Child.read(load_json(path))
        require(child.rc is not None, "backup_outcome_unknown")
    store.discard(draft)


class BackupProducer:
    def __init__(
        self, settings: Settings, limits: Limits, enrichment: SnapshotEnrichment | None = None
    ) -> None:
        self.settings, self.limits, self.enrichment = settings, limits, enrichment
        self.result = BackupResult(datetime.now(UTC).isoformat())
        self.store: BackupStore | None = None
        self.draft: Draft | None = None
        self.readable = False
        self.manifest: CompletedArchive | None = None
        self.key: bytes | None = None
        self.markers: list[Path] = []

    async def run(self) -> BackupResult:
        locks = ExitStack()
        try:
            try:
                self.store = await owned_thread(BackupStore, Path(self.settings.backup_dir))
                await owned_thread(
                    locks.enter_context,
                    file_guard(self.store.root, ".producer.guard", "backup_busy"),
                )
                children = await owned_thread(_children, self.store)
                self.draft = await owned_thread(self.store.begin, datetime.now(UTC))
                self.result.path = str(self.draft.final)
                async with asyncio.timeout(self.limits.restore_drill_source_timeout_seconds):
                    await self._work(children)
            except asyncio.CancelledError:
                raise
            except ChildOutcomeUnknownError:
                self.result.error = "backup_outcome_unknown"
                return self.result
            except Exception:
                self.manifest = None
                if not self.readable:
                    self.result.error = "backup_failed"
                    return self.result
                self.result.drill_error = "enrichment_unavailable"
            if self.readable and self.store is not None and self.draft is not None:
                try:
                    await owned_thread(self.store.publish, self.draft)
                    self.result.ok = True
                    if self.manifest is not None and self.key is not None:
                        try:
                            await owned_thread(self.store.complete, self.manifest, self.key)
                            self.result.drill_eligible = True
                        except Exception:
                            self.result.drill_error = "enrichment_unavailable"
                except asyncio.CancelledError:
                    raise
                except Exception:
                    self.result.ok = False
                    self.result.error = "backup_publication_failed"
            return self.result
        finally:
            try:
                if self.store is not None and self.draft is not None:
                    try:
                        await owned_thread(_discard_confirmed, self.store, self.draft, self.markers)
                    except Exception:
                        self.result.retained_unsafe += 1
                    try:
                        # Preserve ordinary retention even after a failed dump;
                        # partials/unsafe objects never enter this collection.
                        self.result.retained_unsafe += await owned_thread(
                            self.store.rotate, self.settings.backup_keep
                        )
                    except Exception:
                        self.result.retained_unsafe += 1
            finally:
                # Exclusion covers publication and actual process/thread cleanup.
                await owned_thread(locks.close)

    async def _work(self, children: Path) -> None:
        assert self.store is not None and self.draft is not None
        deadline = time.monotonic() + self.limits.restore_drill_source_timeout_seconds
        async with AsyncExitStack() as snapshots:
            repo = None
            snapshot_id = None
            snapshot_at = datetime.now(UTC).isoformat()
            if self.settings.restore_drill_enabled and self.enrichment is not None:
                try:
                    await owned_thread(self.store.private)
                    repo, snapshot_id = await snapshots.enter_async_context(
                        exported_snapshot(
                            self.enrichment.engine,
                            self.enrichment.reference,
                        )
                    )
                    snapshot_at = datetime.now(UTC).isoformat()
                    identity = await repo.identity()
                    require(
                        identity.size <= self.limits.restore_drill_max_source_db_bytes,
                        "source_size",
                    )
                except Exception:
                    repo, snapshot_id = None, None
                    self.result.drill_error = "enrichment_unavailable"
            elif self.settings.restore_drill_enabled:
                self.result.drill_error = "enrichment_unavailable"
            args = [
                "-h",
                self.settings.postgres_host,
                "-p",
                str(self.settings.postgres_port),
                "-U",
                self.settings.postgres_user,
                "-d",
                self.settings.postgres_db,
                "-Fc",
                "-f",
                str(self.draft.partial),
            ]
            if snapshot_id is not None:
                args.append("--snapshot=" + snapshot_id)
            env = environment(self.settings.postgres_password.get_secret_value())
            dump_marker = children / (self.draft.id + "-dump.json")
            self.markers.append(dump_marker)
            await execute(
                "pg_dump",
                args,
                marker=dump_marker,
                operation="dump",
                env=env,
                deadline=deadline,
            )
            stat = await owned_thread(self.store.verify_draft, self.draft)
            require(stat.st_size >= self.settings.backup_min_bytes, "backup_too_small")
            self.result.size = stat.st_size
            toc_marker = children / (self.draft.id + "-toc.json")
            self.markers.append(toc_marker)
            toc = _Toc()

            async def consume_toc(chunk: bytes) -> None:
                await owned_thread(toc.feed, chunk)

            await execute(
                "pg_restore",
                ["--list", str(self.draft.partial)],
                marker=toc_marker,
                operation="toc",
                env=environment(),
                deadline=min(deadline, time.monotonic() + 60),
                stdout_cap=None,
                stdout_sink=consume_toc,
            )
            require(toc.meaningful, "backup_toc_empty")
            self.readable = True  # Never means full restore or data verification.
            if repo is not None and self.enrichment is not None:
                try:
                    require(
                        stat.st_size <= self.limits.restore_drill_max_archive_bytes, "archive_size"
                    )
                    require(
                        toc.size <= self.limits.restore_drill_max_diagnostic_bytes,
                        "toc_profile_limit",
                    )
                    self.key = os.urandom(32)
                    budget = OracleBudget(
                        self.limits.restore_drill_max_oracle_bytes // 2,
                        self.limits.restore_drill_max_oracle_rows // 2,
                        self.limits.restore_drill_max_row_bytes,
                    )
                    tables = await repo.oracle(self.key, budget)
                    self.manifest = CompletedArchive(
                        1,
                        "completed_backup_v1",
                        self.draft.id,
                        self.draft.final.name,
                        stat.st_size,
                        await owned_thread(_hash, self.draft.partial),
                        "sha256:" + toc.value.hexdigest(),
                        self.result.ts,
                        datetime.now(UTC).isoformat(),
                        snapshot_at,
                        self.enrichment.producer,
                        await repo.identity(),
                        self.enrichment.reference.catalog,
                        self.enrichment.reference.migrations,
                        await repo.operational_digest(),
                        "pg16-rowjson-copy-v1",
                        uuid.uuid4().hex,
                        tables,
                        True,
                    )
                    require(
                        self.manifest.database.size <= self.limits.restore_drill_max_source_db_bytes
                        and len(canonical(self.manifest.data()))
                        <= self.limits.restore_drill_max_metadata_bytes,
                        "source_profile_limit",
                    )
                except Exception:
                    self.manifest = None
                    self.result.drill_error = "enrichment_unavailable"
        # Snapshot generator's normal exit performs independent post-schema check.
