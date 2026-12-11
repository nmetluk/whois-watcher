"""Private PG16 metadata profile; no portfolio/user/cache payload is inspected."""

import hashlib
import json

from sqlalchemy import text, update

# Generated from the accepted migration chain on owned PG16; regression verifies it.
from scripts.release_lib.schema import PROFILE_DIGEST
from src.db.models import DNSCache, EmailIntelCache, SSLCache, WhoisCache
from src.db.repositories.base import BaseRepository
from src.db.repositories.release_operational import CLEARED_QUERY, IDENTITY_QUERY, PROFILE_QUERY


class ReleaseStatusRepository(BaseRepository):
    async def fingerprint(self) -> str:
        value: object = (await self.session.execute(text(PROFILE_QUERY))).scalar_one()
        raw = json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
        )
        return "sha256:" + hashlib.sha256(raw.encode()).hexdigest()

    async def verify(self, expected: str) -> bool:
        heads = (
            (await self.session.execute(text("SELECT version_num FROM alembic_version")))
            .scalars()
            .all()
        )
        return list(heads) == [expected] and await self.fingerprint() == PROFILE_DIGEST

    async def invalidate_freshness(self) -> None:
        """ADR048 metadata only; caller owns stopped-writer gate and transaction."""
        for model in (WhoisCache, DNSCache, SSLCache):
            await self.session.execute(update(model).values(last_result_code=None))
        await self.session.execute(
            update(EmailIntelCache).values(last_result_code=None, last_attempt_at=None)
        )

    async def freshness_cleared(self) -> bool:
        value = await self.session.execute(text(CLEARED_QUERY))
        return value.scalar_one() is True

    async def database_identity(self) -> dict[str, str]:
        value = (await self.session.execute(text(IDENTITY_QUERY))).one()
        return {"cluster": value[0], "name": value[1], "head": value[2]}
