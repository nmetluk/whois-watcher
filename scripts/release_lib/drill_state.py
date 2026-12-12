"""Private restore journal on accepted049 fsync/flock primitives; no TTL takeover."""

from __future__ import annotations

import dataclasses
import json
import os
import re
import stat
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal

from scripts.release_lib.contracts import Record, canonical, digest, hash_value, require, unique
from scripts.release_lib.drill_postgres import Resource
from scripts.release_lib.state import atomic, file_guard, process_identity, secure_dir
from src.services.restore_contracts import (
    RUN,
    CompletedArchive,
    ErrorCode,
    Phase,
    PhysicalIdentity,
    TargetIdentity,
    timestamp,
)
from src.services.restore_control import private_file

TIMELINE = (
    "ADMITTED",
    "RECEIVING",
    "SOURCE_PINNED",
    "ALLOCATING",
    "ALLOCATED",
    "STARTING",
    "RESTORING",
    "INSPECTING",
    "DATA_VERIFIED",
    "CLEANING",
    "VERIFIED",
)
TERMINAL = {"VERIFIED", "FAILED", "CANCELLED", "RETIRED"}


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


@dataclass(frozen=True)
class DrillRun(Record):
    format: Literal[1]
    kind: Literal["restore_drill_v1"]
    run: str
    nonce: str
    target: str
    profile: str
    sequence: int
    state: Phase
    owner_pid: int
    owner_start: str
    started_at: str
    phase_at: str
    finished_at: str | None
    archive: CompletedArchive
    resource: Resource | None
    physical: PhysicalIdentity | None
    destination: TargetIdentity | None
    data_verified_at: str | None
    cleanup_confirmed: bool
    termination: str | None
    error: ErrorCode | None
    receipt: str | None

    def validate(self) -> None:
        require(bool(RUN.fullmatch(self.run)) and bool(RUN.fullmatch(self.nonce)), "drill_run")
        require(bool(re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", self.target)), "drill_target")
        hash_value(self.profile)
        require(self.sequence >= 0 and self.owner_pid > 0 and bool(self.owner_start), "drill_owner")
        timestamp(self.started_at)
        timestamp(self.phase_at)
        for value in (self.finished_at, self.data_verified_at):
            if value is not None:
                timestamp(value)
        self.archive.validate()
        require(self.archive.producer.target == self.target, "drill_source_target")
        if self.resource is not None:
            self.resource.validate()
            require(self.resource.run == self.run, "drill_resource")
        if self.physical is not None:
            self.physical.validate()
            require(
                self.physical.cluster != self.archive.database.cluster
                and self.physical.database == "drill_" + self.run,
                "drill_physical_identity",
            )
        if self.destination is not None:
            self.destination.validate()
            require(
                self.destination.cluster != self.archive.database.cluster, "independent_cluster"
            )
            require(
                self.physical is not None
                and self.destination.cluster == self.physical.cluster
                and self.destination.database == self.physical.database,
                "drill_destination_binding",
            )
        if self.termination is not None:
            hash_value(self.termination)
        if self.receipt is not None:
            hash_value(self.receipt)
        if self.state == "VERIFIED":
            require(
                self.cleanup_confirmed
                and self.data_verified_at is not None
                and self.destination is not None
                and self.termination is not None
                and self.receipt is not None
                and self.error is None,
                "drill_not_verified",
            )
        if self.state in TERMINAL:
            require(self.finished_at is not None and self.cleanup_confirmed, "drill_not_clean")
        require(len(canonical(self.data())) <= 65536, "drill_record_limit")


@dataclass(frozen=True)
class DrillReceipt(Record):
    format: Literal[1]
    kind: Literal["restore_drill_v1"]
    run: str
    target: str
    profile: str
    archive: CompletedArchive
    resource: Resource | None
    destination: TargetIdentity | None
    state: Literal["VERIFIED", "FAILED", "CANCELLED", "RETIRED"]
    started_at: str
    finished_at: str
    verified_at: str | None
    termination: str
    cleanup_confirmed: bool
    error: ErrorCode | None

    def validate(self) -> None:
        require(bool(RUN.fullmatch(self.run)) and self.cleanup_confirmed, "receipt_cleanup")
        hash_value(self.profile)
        hash_value(self.termination)
        self.archive.validate()
        require(self.target == self.archive.producer.target, "receipt_target")
        timestamp(self.started_at)
        timestamp(self.finished_at)
        if self.resource is not None:
            self.resource.validate()
            require(
                self.resource.run == self.run and self.resource.state == "REMOVED",
                "receipt_resource",
            )
        if self.destination is not None:
            self.destination.validate()
            require(
                self.destination.cluster != self.archive.database.cluster, "independent_cluster"
            )
        if self.state == "VERIFIED":
            require(
                self.resource is not None
                and self.destination is not None
                and self.verified_at is not None
                and self.error is None,
                "receipt_not_verified",
            )
        if self.verified_at is not None:
            timestamp(self.verified_at)


@dataclass(frozen=True)
class LatestSuccess(Record):
    format: Literal[1]
    run: str
    receipt: str
    verified_at: str

    def validate(self) -> None:
        require(bool(RUN.fullmatch(self.run)), "latest_run")
        hash_value(self.receipt)
        timestamp(self.verified_at)


@dataclass(frozen=True)
class LastAttempt(Record):
    format: Literal[1]
    run: str
    profile: str
    started_at: str

    def validate(self) -> None:
        require(bool(RUN.fullmatch(self.run)), "attempt_run")
        hash_value(self.profile)
        timestamp(self.started_at)


class DrillStore:
    def __init__(self, root: Path, *, create: bool = False) -> None:
        if create:
            secure_dir(root)
            secure_dir(root / "runs")
        for folder in (root, root / "runs"):
            st = folder.lstat()
            require(
                stat.S_ISDIR(st.st_mode)
                and not folder.is_symlink()
                and st.st_uid == os.getuid()
                and st.st_mode & 0o077 == 0,
                "drill_store_permissions",
            )
        self.root = root
        self.locked = False

    @contextmanager
    def exclusive(self) -> Iterator[None]:
        require(not self.locked, "drill_reentrant")
        with file_guard(self.root, "ownership.guard", "drill_busy"):
            self.locked = True
            try:
                yield
            finally:
                self.locked = False

    def path(self, run: str) -> Path:
        require(bool(RUN.fullmatch(run)), "drill_run")
        return self.root / "runs" / run

    def _read(self, path: Path) -> object:
        st = path.lstat()
        require(
            stat.S_ISREG(st.st_mode)
            and st.st_uid == os.getuid()
            and st.st_nlink == 1
            and st.st_mode & 0o077 == 0,
            "drill_record_permissions",
        )
        return json.loads(private_file(path, 65536), object_pairs_hook=unique)

    def read(self, run: str) -> DrillRun:
        folder = self.path(run)
        st = folder.lstat()
        require(
            stat.S_ISDIR(st.st_mode)
            and not folder.is_symlink()
            and st.st_uid == os.getuid()
            and st.st_mode & 0o077 == 0,
            "drill_run_permissions",
        )
        value = DrillRun.read(self._read(folder / "journal.json"))
        require(value.run == run, "drill_run_binding")
        return value

    def last_attempt(self) -> DrillRun | None:
        path = self.root / "last-attempt.json"
        if not path.exists() and not path.is_symlink():
            require(not any((self.root / "runs").iterdir()), "drill_attempt_unknown")
            return None
        pointer = LastAttempt.read(self._read(path))
        value = self.read(pointer.run)
        require(
            value.profile == pointer.profile and value.started_at == pointer.started_at,
            "drill_attempt_binding",
        )
        return value

    def latest(self) -> LatestSuccess | None:
        path = self.root / "last-success.json"
        if not path.exists() and not path.is_symlink():
            return None
        value = LatestSuccess.read(self._read(path))
        receipt = self.receipt(value.run)
        require(
            receipt.state == "VERIFIED"
            and digest(canonical(receipt.data())) == value.receipt
            and receipt.verified_at == value.verified_at,
            "latest_receipt",
        )
        return value

    def receipt(self, run: str) -> DrillReceipt:
        value = DrillReceipt.read(self._read(self.path(run) / "receipt.json"))
        journal = self.read(run)
        require(
            value.run == run and digest(canonical(value.data())) == journal.receipt,
            "receipt_binding",
        )
        return value

    def status(self, run: str) -> dict[str, object]:
        value = self.read(run)
        state, error = value.state, value.error
        if state not in TERMINAL and process_identity(value.owner_pid) != value.owner_start:
            state, error = "UNKNOWN", error or "owner_lost"
        return {
            "run": value.run,
            "sequence": value.sequence,
            "state": state,
            "error": error,
            "startedAt": value.started_at,
            "finishedAt": value.finished_at,
            "receipt": value.receipt,
            "verifiedAt": self.receipt(run).verified_at if state == "VERIFIED" else None,
        }

    def _save(self, value: DrillRun) -> DrillRun:
        require(self.locked, "drill_not_owned")
        value.validate()
        atomic(self.path(value.run) / "journal.json", value.data())
        return value

    def prune(self) -> None:
        require(self.locked, "drill_not_owned")
        latest = self.latest()
        attempt = self.last_attempt()
        paths = list((self.root / "runs").iterdir())
        require(len(paths) <= 129, "drill_receipt_capacity")
        cutoff = datetime.now(UTC) - timedelta(days=30)
        for path in paths:
            require(
                bool(RUN.fullmatch(path.name)) and path.is_dir() and not path.is_symlink(),
                "drill_unknown_entry",
            )
            value = self.read(path.name)
            if (
                value.state not in TERMINAL
                or latest is not None
                and value.run == latest.run
                or attempt is not None
                and value.run == attempt.run
            ):
                continue
            if value.finished_at is None or timestamp(value.finished_at) >= cutoff:
                continue
            self.compact(value)
            # Agent removes its exact known resource/child/spool records only
            # after final receipt. Unexpected recovery material is never pruned.
            require(
                {p.name for p in path.iterdir()} == {"journal.json", "receipt.json"},
                "drill_retention_unknown",
            )
            self.receipt(value.run)
            for name in ("receipt.json", "journal.json"):
                file = path / name
                before = file.lstat()
                self._read(file)
                after = file.lstat()
                require(
                    (before.st_dev, before.st_ino) == (after.st_dev, after.st_ino),
                    "drill_record_changed",
                )
                file.unlink()
            path.rmdir()

    def compact(self, value: DrillRun) -> None:
        from scripts.release_lib.drill_retention import compact

        compact(self, value)

    def admit(self, run: str, profile: str, archive: CompletedArchive) -> tuple[DrillRun, bool]:
        require(self.locked, "drill_not_owned")
        folder = self.path(run)
        if folder.exists() or folder.is_symlink():
            value = self.read(run)
            require(value.profile == profile and value.archive == archive, "drill_request_changed")
            return value, False  # Status only, including terminal failure/UNKNOWN.
        self.prune()
        latest = self.latest()
        paths = list((self.root / "runs").iterdir())
        require(len(paths) - (1 if latest is not None else 0) < 128, "drill_receipt_capacity")
        for path in paths:
            require(
                bool(RUN.fullmatch(path.name)) and path.is_dir() and not path.is_symlink(),
                "drill_unknown_entry",
            )
            require(self.read(path.name).state in TERMINAL, "drill_previous_unknown")
        owner = process_identity(os.getpid())
        require(owner is not None, "drill_owner_unknown")
        secure_dir(folder)
        now = utc_now()
        value = DrillRun(
            format=1,
            kind="restore_drill_v1",
            run=run,
            nonce=uuid.uuid4().hex,
            target=archive.producer.target,
            profile=profile,
            sequence=0,
            state="ADMITTED",
            owner_pid=os.getpid(),
            owner_start=owner,
            started_at=now,
            phase_at=now,
            finished_at=None,
            archive=archive,
            resource=None,
            physical=None,
            destination=None,
            data_verified_at=None,
            cleanup_confirmed=False,
            termination=None,
            error=None,
            receipt=None,
        )
        value = self._save(value)
        atomic(self.root / "last-attempt.json", LastAttempt(1, run, profile, now).data())
        return value, True

    def advance(
        self,
        original: DrillRun,
        state: Phase,
        *,
        resource: Resource | None = None,
        destination: TargetIdentity | None = None,
        physical: PhysicalIdentity | None = None,
        error: ErrorCode | None = None,
    ) -> DrillRun:
        current = self.read(original.run)
        require(current == original and current.state not in TERMINAL, "drill_stale_transition")
        if state == "UNKNOWN":
            require(error is not None, "drill_unknown_reason")
        elif state == "CLEANING":
            require(current.state != "UNKNOWN", "drill_unknown_requires_retire")
        else:
            require(
                current.state in TIMELINE
                and state in TIMELINE
                and TIMELINE.index(state) == TIMELINE.index(current.state) + 1
                and state != "VERIFIED",
                "drill_transition",
            )
        now = utc_now()
        value = dataclasses.replace(
            current,
            sequence=current.sequence + 1,
            state=state,
            phase_at=now,
            resource=resource or current.resource,
            destination=destination or current.destination,
            physical=physical or current.physical,
            data_verified_at=now if state == "DATA_VERIFIED" else current.data_verified_at,
            error=error or current.error,
        )
        if state == "DATA_VERIFIED":
            require(value.destination is not None, "drill_data_proof")
        return self._save(value)

    def finish(
        self,
        original: DrillRun,
        resource: Resource | None,
        termination: str,
        state: Literal["VERIFIED", "FAILED", "CANCELLED", "RETIRED"],
        error: ErrorCode | None = None,
    ) -> DrillRun:
        require(self.locked, "drill_not_owned")
        current = self.read(original.run)
        require(
            current == original
            and (
                current.state == "CLEANING" or (current.state == "UNKNOWN" and state == "RETIRED")
            ),
            "drill_finish_state",
        )
        if state == "VERIFIED":
            require(
                current.data_verified_at is not None
                and current.destination is not None
                and current.error is None
                and error is None,
                "drill_data_proof",
            )
        if state == "RETIRED":
            require(
                current.resource is not None and current.resource.cid is not None,
                "drill_retire_unknown_identity",
            )
        if current.resource is not None:
            require(
                current.resource.cid is not None
                and resource is not None
                and dataclasses.replace(current.resource, state="REMOVED") == resource,
                "drill_cleanup_binding",
            )
        else:
            require(resource is None, "drill_cleanup_binding")
        now = utc_now()
        receipt = DrillReceipt(
            1,
            "restore_drill_v1",
            current.run,
            current.target,
            current.profile,
            current.archive,
            resource,
            current.destination,
            state,
            current.started_at,
            now,
            now if state == "VERIFIED" else None,
            termination,
            True,
            error,
        )
        receipt.validate()
        identity = digest(canonical(receipt.data()))
        # Receipt precedes journal terminal state and last-success pointer. Any
        # crash before all three is non-success until read-only binding verifies.
        atomic(self.path(current.run) / "receipt.json", receipt.data())
        value = self._save(
            dataclasses.replace(
                current,
                sequence=current.sequence + 1,
                state=state,
                phase_at=now,
                finished_at=now,
                resource=resource,
                cleanup_confirmed=True,
                termination=termination,
                error=error,
                receipt=identity,
            )
        )
        if state == "VERIFIED":
            require(value.data_verified_at is not None, "drill_data_proof")
            latest = LatestSuccess(1, current.run, identity, now)
            atomic(self.root / "last-success.json", latest.data())
        return value
