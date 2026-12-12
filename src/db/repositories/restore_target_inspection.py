"""Private target reads through the fixed PG CLI transport, never caller SQL.

This file is loaded by the private agent without application package exports.
Every observation opens a new read-only psql connection after pg_restore exits.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from typing import Protocol

from scripts.release_lib.contracts import require, unique
from src.services.restore_contracts import CompletedArchive, PhysicalIdentity, TargetIdentity
from src.services.restore_io import owned_thread
from src.services.restore_oracle import CopyOracle, OracleBudget, TableOracle
from src.services.restore_schema import SchemaReference, catalog_digest
from src.utils.restore_sql import (
    CATALOG_QUERY,
    CLUSTER_QUERY,
    IDENTITY_QUERY,
    INVARIANTS_QUERY,
    RELATIONS,
    SEQUENCE_TABLES,
    copy_query,
    inspection_script,
    sequence_query,
)


class InspectionTransport(Protocol):
    async def sql(
        self,
        script: bytes,
        sink: Callable[[bytes], Awaitable[None]] | None = None,
        cap: int = 65536,
    ) -> bytes: ...


class TargetInspectionRepository:
    def __init__(self, transport: InspectionTransport, expected: SchemaReference) -> None:
        self.transport, self.expected = transport, expected

    async def _json(self, query: str) -> object:
        raw = await self.transport.sql(inspection_script(query))
        require(len(raw) <= 65536, "inspection_metadata_limit")
        return json.loads(raw, object_pairs_hook=unique)

    async def physical_identity(self) -> PhysicalIdentity:
        return PhysicalIdentity.read(await self._json(CLUSTER_QUERY))

    async def catalog(self) -> str:
        actual = await owned_thread(catalog_digest, await self._json(CATALOG_QUERY))
        require(actual == self.expected.catalog, "schema_profile")
        return actual

    async def invariants(self) -> None:
        require(
            (await self.transport.sql(inspection_script(INVARIANTS_QUERY))).strip() == b"t",
            "data_invariants",
        )
        for name in SEQUENCE_TABLES:
            require(
                (await self.transport.sql(inspection_script(sequence_query(name)))).strip() == b"t",
                "sequence_high_water",
            )

    async def oracle(self, key: bytes, budget: OracleBudget) -> tuple[TableOracle, ...]:
        values = []
        async with asyncio.timeout(60):
            for table, _, _ in RELATIONS:
                parser = CopyOracle("public." + table, self.expected.catalog, key, budget)

                async def consume(chunk: bytes, stream: CopyOracle = parser) -> None:
                    await owned_thread(stream.feed, chunk)

                # This is bounded data, not <=64KiB JSON metadata. Each table
                # receives only the remaining shared target-side byte budget.
                remaining = budget.max_bytes - budget.used_bytes
                require(remaining >= 21, "oracle_byte_limit")
                await self.transport.sql(
                    inspection_script(copy_query(table), binary=True), sink=consume, cap=remaining
                )
                values.append(await owned_thread(parser.finish))
        return tuple(values)

    async def verify(
        self, source: CompletedArchive, key: bytes, before: PhysicalIdentity, budget: OracleBudget
    ) -> TargetIdentity:
        source.validate()
        require(source.schema == self.expected.catalog, "source_schema_profile")
        target = TargetIdentity.read(await self._json(IDENTITY_QUERY))
        require(
            target.cluster == before.cluster
            and target.database == before.database
            and target.cluster != source.database.cluster,
            "independent_cluster",
        )
        await self.catalog()
        await self.invariants()
        values = await self.oracle(key, budget)
        require(values == source.tables, "data_oracle_mismatch")
        # A fresh metadata connection also detects schema changes during inspection.
        await self.catalog()
        return target
