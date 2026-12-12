"""One fixed restore lifecycle, entered only after source/profile admission.

No release Plan/Run implementation, operation plugins or replay/resume method.
The public RPC adapter owns source authorization and the separate durable guard.
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import threading
from pathlib import Path

from scripts.release_lib.contracts import canonical, digest, require, unique
from scripts.release_lib.drill_postgres import SOCKET, OwnedPostgres
from scripts.release_lib.drill_state import DrillRun, DrillStore
from scripts.release_lib.drill_transfer import FdReader, SourcePin, discard, receive
from scripts.release_lib.state import Child, process_identity
from src.services.restore_contracts import ErrorCode, Phase
from src.services.restore_control import private_file
from src.services.restore_io import owned_task, owned_thread
from src.services.restore_oracle import OracleBudget
from src.services.restore_schema import SchemaReference

ROOT = Path(__file__).resolve().parents[2]


def inspection(owner: OwnedPostgres, expected: SchemaReference):
    path = ROOT / "src/db/repositories/restore_target_inspection.py"
    spec = importlib.util.spec_from_file_location("_ww_drill_target_repository", path)
    require(spec is not None and spec.loader is not None, "restore_repository_unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.TargetInspectionRepository(owner, expected)


def termination(root: Path) -> str:
    values = []
    folder = root / "children"
    for path in sorted(folder.iterdir()):
        value = Child.read(json.loads(private_file(path, 65536), object_pairs_hook=unique))
        require(
            value.operation + ".json" == path.name
            and value.rc is not None
            and process_identity(value.pid) != value.start,
            "drill_child_unknown",
        )
        values.append(value.data())
    return digest(canonical(values))


def read_pin(root: Path) -> SourcePin | None:
    path = root / "source-pin.json"
    if not path.exists() and not path.is_symlink():
        require(
            not (root / "input.dump").exists() and not (root / "oracle.key").exists(),
            "drill_source_pin_unknown",
        )
        return None
    return SourcePin.read(json.loads(private_file(path, 65536), object_pairs_hook=unique))


class DrillExecution:
    def __init__(
        self,
        store: DrillStore,
        reference: SchemaReference,
        work_deadline: float,
        total_deadline: float,
    ) -> None:
        require(store.locked, "drill_not_owned")
        require(0 < total_deadline - work_deadline <= 60, "drill_cleanup_reserve")
        self.store, self.reference = store, reference
        self.work_deadline, self.total_deadline = work_deadline, total_deadline
        self.value: DrillRun | None = None
        self.owner: OwnedPostgres | None = None
        self.cancelled = False
        self.uncertain = False
        self.restore_attempted = False
        self.restore_confirmed = False
        self.error: ErrorCode | None = None

    async def step(self, phase: Phase, **changes) -> None:
        def save() -> None:
            require(self.value is not None, "drill_run_missing")
            self.value = self.store.advance(self.value, phase, **changes)

        await owned_thread(save)

    def cancel(self) -> None:
        self.cancelled = True

    async def drive(self, value: DrillRun, reader: FdReader) -> DrillRun:
        require(
            value.state == "ADMITTED" and await owned_thread(self.store.read, value.run) == value,
            "drill_entry",
        )
        self.value = value
        if reader.cancelled is None:
            reader.cancelled = threading.Event()
        original_cancel = None
        try:

            def build() -> None:
                self.owner = OwnedPostgres(
                    self.store.path(value.run), value.run, self.work_deadline
                )

            await owned_thread(build)
            require(
                value.archive.schema == self.reference.catalog
                and value.archive.migrations == self.reference.migrations,
                "source_schema_profile",
            )
            source_bytes = sum(table.copy_bytes for table in value.archive.tables)
            source_rows = sum(table.rows for table in value.archive.tables)
            require(
                source_bytes * 2 <= 134217728 and source_rows * 2 <= 1000000,
                "combined_oracle_limit",
            )
            await self.step("RECEIVING")
            receiver = asyncio.create_task(
                asyncio.to_thread(receive, reader, value.archive, self.owner.root)
            )
            await owned_task(
                receiver, reader.cancelled.set if reader.cancelled is not None else None
            )
            await self.step("SOURCE_PINNED")
            await self.step("ALLOCATING")
            await self.owner.create()
            await self.step("ALLOCATED", resource=self.owner.resource)
            await self.step("STARTING")
            await self.owner.boot()
            repo = await owned_thread(inspection, self.owner, self.reference)
            before = await repo.physical_identity()
            require(before.cluster != value.archive.database.cluster, "independent_cluster")
            await self.step("RESTORING", resource=self.owner.resource, physical=before)
            with self.owner.window(360):
                toc = await self.owner.exec(
                    ["pg_restore", "--list", "/input.dump"], "toc", 60, cap=262144
                )
                require(digest(toc) == value.archive.toc_sha256, "source_toc")
                self.restore_attempted = True
                await self.owner.exec(
                    [
                        "pg_restore",
                        "--single-transaction",
                        "--exit-on-error",
                        "--no-owner",
                        "--no-acl",
                        "--host=" + SOCKET,
                        "--username=" + self.owner.user,
                        "--dbname=" + self.owner.database,
                        "/input.dump",
                    ],
                    "restore",
                    360,
                )
            self.restore_confirmed = True
            await self.step("INSPECTING")
            with self.owner.window(120):
                key = await owned_thread(private_file, self.owner.root / "oracle.key", 32)
                target = await repo.verify(
                    value.archive,
                    key,
                    before,
                    OracleBudget(
                        max_bytes=134217728 - source_bytes, max_rows=1000000 - source_rows
                    ),
                )
                self.owner.remaining(120)  # No late proof from a completed read.
            await self.step("DATA_VERIFIED", destination=target)
        except asyncio.CancelledError as error:
            original_cancel = error
            self.cancelled = True
            self.error = "cancelled"
            self.uncertain = self.restore_attempted and not self.restore_confirmed
        except Exception:
            phase = self.value.state
            if phase == "RECEIVING":
                self.error = "receive_failed"
            elif phase in ("ALLOCATING", "ALLOCATED", "STARTING"):
                self.error = "capability_unavailable"
            elif phase == "INSPECTING":
                self.error = "inspection_failed"
            else:
                self.error = "restore_failed"
            self.uncertain = self.restore_attempted and not self.restore_confirmed
        finally:
            closing = asyncio.create_task(self.cleanup())
            try:
                await owned_task(closing, self.cancel)
            except asyncio.CancelledError as error:
                original_cancel = original_cancel or error
        if original_cancel is not None:
            raise original_cancel
        require(self.value is not None, "drill_run_missing")
        return self.value

    async def cleanup(self) -> None:
        require(self.value is not None, "drill_cleanup_owner")
        if self.owner is None:
            await self.step("UNKNOWN", error="admission_unavailable")
            return
        owner = self.owner
        # Work never receives another budget. Only cleanup can use the original
        # remaining total, bounded by its separate60s phase.
        owner.deadline = owner.phase_deadline = self.total_deadline
        try:
            if owner.resource is not None and owner.resource.cid is None:
                self.uncertain = True  # Never recover a lost create acknowledgement by discovery.
                raise ValueError("resource_unknown")
            await self.step("CLEANING", resource=owner.resource, error=self.error)
            if owner.resource is not None:
                require(await owner.cleanup(), "cleanup_unknown")
            proof = await owned_thread(termination, owner.root)
            if self.uncertain:
                await self.step(
                    "UNKNOWN", resource=owner.resource, error=self.error or "resource_unknown"
                )
                return
            pin = await owned_thread(read_pin, owner.root)
            if pin is not None:
                await owned_thread(discard, owner.root, pin, completed=False)

            def finish() -> None:
                owner.remaining(5)
                if self.cancelled:
                    state = "CANCELLED"
                elif self.error is None:
                    state = "VERIFIED"
                else:
                    state = "FAILED"
                self.value = self.store.finish(
                    self.value,
                    owner.resource,
                    proof,
                    state,
                    "cancelled" if self.cancelled else self.error,
                )

            await owned_thread(finish)
        except asyncio.CancelledError:
            raise
        except Exception:
            self.error = self.error or "cleanup_unknown"
            # Fresh value was transferred inside every owned write; do not
            # overwrite a successfully terminal receipt after lost emission.
            if self.value.state not in ("VERIFIED", "FAILED", "CANCELLED", "RETIRED"):
                await self.step("UNKNOWN", resource=owner.resource, error=self.error)
