"""One read-only exported snapshot and fixed full-data backup oracle.

No schema is learned from arbitrary source content: the expected catalog digest
must be the committed, approved synthetic-migration capture.
"""

from __future__ import annotations

import asyncio
import hashlib
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, cast

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from scripts.release_lib.contracts import Record, canonical, hash_value, load_json, require
from scripts.release_lib.schema import PROFILE_DIGEST
from src.db.repositories.release_operational import PROFILE_QUERY
from src.db.repositories.restore_inspection_sql import (
    CATALOG_QUERY,
    HEAD,
    IDENTITY_QUERY,
    INVARIANTS_QUERY,
    LOCK_QUERY,
    RELATIONS,
    SEQUENCE_TABLES,
    SESSION_SETTINGS,
    copy_query,
)
from src.services.restore_contracts import SnapshotIdentity
from src.services.restore_io import owned_thread
from src.services.restore_oracle import CopyOracle, OracleBudget, TableOracle

ROOT = Path(__file__).resolve().parents[3]


class CopyConnection(Protocol):
    async def copy_from_query(
        self,
        query: str,
        *,
        output: Callable[[bytes], Awaitable[None]],
        format: str,
    ) -> str: ...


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


class RestoreInspectionRepository:
    def __init__(self, connection: AsyncConnection, expected: SchemaReference) -> None:
        self.connection, self.expected = connection, expected

    async def configure(self) -> None:
        await self.connection.execute(text("SET LOCAL statement_timeout='5s'"))
        await self.connection.execute(text("SET LOCAL lock_timeout='5s'"))
        for name, value in SESSION_SETTINGS:
            await self.connection.execute(
                text("SELECT pg_catalog.set_config(:name,:value,true)"),
                {"name": name, "value": value},
            )
            actual = (
                await self.connection.execute(
                    text("SELECT pg_catalog.current_setting(:name)"), {"name": name}
                )
            ).scalar_one()
            require(actual == value, "oracle_settings")

    async def identity(self) -> SnapshotIdentity:
        data: object = (await self.connection.exec_driver_sql(IDENTITY_QUERY)).scalar_one()
        return SnapshotIdentity.read(data)

    async def verify_catalog(self) -> str:
        data: object = (await self.connection.exec_driver_sql(CATALOG_QUERY)).scalar_one()
        actual = await owned_thread(catalog_digest, data)
        require(actual == self.expected.catalog, "schema_profile")
        return actual

    async def operational_digest(self) -> str:
        value: object = (await self.connection.exec_driver_sql(PROFILE_QUERY)).scalar_one()
        actual = await owned_thread(catalog_digest, value)
        require(actual == PROFILE_DIGEST, "operational_profile")
        return actual

    async def invariants(self) -> None:
        result = (await self.connection.exec_driver_sql(INVARIANTS_QUERY)).scalar_one()
        require(result is True, "data_invariants")
        for name in SEQUENCE_TABLES:
            # Fixed approved identifiers only. No nextval/setval; sequences aren't MVCC.
            sql = (
                'SELECT (SELECT max(id)::numeric FROM public."' + name + '") < '
                "(CASE WHEN is_called THEN last_value::numeric + s.seqincrement "
                "ELSE last_value::numeric END) AND (CASE WHEN is_called THEN "
                "last_value::numeric + s.seqincrement ELSE last_value::numeric END) "
                '<=s.seqmax FROM public."' + name + '_id_seq",pg_catalog.pg_sequence s '
                "WHERE s.seqrelid='public." + name + "_id_seq'::regclass"
            )
            # Empty table has no max; its profile-bound sequence start is legal.
            valid = (await self.connection.exec_driver_sql(sql)).scalar_one()
            require(valid is True or valid is None, "sequence_high_water")

    async def oracle(self, key: bytes, budget: OracleBudget) -> tuple[TableOracle, ...]:
        raw = await self.connection.get_raw_connection()
        driver = cast(CopyConnection, raw.driver_connection)
        values = []
        async with asyncio.timeout(60):
            for table, _, _ in RELATIONS:
                stream = CopyOracle("public." + table, self.expected.catalog, key, budget)

                async def output(chunk: bytes, parser: CopyOracle = stream) -> None:
                    # asyncpg transport chunk sizes are not oracle framing.
                    for start in range(0, len(chunk), 65536):
                        await owned_thread(parser.feed, chunk[start : start + 65536])

                await driver.copy_from_query(copy_query(table), output=output, format="binary")
                values.append(await owned_thread(stream.finish))
        return tuple(values)


@asynccontextmanager
async def exported_snapshot(
    engine: AsyncEngine,
    expected: SchemaReference,
) -> AsyncIterator[tuple[RestoreInspectionRepository, str]]:
    async with engine.connect() as original:
        connection = await original.execution_options(isolation_level="REPEATABLE READ")
        async with connection.begin():
            await connection.execute(text("SET TRANSACTION READ ONLY"))
            repo = RestoreInspectionRepository(connection, expected)
            await repo.configure()
            await connection.exec_driver_sql(LOCK_QUERY)
            await repo.verify_catalog()
            await repo.identity()
            await repo.invariants()
            snapshot = (
                await connection.execute(text("SELECT pg_catalog.pg_export_snapshot()"))
            ).scalar_one()
            require(isinstance(snapshot, str) and len(snapshot) <= 128, "snapshot_id")
            yield repo, snapshot
            # Fresh connection sees concurrent DDL committed after our snapshot;
            # don't label an old snapshot with a new schema. Snapshot lock remains
            # held until both dump and content oracle have completed.
            async with engine.connect() as fresh, fresh.begin():
                other = RestoreInspectionRepository(fresh, expected)
                await other.configure()
                await other.verify_catalog()
