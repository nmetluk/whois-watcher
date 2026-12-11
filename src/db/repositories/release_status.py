"""Private PG16 metadata profile; no portfolio/user/cache payload is inspected."""

import hashlib
import json

from sqlalchemy import text, update

# Generated from the accepted migration chain on owned PG16; regression verifies it.
from scripts.release_lib.schema import PROFILE_DIGEST
from src.db.models import DNSCache, EmailIntelCache, SSLCache, WhoisCache
from src.db.repositories.base import BaseRepository

PROFILE_QUERY = """
SELECT jsonb_build_object(
 'columns', (
  SELECT jsonb_agg(jsonb_build_array(c.relname,a.attname,
      format_type(a.atttypid,a.atttypmod),a.attnotnull,pg_get_expr(d.adbin,d.adrelid))
      ORDER BY c.relname,a.attname)
  FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
  JOIN pg_attribute a ON a.attrelid=c.oid
  LEFT JOIN pg_attrdef d ON d.adrelid=c.oid AND d.adnum=a.attnum
  WHERE n.nspname='public' AND a.attnum>0 AND NOT a.attisdropped AND
   (c.relname IN ('whois_check_intents','whois_check_download_batches') OR
    (c.relname IN ('whois_cache','dns_cache','ssl_cache','email_intel_cache')
     AND a.attname='last_result_code') OR
    (c.relname='email_intel_cache' AND a.attname='last_attempt_at'))
 ),
 'constraints', (
  SELECT jsonb_agg(jsonb_build_array(c.relname,k.conname,k.contype,pg_get_constraintdef(k.oid))
      ORDER BY c.relname,k.conname)
  FROM pg_constraint k JOIN pg_class c ON c.oid=k.conrelid
  JOIN pg_namespace n ON n.oid=c.relnamespace
  WHERE n.nspname='public' AND
   (c.relname IN ('whois_check_intents','whois_check_download_batches') OR
    (c.relname IN ('whois_cache','dns_cache','ssl_cache','email_intel_cache')
     AND k.conname LIKE 'ck_%_result_%'))
 ),
 'indexes', (
  SELECT jsonb_agg(jsonb_build_array(tablename,indexname,indexdef) ORDER BY tablename,indexname)
  FROM pg_indexes WHERE schemaname='public' AND
      tablename IN ('whois_check_intents','whois_check_download_batches')
 ))
"""


CLEARED_QUERY = """
SELECT NOT EXISTS(SELECT 1 FROM whois_cache WHERE last_result_code IS NOT NULL)
   AND NOT EXISTS(SELECT 1 FROM dns_cache WHERE last_result_code IS NOT NULL)
   AND NOT EXISTS(SELECT 1 FROM ssl_cache WHERE last_result_code IS NOT NULL)
   AND NOT EXISTS(SELECT 1 FROM email_intel_cache
       WHERE last_result_code IS NOT NULL OR last_attempt_at IS NOT NULL)
"""
IDENTITY_QUERY = """
SELECT system_identifier::text, current_database(),
       (SELECT version_num FROM alembic_version)
FROM pg_control_system()
"""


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
