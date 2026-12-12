"""One read-only exported snapshot and fixed full-data backup oracle.

No schema is learned from arbitrary source content: the expected catalog digest
must be the committed, approved synthetic-migration capture.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Literal, Protocol, cast

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from scripts.release_lib.contracts import require
from scripts.release_lib.schema import PROFILE_DIGEST
from src.db.repositories.release_operational import PROFILE_QUERY
from src.db.repositories.restore_inspection_sql import (
    CATALOG_QUERY,
    IDENTITY_QUERY,
    INVARIANTS_QUERY,
    LOCK_QUERY,
    RELATIONS,
    SEQUENCE_TABLES,
    SESSION_SETTINGS,
    copy_query,
    sequence_query,
)
from src.services.restore_contracts import SnapshotIdentity
from src.services.restore_io import owned_task, owned_thread
from src.services.restore_oracle import CopyOracle, OracleBudget, TableOracle
from src.services.restore_schema import SchemaReference, catalog_digest


class CopyConnection(Protocol):
    async def copy_from_query(
        self,
        query: str,
        *,
        output: Callable[[bytes], Awaitable[None]],
        format: str,
    ) -> str: ...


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
        # Existing049's deparser uses visible public names and the PG default
        # interval rendering. Its pacing CHECK contains a one-second interval.
        # Restore these metadata-only contexts, not the unchanged signature;
        # full row COPY always returns to its explicit serializer settings.
        await self.connection.execute(text("SET LOCAL search_path=pg_catalog,public"))
        await self.connection.execute(text("SET LOCAL IntervalStyle=postgres"))
        try:
            value: object = (await self.connection.exec_driver_sql(PROFILE_QUERY)).scalar_one()
        finally:
            await self.connection.execute(text("SET LOCAL search_path=pg_catalog"))
            await self.connection.execute(text("SET LOCAL IntervalStyle=iso_8601"))
        actual = await owned_thread(catalog_digest, value)
        require(actual == PROFILE_DIGEST, "operational_profile")
        return actual

    async def invariants(self) -> None:
        result = (await self.connection.exec_driver_sql(INVARIANTS_QUERY)).scalar_one()
        require(result is True, "data_invariants")
        for name in SEQUENCE_TABLES:
            valid = (await self.connection.exec_driver_sql(sequence_query(name))).scalar_one()
            require(valid is True, "sequence_high_water")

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
async def _read_connection(
    engine: AsyncEngine, isolation: Literal["REPEATABLE READ", "READ COMMITTED"]
) -> AsyncIterator[AsyncConnection]:
    # Capture the actual connection before its first await. A cancelled connect
    # cannot lose a late pool checkout; close and pool return are actually joined.
    original = engine.connect()
    try:
        await owned_task(asyncio.create_task(original.start()))
        connection = await original.execution_options(isolation_level=isolation)
        transaction = connection.begin()
        await owned_task(asyncio.create_task(transaction.start()))
        await connection.execute(text("SET TRANSACTION READ ONLY"))
        yield connection
    finally:
        await owned_task(asyncio.create_task(original.close()))


@asynccontextmanager
async def exported_snapshot(
    engine: AsyncEngine,
    expected: SchemaReference,
) -> AsyncIterator[tuple[RestoreInspectionRepository, str]]:
    async with _read_connection(engine, "REPEATABLE READ") as connection:
        repo = RestoreInspectionRepository(connection, expected)
        await repo.configure()
        await connection.exec_driver_sql(LOCK_QUERY)
        await repo.identity()
        await repo.verify_catalog()
        await repo.invariants()
        snapshot = (
            await connection.execute(text("SELECT pg_catalog.pg_export_snapshot()"))
        ).scalar_one()
        require(isinstance(snapshot, str) and len(snapshot) <= 128, "snapshot_id")
        yield repo, snapshot
    # Dump and oracle have both finished before the exporter is released. The
    # post-check uses a NEW transaction after returning that connection to the
    # borrowed pool, so a one-connection pool cannot wait on itself.
    async with _read_connection(engine, "READ COMMITTED") as fresh:
        other = RestoreInspectionRepository(fresh, expected)
        await other.configure()
        await other.verify_catalog()
