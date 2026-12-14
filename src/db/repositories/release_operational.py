"""Stdlib-only private operational repository shared by async probe and Linux agent.

No import of application/session packages: the reviewed private agent loads this
fixed file by path so it does not require the Python runtime dependency graph.
"""

from __future__ import annotations

import json
from collections.abc import Callable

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
   (c.relname IN ('whois_check_intents','whois_check_download_batches','domain_change_events','domain_change_recipients') OR
    (c.relname IN ('whois_cache','dns_cache','ssl_cache','email_intel_cache')
     AND a.attname IN ('last_result_code','observation_generation','observation_issued','observation_accepted')) OR
    (c.relname='email_intel_cache' AND a.attname='last_attempt_at'))
 ),
 'constraints', (
  SELECT jsonb_agg(jsonb_build_array(c.relname,k.conname,k.contype,pg_get_constraintdef(k.oid))
      ORDER BY c.relname,k.conname)
  FROM pg_constraint k JOIN pg_class c ON c.oid=k.conrelid
  JOIN pg_namespace n ON n.oid=c.relnamespace
  WHERE n.nspname='public' AND
   (c.relname IN ('whois_check_intents','whois_check_download_batches','domain_change_events','domain_change_recipients') OR
    (c.relname IN ('whois_cache','dns_cache','ssl_cache','email_intel_cache')
     AND (k.conname LIKE 'ck_%_result_%' OR k.conname LIKE 'ck_%_observation_order')) OR (c.relname='user_domains' AND k.conname='uq_user_domains_id_owner'))
 ),
 'indexes', (
  SELECT jsonb_agg(jsonb_build_array(tablename,indexname,indexdef) ORDER BY tablename,indexname)
  FROM pg_indexes WHERE schemaname='public' AND
      tablename IN ('whois_check_intents','whois_check_download_batches','domain_change_events','domain_change_recipients')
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


class OperationalRepository:
    def __init__(self, executor: Callable[[list[str]], bytes], prefix: list[str]) -> None:
        self.executor, self.prefix = executor, prefix

    def metadata(self) -> dict[str, object]:
        query = (
            "SELECT jsonb_build_object('profile', ("
            + PROFILE_QUERY
            + "), 'database', (SELECT jsonb_build_object('cluster',system_identifier::text,'name',current_database(),'head',(SELECT version_num FROM alembic_version)) FROM pg_control_system()))"
        )
        raw = self.executor(
            [*self.prefix, "--no-psqlrc", "--tuples-only", "--no-align", "--command", query]
        )
        value = json.loads(raw)
        if not isinstance(value, dict) or set(value) != {"profile", "database"}:
            raise ValueError("database_metadata")
        return value

    def freshness_cleared(self) -> bool:
        raw = self.executor(
            [*self.prefix, "--no-psqlrc", "--tuples-only", "--no-align", "--command", CLEARED_QUERY]
        ).strip()
        if raw not in (b"t", b"f"):
            raise ValueError("freshness_metadata")
        return raw == b"t"
