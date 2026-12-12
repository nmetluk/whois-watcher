"""Stdlib-only approved schema reference shared by async SQL and private agent."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from scripts.release_lib.contracts import Record, canonical, hash_value, load_json, require
from src.utils.restore_sql import HEAD

ROOT = Path(__file__).resolve().parents[2]


def migration_fingerprint(root: Path = ROOT) -> str:
    value = hashlib.sha256()
    for path in sorted((root / "migrations/versions").glob("*.py")):
        value.update(path.name.encode("ascii") + b"\x00" + path.read_bytes() + b"\x00")
    return "sha256:" + value.hexdigest()


@dataclass(frozen=True)
class SchemaReference(Record):
    format: int
    head: str
    migrations: str
    catalog: str
    capture_source: str
    capture_command: str

    def validate(self) -> None:
        from scripts.release_lib.contracts import source_sha

        require(self.format == 1 and self.head == HEAD, "profile_version")
        hash_value(self.migrations)
        hash_value(self.catalog)
        source_sha(self.capture_source)
        require(
            self.capture_command == "approved synthetic PG16.16: alembic upgrade head",
            "profile_provenance",
        )


def reference(root: Path = ROOT) -> SchemaReference:
    value = SchemaReference.read(
        load_json(root / "src/db/repositories/restore_schema_profile.json")
    )
    require(value.migrations == migration_fingerprint(root), "profile_migrations")
    return value


def catalog_digest(value: object) -> str:
    raw = canonical(value)
    require(len(raw) <= 65536, "catalog_limit")
    return "sha256:" + hashlib.sha256(raw).hexdigest()
