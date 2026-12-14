"""Atomic per-cache reservation and locked acceptance fence (ADR051/R111-01)."""

from uuid import uuid4

from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.db.models import Base, DNSCache, EmailIntelCache, SSLCache, WhoisCache
from src.db.repositories.base import BaseRepository
from src.domain_history.order import ObservationToken
from src.domain_history.vocabulary import Subsystem

Cache = WhoisCache | DNSCache | SSLCache | EmailIntelCache
CacheClass = type[WhoisCache] | type[DNSCache] | type[SSLCache] | type[EmailIntelCache]
CACHE_CLASSES: dict[Subsystem, CacheClass] = {
    "whois": WhoisCache,
    "dns": DNSCache,
    "ssl": SSLCache,
    "email": EmailIntelCache,
}


class ObservationRepository(BaseRepository):
    async def reserve(self, subsystem: Subsystem, domain: str) -> ObservationToken:
        """Caller MUST commit/close this transaction before invoking the network."""
        table = Base.metadata.tables[CACHE_CLASSES[subsystem].__tablename__]
        statement = pg_insert(table).values(
            domain=domain,
            observation_generation=uuid4(),
            observation_issued=1,
            observation_accepted=0,
        )
        returning = statement.on_conflict_do_update(
            index_elements=[table.c.domain],
            set_={
                "observation_generation": func.coalesce(
                    table.c.observation_generation, statement.excluded.observation_generation
                ),
                "observation_issued": table.c.observation_issued + 1,
            },
        ).returning(table.c.observation_generation, table.c.observation_issued)
        row = (await self.session.execute(returning)).one()
        return ObservationToken(subsystem, domain, row[0], row[1], uuid4())

    async def lock_current(self, token: ObservationToken) -> Cache | None:
        """Missing/recreated rows cannot be adopted by a completion."""
        row = await self.session.get(
            CACHE_CLASSES[token.subsystem],
            token.domain,
            with_for_update=True,
            populate_existing=True,
        )
        if row is None:
            return None
        if not isinstance(row, WhoisCache | DNSCache | SSLCache | EmailIntelCache):
            raise ValueError("observation_cache_type")
        if (
            row.observation_generation != token.generation
            or not row.observation_accepted < token.order <= row.observation_issued
        ):
            return None
        return row

    @staticmethod
    def mark_accepted(row: Cache, token: ObservationToken) -> None:
        """Only a still-locked current row, in the cache/history/receipt transaction."""
        if (
            row.domain != token.domain
            or row.observation_generation != token.generation
            or not row.observation_accepted < token.order <= row.observation_issued
        ):
            raise ValueError("observation_stale")
        row.observation_accepted = token.order
