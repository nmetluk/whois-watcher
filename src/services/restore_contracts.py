"""Closed private drill records, shared with the stdlib Linux agent."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from scripts.release_lib.contracts import Record, hash_value, require, source_sha, timestamp
from src.services.restore_oracle import TableOracle
from src.utils.restore_sql import HEAD, RELATIONS, SERVER_VERSION

Phase = Literal[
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
    "FAILED",
    "CANCELLED",
    "UNKNOWN",
    "RETIRED",
]
ErrorCode = Literal[
    "admission_unavailable",
    "source_invalid",
    "receive_failed",
    "capability_unavailable",
    "resource_unknown",
    "restore_failed",
    "inspection_failed",
    "data_mismatch",
    "cleanup_unknown",
    "owner_lost",
    "cancelled",
    "capacity_unavailable",
]

NAME = re.compile(r"ww-\d{8}-\d{6}(?:-[0-9a-f]{32})?\.dump\Z")
RUN = re.compile(r"[0-9a-f]{32}\Z")


@dataclass(frozen=True)
class DrillBounds(Record):
    max_archive_bytes: int = 67108864
    max_source_db_bytes: int = 134217728
    max_oracle_bytes: int = 134217728
    max_oracle_rows: int = 1000000
    max_row_bytes: int = 1048576
    max_metadata_bytes: int = 65536
    max_diagnostic_bytes: int = 262144
    source_max_age_seconds: int = 93600
    clock_skew_seconds: int = 30
    receive_timeout_seconds: int = 120
    restore_timeout_seconds: int = 360
    inspect_timeout_seconds: int = 120
    total_timeout_seconds: int = 900
    cleanup_timeout_seconds: int = 60

    def validate(self) -> None:
        from dataclasses import fields

        ceilings = DrillBounds()
        for field in fields(self):
            value = getattr(self, field.name)
            require(
                isinstance(value, int)
                and not isinstance(value, bool)
                and 0 < value <= getattr(ceilings, field.name),
                "drill_bound",
            )
        require(
            self.total_timeout_seconds > self.cleanup_timeout_seconds
            and self.max_row_bytes <= self.max_oracle_bytes,
            "drill_bound_reserve",
        )


@dataclass(frozen=True)
class PhysicalIdentity(Record):
    cluster: str
    database: str
    version: int
    encoding: str
    collate: str
    ctype: str
    provider: str
    locale_version: str | None

    def validate(self) -> None:
        require(self.version == SERVER_VERSION, "source_version")
        require(
            self.encoding == "UTF8"
            and self.collate == self.ctype == "C"
            and self.provider == "c"
            and self.locale_version is None,
            "source_locale",
        )
        require(
            bool(re.fullmatch(r"[0-9]{1,24}", self.cluster)) and bool(self.database),
            "source_identity",
        )


@dataclass(frozen=True)
class SnapshotIdentity(PhysicalIdentity):
    head: str
    size: int

    def validate(self) -> None:
        super().validate()
        require(self.head == HEAD, "source_head")
        require(0 < self.size <= 128 * 1024**2, "source_size")


@dataclass(frozen=True)
class TargetIdentity(SnapshotIdentity):
    def validate(self) -> None:
        PhysicalIdentity.validate(self)
        require(self.head == HEAD, "source_head")
        require(0 < self.size <= 512 * 1024**2, "target_size")


@dataclass(frozen=True)
class ProducerIdentity(Record):
    target: str
    source: str
    release: str
    runtime_adapter: Literal["docker-containerd-platform-manifest-v1"]
    runtime_id: str

    def validate(self) -> None:
        require(bool(re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", self.target)), "source_target")
        source_sha(self.source)
        hash_value(self.release)
        hash_value(self.runtime_id)


@dataclass(frozen=True)
class CompletedArchive(Record):
    format: Literal[1]
    kind: Literal["completed_backup_v1"]
    id: str
    name: str
    size: int
    sha256: str
    toc_sha256: str
    started_at: str
    completed_at: str
    snapshot_at: str
    producer: ProducerIdentity
    database: SnapshotIdentity
    schema: str
    migrations: str
    operational: str
    oracle_version: Literal["pg16-rowjson-copy-v1"]
    key_id: str
    tables: tuple[TableOracle, ...]
    eligible: bool

    def validate(self) -> None:
        require(self.eligible is True, "archive_ineligible")
        require(bool(RUN.fullmatch(self.id)) and bool(RUN.fullmatch(self.key_id)), "archive_id")
        require(
            bool(NAME.fullmatch(self.name)) and self.name.endswith("-" + self.id + ".dump"),
            "archive_name",
        )
        require(0 < self.size <= 64 * 1024**2, "archive_size")
        for value in (self.sha256, self.toc_sha256, self.schema, self.migrations, self.operational):
            hash_value(value)
        from scripts.release_lib.schema import PROFILE_DIGEST

        require(self.operational == PROFILE_DIGEST, "operational_profile")
        start, snap, end = map(timestamp, (self.started_at, self.snapshot_at, self.completed_at))
        require(start <= snap <= end, "archive_times")
        self.producer.validate()
        self.database.validate()
        require(
            tuple(t.table for t in self.tables) == tuple("public." + r[0] for r in RELATIONS),
            "oracle_relations",
        )
        for table in self.tables:
            table.validate()
        require(
            sum(t.copy_bytes for t in self.tables) <= 128 * 1024**2
            and sum(t.rows for t in self.tables) <= 1_000_000,
            "oracle_limits",
        )
