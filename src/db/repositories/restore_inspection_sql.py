"""Fixed approved restore repository SQL; stdlib-only for private-agent reuse.

Column/type/schema hash is independently captured from the approved synthetic
migration baseline. Never derive SQL/allowed objects from a caller/source dump.
"""

from __future__ import annotations

HEAD = "20261214_domain_history"
SERVER_VERSION = 160016
# Logical pg_dump/restore does not preserve holes in pg_attribute.attnum after
# DROP COLUMN. Compare the ordinal of every visible column, retaining its exact
# relative order; raw attnum is still used for catalog joins, never identity.
_CATALOG_DETAIL = """
SELECT jsonb_build_object(
 'relations',(SELECT jsonb_agg(jsonb_build_array(c.relname,c.relkind,c.relrowsecurity,
   c.relforcerowsecurity) ORDER BY c.relname)
   FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
   WHERE n.nspname='public' AND c.relkind NOT IN ('i','S','t')),
 'columns',(SELECT jsonb_agg(jsonb_build_array(c.relname,a.visible_ordinal,a.attname,
   format_type(a.atttypid,a.atttypmod),a.attnotnull,a.attidentity,a.attgenerated,
   pg_get_expr(d.adbin,d.adrelid),co.collname,tn.nspname,t.typname,t.typtype)
   ORDER BY c.relname,a.attnum)
   FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
   JOIN (SELECT *,row_number() OVER (PARTITION BY attrelid ORDER BY attnum)
     AS visible_ordinal FROM pg_attribute WHERE attnum>0 AND NOT attisdropped)
     a ON a.attrelid=c.oid
   JOIN pg_type t ON t.oid=a.atttypid JOIN pg_namespace tn ON tn.oid=t.typnamespace
   LEFT JOIN pg_attrdef d ON d.adrelid=c.oid AND d.adnum=a.attnum
   LEFT JOIN pg_collation co ON co.oid=a.attcollation
   WHERE n.nspname='public' AND a.attnum>0 AND NOT a.attisdropped),
 'constraints',(SELECT jsonb_agg(jsonb_build_array(c.relname,k.conname,k.contype,
   pg_get_constraintdef(k.oid),k.convalidated,k.condeferrable,k.condeferred)
   ORDER BY c.relname,k.conname)
   FROM pg_constraint k JOIN pg_class c ON c.oid=k.conrelid
   JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public'),
 'indexes',(SELECT jsonb_agg(jsonb_build_array(t.relname,c.relname,
   pg_get_indexdef(c.oid),i.indisvalid,i.indisready) ORDER BY t.relname,c.relname)
   FROM pg_index i JOIN pg_class c ON c.oid=i.indexrelid
   JOIN pg_class t ON t.oid=i.indrelid JOIN pg_namespace n ON n.oid=t.relnamespace
   WHERE n.nspname='public'),
 'sequences',(SELECT jsonb_agg(jsonb_build_array(c.relname,format_type(s.seqtypid,NULL),
   s.seqstart,s.seqincrement,s.seqmax,s.seqmin,s.seqcache,s.seqcycle)
   ORDER BY c.relname) FROM pg_sequence s JOIN pg_class c ON c.oid=s.seqrelid
   JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public'),
 'functions',(SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
   WHERE n.nspname='public'),
 'triggers',(SELECT count(*) FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
   JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND NOT t.tgisinternal),
 'extensions',(SELECT jsonb_agg(extname ORDER BY extname) FROM pg_extension),
 'schemas',(SELECT jsonb_agg(nspname ORDER BY nspname) FROM pg_namespace
   WHERE nspname !~ '^pg_' AND nspname <> 'information_schema'),
 'sequence_ownership',(SELECT jsonb_agg(jsonb_build_array(s.relname,n.nspname,t.relname,
   a.attname,d.deptype) ORDER BY s.relname,n.nspname,t.relname,a.attname)
   FROM pg_depend d JOIN pg_class s ON s.oid=d.objid
   JOIN pg_namespace sn ON sn.oid=s.relnamespace
   JOIN pg_class t ON t.oid=d.refobjid JOIN pg_namespace n ON n.oid=t.relnamespace
   JOIN pg_attribute a ON a.attrelid=t.oid AND a.attnum=d.refobjsubid
   WHERE sn.nspname='public' AND s.relkind='S' AND d.classid='pg_class'::regclass
     AND d.refclassid='pg_class'::regclass AND d.deptype IN ('a','i')),
 'nonrow_types',(SELECT jsonb_agg(jsonb_build_array(t.typname,t.typtype) ORDER BY t.typname)
   FROM pg_type t JOIN pg_namespace n ON n.oid=t.typnamespace
   WHERE n.nspname='public' AND t.typrelid=0 AND t.typelem=0),
 'casts',(SELECT jsonb_agg(jsonb_build_array(format_type(c.castsource,NULL),
   format_type(c.casttarget,NULL),c.castfunc::regprocedure::text,c.castcontext,c.castmethod)
   ORDER BY format_type(c.castsource,NULL),format_type(c.casttarget,NULL)) FROM pg_cast c),
 'event_triggers',(SELECT count(*) FROM pg_event_trigger),
 'large_objects',(SELECT count(*) FROM pg_largeobject_metadata),
 'security_labels',(SELECT count(*) FROM pg_seclabel),
 'policies',(SELECT count(*) FROM pg_policy),
 'inheritance',(SELECT count(*) FROM pg_inherits i
   JOIN pg_class c ON c.oid=i.inhrelid JOIN pg_namespace n ON n.oid=c.relnamespace
   WHERE n.nspname='public'),
 'extended_statistics',(SELECT count(*) FROM pg_statistic_ext s
   JOIN pg_namespace n ON n.oid=s.stxnamespace WHERE n.nspname='public'),
 'languages',(SELECT jsonb_agg(jsonb_build_array(lanname,lanpltrusted,
   lanplcallfoid::regprocedure::text,laninline::regprocedure::text,lanvalidator::regprocedure::text)
   ORDER BY lanname) FROM pg_language),
 'public_operators',(SELECT count(*) FROM pg_operator o JOIN pg_namespace n ON n.oid=o.oprnamespace WHERE n.nspname='public'),
 'public_collations',(SELECT count(*) FROM pg_collation c JOIN pg_namespace n ON n.oid=c.collnamespace WHERE n.nspname='public'),
 'public_rules',(SELECT count(*) FROM pg_rewrite r JOIN pg_class c ON c.oid=r.ev_class JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public'),
 'foreign_servers',(SELECT count(*) FROM pg_foreign_server),
 'foreign_wrappers',(SELECT count(*) FROM pg_foreign_data_wrapper),
 'publications',(SELECT count(*) FROM pg_publication),
 'subscriptions',(SELECT count(*) FROM pg_subscription),
 'public_textsearch',jsonb_build_array(
   (SELECT count(*) FROM pg_ts_config c JOIN pg_namespace n ON n.oid=c.cfgnamespace WHERE n.nspname='public'),
   (SELECT count(*) FROM pg_ts_dict d JOIN pg_namespace n ON n.oid=d.dictnamespace WHERE n.nspname='public'),
   (SELECT count(*) FROM pg_ts_parser p JOIN pg_namespace n ON n.oid=p.prsnamespace WHERE n.nspname='public'),
   (SELECT count(*) FROM pg_ts_template t JOIN pg_namespace n ON n.oid=t.tmplnamespace WHERE n.nspname='public')))
"""
# PG16 can reparse its own dump definitions into different deparser spellings.
# These TWO exact pairs were observed in the approved fresh-migration/native
# restore, and independently matched by JSON-string SHA256 and length. They
# describe the same immutable expressions. Unknown definitions remain verbatim;
# every other field (including validity/deferrability and index flags) remains
# part of the full signature. No general SQL/whitespace/cast rewriting.
PG16_EQUIVALENT_DEFINITIONS: tuple[tuple[str, str, str, int, str, str], ...] = (
    (
        "constraints",
        "whois_check_intents",
        "ck_intent_target",
        3,
        "CHECK ((((octet_length(target_domain) >= 1) AND (octet_length(target_domain) <= 253)) AND (target_domain ~ '^[a-z0-9.-]+$'::text)))",
        "CHECK (((octet_length(target_domain) >= 1) AND (octet_length(target_domain) <= 253) AND (target_domain ~ '^[a-z0-9.-]+$'::text)))",
    ),
    (
        "indexes",
        "system_events",
        "ix_system_events_severity_created",
        2,
        "CREATE INDEX ix_system_events_severity_created ON public.system_events USING btree (severity, created_at) WHERE ((severity)::text = ANY ((ARRAY['error'::character varying, 'critical'::character varying])::text[]))",
        "CREATE INDEX ix_system_events_severity_created ON public.system_events USING btree (severity, created_at) WHERE ((severity)::text = ANY (ARRAY[('error'::character varying)::text, ('critical'::character varying)::text]))",
    ),
)


def _literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


_LOGICAL_CATALOG_DETAIL = (
    "SELECT catalog.data || jsonb_build_object("
    + ",".join(
        _literal(section)
        + ",(SELECT jsonb_agg(CASE WHEN obj->>0="
        + _literal(table)
        + " AND obj->>1="
        + _literal(name)
        + " AND obj->>"
        + str(index)
        + " IN ("
        + _literal(source)
        + ","
        + _literal(restored)
        + ") THEN "
        + "jsonb_set(obj,'{"
        + str(index)
        + "}',to_jsonb("
        + _literal(source)
        + "::text)) ELSE obj END ORDER BY obj->>0,obj->>1) "
        + "FROM jsonb_array_elements(COALESCE(NULLIF(catalog.data->"
        + _literal(section)
        + ",'null'::jsonb),'[]'::jsonb)) AS objects(obj))"
        for section, table, name, index, source, restored in PG16_EQUIVALENT_DEFINITIONS
    )
    + ") AS data FROM ("
    + _CATALOG_DETAIL
    + ") AS catalog(data)"
)

# SHA256 of each complete fixed section keeps the wire metadata below64KiB
# without dropping metadata, truncation or arbitrary-source schema learning.
# Core PG16 sha256(bytea), no pgcrypto extension:
# https://www.postgresql.org/docs/16/functions-binarystring.html
CATALOG_QUERY = (
    "SELECT jsonb_object_agg(key,jsonb_build_object('type',jsonb_typeof(value),'count',"
    "CASE WHEN jsonb_typeof(value)='array' THEN jsonb_array_length(value) "
    "WHEN value='null'::jsonb THEN 0 ELSE 1 END,'sha256',"
    "encode(sha256(convert_to(value::text,'UTF8')),'hex')) ORDER BY key) "
    "FROM ("
    + _LOGICAL_CATALOG_DETAIL
    + ") AS catalog(data) CROSS JOIN LATERAL jsonb_each(catalog.data)"
)

# Fixed read-only diagnostics for the approved synthetic fidelity rehearsal.
# No expressions/row data leave PG: identify each logical object and hash its
# definition separately from the other already-checked catalog fields.
CATALOG_OBJECT_QUERY = (
    "SELECT jsonb_build_object("
    + ",".join(
        "'" + section + "',(SELECT jsonb_agg(jsonb_build_array(obj->>0,obj->>1,"
        "encode(sha256(convert_to((obj->" + str(index) + ")::text,'UTF8')),'hex'),"
        "encode(sha256(convert_to((obj-" + str(index) + ")::text,'UTF8')),'hex'),"
        "length(obj->>" + str(index) + ")) ORDER BY obj->>0,obj->>1) "
        "FROM jsonb_array_elements(COALESCE(NULLIF(data->'"
        + section
        + "','null'::jsonb),'[]'::jsonb)) AS objects(obj))"
        for section, index in (("constraints", 3), ("indexes", 2))
    )
    + ") FROM ("
    + _CATALOG_DETAIL
    + ") AS catalog(data)"
)

IDENTITY_QUERY = """
SELECT jsonb_build_object('cluster',system_identifier::text,'database',current_database(),
 'version',current_setting('server_version_num')::integer,
 'encoding',pg_encoding_to_char(d.encoding),'collate',d.datcollate,'ctype',d.datctype,
 'provider',d.datlocprovider,'locale_version',d.datcollversion,
 'head',(SELECT version_num FROM public.alembic_version),
 'size',pg_database_size(current_database()))
FROM pg_control_system(),pg_database d WHERE d.datname=current_database()
"""
CLUSTER_QUERY = """
SELECT jsonb_build_object('cluster',system_identifier::text,'database',current_database(),
 'version',current_setting('server_version_num')::integer,
 'encoding',pg_encoding_to_char(d.encoding),'collate',d.datcollate,'ctype',d.datctype,
 'provider',d.datlocprovider,'locale_version',d.datcollversion)
FROM pg_control_system(),pg_database d WHERE d.datname=current_database()
"""
SESSION_SETTINGS: tuple[tuple[str, str], ...] = (
    ("client_encoding", "UTF8"),
    ("TimeZone", "UTC"),
    ("DateStyle", "ISO, YMD"),
    ("IntervalStyle", "iso_8601"),
    ("extra_float_digits", "3"),
    ("bytea_output", "hex"),
    ("lc_numeric", "C"),
    ("lc_monetary", "C"),
    ("lc_time", "C"),
    ("standard_conforming_strings", "on"),
    ("row_security", "off"),
    ("search_path", "pg_catalog"),
)

# Literal table/column/PK order, reviewed against ORM and real migration profile.
RELATIONS: tuple[tuple[str, tuple[str, ...], tuple[str, ...]], ...] = (
    (
        "alembic_version",
        ("version_num",),
        ('"version_num" COLLATE pg_catalog."C" ASC NULLS FIRST',),
    ),
    (
        "audit_log",
        ("id", "created_at", "level", "category", "actor", "message", "context"),
        ('"id" ASC NULLS FIRST',),
    ),
    (
        "dns_cache",
        (
            "last_result_code",
            "domain",
            "last_checked_at",
            "last_successful_check_at",
            "next_check_at",
            "last_changed_at",
            "a_records",
            "aaaa_records",
            "ns_records",
            "asn_set",
            "resolution_state",
            "is_reachable",
            "resolver_used",
            "ns_mismatch_active",
            "fail_count",
            "last_error",
            "observation_generation",
            "observation_issued",
            "observation_accepted",
        ),
        ('"domain" COLLATE pg_catalog."C" ASC NULLS FIRST',),
    ),
    (
        "domain_change_events",
        (
            "id",
            "observation_id",
            "schema_version",
            "subsystem",
            "kind",
            "target_domain",
            "scope",
            "cache_generation",
            "observation_order",
            "detected_at",
            "previous_observed_at",
            "recorded_at",
            "producer",
            "source_code",
            "payload",
        ),
        ('"id" ASC NULLS FIRST',),
    ),
    (
        "domain_change_recipients",
        (
            "id",
            "event_id",
            "user_domain_id",
            "user_id",
            "recorded_at",
            "subsystem",
            "queue_state",
            "delivery_state",
            "reason",
            "attempt_token",
            "started_at",
            "finished_at",
            "accepted_at",
            "telegram_message_id",
            "error_code",
        ),
        ('"id" ASC NULLS FIRST',),
    ),
    (
        "domain_changes",
        ("id", "domain", "change_type", "old_value", "new_value", "detected_at"),
        ('"id" ASC NULLS FIRST',),
    ),
    (
        "domain_group",
        ("id", "user_id", "name", "kind", "color", "icon", "created_at"),
        ('"id" ASC NULLS FIRST',),
    ),
    (
        "email_deep_cache",
        (
            "domain",
            "spf",
            "mta_sts",
            "tls_rpt",
            "dane",
            "bimi",
            "fetched_at",
            "next_check_at",
            "is_reachable",
            "fail_count",
            "last_error",
        ),
        ('"domain" COLLATE pg_catalog."C" ASC NULLS FIRST',),
    ),
    (
        "email_intel_cache",
        (
            "last_result_code",
            "last_attempt_at",
            "domain",
            "fetched_at",
            "last_successful_check_at",
            "next_check_at",
            "is_reachable",
            "mx_records",
            "spf_record",
            "spf_mode",
            "dmarc_policy",
            "dmarc_subpolicy",
            "dmarc_pct",
            "dkim_selectors",
            "fail_count",
            "last_error",
            "observation_generation",
            "observation_issued",
            "observation_accepted",
        ),
        ('"domain" COLLATE pg_catalog."C" ASC NULLS FIRST',),
    ),
    (
        "sent_notifications",
        ("id", "user_id", "domain", "notification_type", "days_before", "expires_at", "sent_at"),
        ('"id" ASC NULLS FIRST',),
    ),
    (
        "ssl_cache",
        (
            "last_result_code",
            "domain",
            "last_checked_at",
            "last_successful_check_at",
            "next_check_at",
            "is_reachable",
            "has_certificate",
            "not_before",
            "not_after",
            "issuer_cn",
            "issuer_o",
            "subject_cn",
            "subject_alt_names",
            "serial_number",
            "fingerprint_sha256",
            "signature_algorithm",
            "fail_count",
            "last_error",
            "observation_generation",
            "observation_issued",
            "observation_accepted",
        ),
        ('"domain" COLLATE pg_catalog."C" ASC NULLS FIRST',),
    ),
    (
        "subdomain_enum_cache",
        (
            "registrable_domain",
            "subdomains",
            "fetched_at",
            "next_check_at",
            "is_reachable",
            "fail_count",
            "last_error",
        ),
        ('"registrable_domain" COLLATE pg_catalog."C" ASC NULLS FIRST',),
    ),
    (
        "system_events",
        ("id", "event_type", "severity", "details", "created_at"),
        ('"id" ASC NULLS FIRST',),
    ),
    (
        "user_domain_group",
        ("user_domain_id", "group_id"),
        ('"user_domain_id" ASC NULLS FIRST', '"group_id" ASC NULLS FIRST'),
    ),
    (
        "user_domains",
        (
            "id",
            "user_id",
            "domain",
            "registrable_domain",
            "is_subdomain",
            "notify_days",
            "notify_expiry",
            "notify_ns_change",
            "notify_registrar_change",
            "notify_status_change",
            "notify_registrant_change",
            "notify_problem",
            "is_muted",
            "track_ssl",
            "notify_ssl_expiry",
            "notify_ssl_change_issuer",
            "notify_ssl_days_override",
            "track_dns",
            "notify_dns_a_change",
            "notify_dns_aaaa_change",
            "mute_ip_same_ns",
            "notify_dns_ns_change",
            "notify_dns_unreachable",
            "track_email",
            "notify_email_change",
            "track_subdomains",
            "notify_subdomain_new",
            "notify_subdomain_removed",
            "subdomain_check_interval_override",
            "last_problem_notified_at",
            "note",
            "added_at",
        ),
        ('"id" ASC NULLS FIRST',),
    ),
    (
        "users",
        (
            "id",
            "telegram_id",
            "username",
            "language",
            "timezone",
            "notify_days",
            "notify_at_hour",
            "notify_ssl_days_before",
            "subdomain_check_interval_days",
            "created_at",
            "last_active_at",
            "is_blocked",
        ),
        ('"id" ASC NULLS FIRST',),
    ),
    (
        "whois_cache",
        (
            "last_result_code",
            "domain",
            "expires_at",
            "created_at_registrar",
            "updated_at_registrar",
            "registrar",
            "status",
            "name_servers",
            "raw_data",
            "registrant_name",
            "registrant_org",
            "registrant_country",
            "registrant_email",
            "registrant_is_redacted",
            "contacts_data",
            "fetched_at",
            "last_successful_fetch_at",
            "next_check_at",
            "fail_count",
            "last_error",
            "observation_generation",
            "observation_issued",
            "observation_accepted",
        ),
        ('"domain" COLLATE pg_catalog."C" ASC NULLS FIRST',),
    ),
    (
        "whois_check_download_batches",
        (
            "id",
            "initial_count",
            "created_at",
            "next_ordinal",
            "accepted_count",
            "anchor_at",
            "anchor_ordinal",
            "last_eligible_at",
            "last_ordinal",
            "next_attempt_at",
            "lease_token",
            "lease_until",
            "initial_done_at",
        ),
        ('"id" ASC NULLS FIRST',),
    ),
    (
        "whois_check_intents",
        (
            "id",
            "tracked_id",
            "wishlist_id",
            "target_domain",
            "download_batch_id",
            "download_batch_size",
            "download_ordinal",
            "dispatch_eligible_at",
            "initial_eligible_at",
            "source",
            "state",
            "dispatch_epoch",
            "attempts",
            "created_at",
            "next_attempt_at",
            "lease_token",
            "lease_until",
            "finished_at",
            "outcome",
            "last_error_code",
        ),
        ('"id" ASC NULLS FIRST',),
    ),
    (
        "wishlist",
        (
            "id",
            "user_id",
            "domain",
            "registrable_domain",
            "is_subdomain",
            "added_at",
            "last_notified_at",
        ),
        ('"id" ASC NULLS FIRST',),
    ),
)


def copy_query(table: str) -> str:
    for name, columns, order in RELATIONS:
        if table == name:
            projection = ",".join('"' + c + '"' for c in columns)
            return (
                "SELECT pg_catalog.row_to_json(r, false)::text FROM (SELECT "
                + projection
                + ' FROM public."'
                + name
                + '" ORDER BY '
                + ",".join(order)
                + ") AS r"
            )
    raise ValueError("unsupported_relation")


LOCK_QUERY = (
    "LOCK TABLE " + ",".join('public."' + t[0] + '"' for t in RELATIONS) + " IN ACCESS SHARE MODE"
)
INVARIANTS_QUERY = "SELECT NOT EXISTS(SELECT 1 FROM public.\"dns_cache\" WHERE (last_result_code <> 'ok' OR last_successful_check_at IS NOT NULL) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"dns_cache\" WHERE (last_result_code IN ('ok','partial','invalid_domain','nxdomain','no_records','timeout','servfail','resolver_unreachable','disabled','internal_error')) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"dns_cache\" WHERE (last_result_code IS NULL OR last_checked_at IS NOT NULL) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"domain_group\" c WHERE c.\"user_id\" IS NOT NULL AND NOT EXISTS(SELECT 1 FROM public.\"users\" p WHERE c.\"user_id\"=p.\"id\")) AND NOT EXISTS(SELECT 1 FROM public.\"email_intel_cache\" WHERE (last_result_code IS NULL OR last_attempt_at IS NOT NULL) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"email_intel_cache\" WHERE (last_result_code <> 'ok' OR last_successful_check_at IS NOT NULL) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"email_intel_cache\" WHERE ((last_result_code IS NULL) = (last_attempt_at IS NULL)) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"email_intel_cache\" WHERE (last_result_code IN ('ok','partial','nxdomain','dns_unreachable','timeout','dns_error','parser_error','internal_error')) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"sent_notifications\" c WHERE c.\"user_id\" IS NOT NULL AND NOT EXISTS(SELECT 1 FROM public.\"users\" p WHERE c.\"user_id\"=p.\"id\")) AND NOT EXISTS(SELECT 1 FROM public.\"ssl_cache\" WHERE (last_result_code <> 'ok' OR last_successful_check_at IS NOT NULL) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"ssl_cache\" WHERE (last_result_code IN ('ok','connection_refused','connection_timeout','tls_handshake_failed','no_https','invalid_certificate','internal_error')) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"ssl_cache\" WHERE (last_result_code IS NULL OR last_checked_at IS NOT NULL) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"user_domain_group\" c WHERE c.\"group_id\" IS NOT NULL AND NOT EXISTS(SELECT 1 FROM public.\"domain_group\" p WHERE c.\"group_id\"=p.\"id\")) AND NOT EXISTS(SELECT 1 FROM public.\"user_domain_group\" c WHERE c.\"user_domain_id\" IS NOT NULL AND NOT EXISTS(SELECT 1 FROM public.\"user_domains\" p WHERE c.\"user_domain_id\"=p.\"id\")) AND NOT EXISTS(SELECT 1 FROM public.\"user_domains\" c WHERE c.\"user_id\" IS NOT NULL AND NOT EXISTS(SELECT 1 FROM public.\"users\" p WHERE c.\"user_id\"=p.\"id\")) AND NOT EXISTS(SELECT 1 FROM public.\"whois_cache\" WHERE (last_result_code IS NULL OR fetched_at IS NOT NULL) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"whois_cache\" WHERE (last_result_code <> 'ok' OR last_successful_fetch_at IS NOT NULL) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"whois_cache\" WHERE (last_result_code IN ('ok','timeout','not_found','rate_limited','parse_error','network_error','unavailable','unsupported_tld')) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"whois_check_download_batches\" WHERE (\n        (accepted_count=0 AND num_nonnulls(anchor_at,anchor_ordinal,last_eligible_at,last_ordinal)=0)\n        OR (accepted_count>0 AND num_nonnulls(anchor_at,anchor_ordinal,last_eligible_at,last_ordinal)=4\n            AND 0 <= anchor_ordinal AND anchor_ordinal <= last_ordinal\n            AND last_ordinal < next_ordinal\n            AND last_eligible_at >= anchor_at + (last_ordinal-anchor_ordinal)*interval '1 second'\n            AND accepted_count <= last_ordinal-anchor_ordinal+1)) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"whois_check_download_batches\" WHERE ((next_ordinal < initial_count AND next_attempt_at IS NOT NULL AND initial_done_at IS NULL)\n        OR (next_ordinal=initial_count AND next_attempt_at IS NULL AND initial_done_at IS NOT NULL)) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"whois_check_download_batches\" WHERE ((lease_token IS NULL AND lease_until IS NULL)\n        OR (lease_token IS NOT NULL AND lease_until IS NOT NULL AND next_ordinal < initial_count)) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"whois_check_download_batches\" WHERE (initial_count > 0) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"whois_check_download_batches\" WHERE (0 <= accepted_count AND accepted_count <= next_ordinal AND next_ordinal <= initial_count) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"whois_check_intents\" WHERE (\n        (state IN ('publishing','running') AND lease_token IS NOT NULL AND lease_until IS NOT NULL)\n        OR (state NOT IN ('publishing','running') AND lease_token IS NULL AND lease_until IS NULL)) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"whois_check_intents\" WHERE (\n        (state='completed' AND finished_at IS NOT NULL AND outcome IS NOT NULL)\n        OR (state='canceled' AND finished_at IS NOT NULL AND outcome IS NULL)\n        OR (state IN ('ready','publishing','awaiting_ack','running') AND finished_at IS NULL AND outcome IS NULL)) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"whois_check_intents\" WHERE (source IN (\n        'webapp_add','webapp_import','webapp_wishlist','bot_add','bot_whois_add',\n        'bot_subdomain','bot_subdomain_all','bot_download','bot_wishlist_add',\n        'bot_wishlist_move')) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"whois_check_intents\" WHERE (state IN (\n        'ready','publishing','awaiting_ack','running','completed','canceled')) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"whois_check_intents\" WHERE (dispatch_epoch >= 0) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"whois_check_intents\" WHERE (attempts >= 0) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"whois_check_intents\" WHERE (outcome IN ('lookup_success','lookup_error')) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"whois_check_intents\" WHERE (last_error_code IN (\n        'redis_unavailable','publication_unknown','job_missing',\n        'job_terminal_without_receipt','invalid_job','parent_busy',\n        'worker_lease_expired','invalid_identity')) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"whois_check_intents\" WHERE (\n        (source='bot_download' AND download_batch_id IS NOT NULL\n            AND download_batch_size IS NOT NULL AND download_batch_size > 0\n            AND download_ordinal IS NOT NULL AND 0 <= download_ordinal\n            AND download_ordinal < download_batch_size\n            AND (initial_eligible_at IS NULL OR (dispatch_eligible_at IS NOT NULL AND dispatch_eligible_at=initial_eligible_at))\n            AND (state NOT IN ('awaiting_ack','running','completed') OR initial_eligible_at IS NOT NULL))\n        OR (source<>'bot_download' AND num_nonnulls(download_batch_id,download_batch_size,\n            download_ordinal,dispatch_eligible_at,initial_eligible_at)=0)) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"whois_check_intents\" WHERE (num_nonnulls(tracked_id,wishlist_id)=1) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"whois_check_intents\" WHERE (\n        (wishlist_id IS NOT NULL AND source IN ('webapp_wishlist','bot_wishlist_add'))\n        OR (tracked_id IS NOT NULL AND source IN (\n            'webapp_add','webapp_import','bot_add','bot_whois_add','bot_subdomain',\n            'bot_subdomain_all','bot_download','bot_wishlist_move'))) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"whois_check_intents\" WHERE (\n        octet_length(target_domain) BETWEEN 1 AND 253\n        AND target_domain ~ '^[a-z0-9.-]+$') IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"whois_check_intents\" c WHERE c.\"download_batch_id\" IS NOT NULL AND c.\"download_batch_size\" IS NOT NULL AND NOT EXISTS(SELECT 1 FROM public.\"whois_check_download_batches\" p WHERE c.\"download_batch_id\"=p.\"id\" AND c.\"download_batch_size\"=p.\"initial_count\")) AND NOT EXISTS(SELECT 1 FROM public.\"whois_check_intents\" c WHERE c.\"target_domain\" IS NOT NULL AND NOT EXISTS(SELECT 1 FROM public.\"whois_cache\" p WHERE c.\"target_domain\"=p.\"domain\")) AND NOT EXISTS(SELECT 1 FROM public.\"whois_check_intents\" c WHERE c.\"tracked_id\" IS NOT NULL AND NOT EXISTS(SELECT 1 FROM public.\"user_domains\" p WHERE c.\"tracked_id\"=p.\"id\")) AND NOT EXISTS(SELECT 1 FROM public.\"whois_check_intents\" c WHERE c.\"wishlist_id\" IS NOT NULL AND NOT EXISTS(SELECT 1 FROM public.\"wishlist\" p WHERE c.\"wishlist_id\"=p.\"id\")) AND NOT EXISTS(SELECT 1 FROM public.\"wishlist\" c WHERE c.\"user_id\" IS NOT NULL AND NOT EXISTS(SELECT 1 FROM public.\"users\" p WHERE c.\"user_id\"=p.\"id\")) AND NOT EXISTS(SELECT 1 FROM public.user_domain_group m JOIN public.user_domains d ON d.id=m.user_domain_id JOIN public.domain_group g ON g.id=m.group_id WHERE d.user_id<>g.user_id) AND NOT EXISTS(SELECT 1 FROM public.whois_check_intents i LEFT JOIN public.user_domains d ON i.tracked_id=d.id LEFT JOIN public.wishlist w ON i.wishlist_id=w.id WHERE i.target_domain IS DISTINCT FROM coalesce(d.registrable_domain,w.registrable_domain)) AND NOT EXISTS(SELECT 1 FROM public.\"dns_cache\" WHERE ((observation_generation IS NULL AND observation_issued=0 AND observation_accepted=0)\n OR (observation_generation IS NOT NULL AND observation_issued>=1\n AND observation_accepted>=0 AND observation_accepted<=observation_issued)) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"domain_change_events\" WHERE ((subsystem='whois' AND kind IN ('expires_at','registrar','ns','status','registrant_changed','privacy_changed')) OR (subsystem='dns' AND kind IN ('a_changed','aaaa_changed','ns_changed','ns_mismatch_detected','ns_mismatch_resolved','became_unreachable','became_reachable')) OR (subsystem='ssl' AND kind IN ('certificate_changed','became_unreachable','became_reachable')) OR (subsystem='email' AND kind IN ('mx_changed','spf_changed','dmarc_changed','dkim_changed','became_unreachable','became_reachable'))) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"domain_change_events\" WHERE (observation_order>0) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"domain_change_events\" WHERE (jsonb_typeof(payload)='object') IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"domain_change_events\" WHERE (producer IN ('check_domain','check_dns','check_ssl','check_email_intel')) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"domain_change_events\" WHERE ((subsystem='whois' AND scope='registrable') OR (subsystem IN ('dns','ssl','email') AND scope='original')) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"domain_change_events\" WHERE (source_code IN ('unknown','dns','tls','rdap','whois','proxy_rdap','proxy_whois','proxy_whois_ru','proxy_none')) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"domain_change_events\" WHERE (schema_version=1) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"domain_change_recipients\" WHERE (delivery_state <> 'telegram_accepted' OR (accepted_at IS NOT NULL AND telegram_message_id IS NOT NULL AND telegram_message_id>0 AND finished_at IS NOT NULL)) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"domain_change_recipients\" WHERE (delivery_state='telegram_accepted' OR (accepted_at IS NULL AND telegram_message_id IS NULL)) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"domain_change_recipients\" WHERE ((attempt_token IS NULL) = (started_at IS NULL)) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"domain_change_recipients\" WHERE (delivery_state NOT IN ('unknown','telegram_accepted','rejected') OR attempt_token IS NOT NULL) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"domain_change_recipients\" WHERE (delivery_state IN ('not_requested','awaiting','unknown','telegram_accepted','rejected','suppressed')) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"domain_change_recipients\" WHERE (error_code IN ('mute','toggle','blocked','same_ns','parent_route_not_supported','missing_subscription','provider_forbidden','provider_bad_request','network_unknown','cancelled','commit_unknown','local_render_error','queue_unavailable','queue_unknown','privacy_summary')) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"domain_change_recipients\" WHERE (attempt_token IS NOT NULL OR finished_at IS NULL) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"domain_change_recipients\" WHERE (delivery_state NOT IN ('not_requested','awaiting','suppressed') OR attempt_token IS NULL) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"domain_change_recipients\" WHERE (queue_state IN ('not_requested','pending','job_returned','dedup_unconfirmed','enqueue_failed','enqueue_unknown')) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"domain_change_recipients\" WHERE (reason IN ('mute','toggle','blocked','same_ns','parent_route_not_supported','missing_subscription','provider_forbidden','provider_bad_request','network_unknown','cancelled','commit_unknown','local_render_error','queue_unavailable','queue_unknown','privacy_summary')) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"domain_change_recipients\" WHERE (delivery_state <> 'rejected' OR (reason IS NOT NULL AND finished_at IS NOT NULL)) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"domain_change_recipients\" c WHERE c.\"event_id\" IS NOT NULL AND c.\"recorded_at\" IS NOT NULL AND c.\"subsystem\" IS NOT NULL AND NOT EXISTS(SELECT 1 FROM public.\"domain_change_events\" p WHERE c.\"event_id\"=p.\"id\" AND c.\"recorded_at\"=p.\"recorded_at\" AND c.\"subsystem\"=p.\"subsystem\")) AND NOT EXISTS(SELECT 1 FROM public.\"domain_change_recipients\" c WHERE c.\"user_domain_id\" IS NOT NULL AND c.\"user_id\" IS NOT NULL AND NOT EXISTS(SELECT 1 FROM public.\"user_domains\" p WHERE c.\"user_domain_id\"=p.\"id\" AND c.\"user_id\"=p.\"user_id\")) AND NOT EXISTS(SELECT 1 FROM public.\"email_intel_cache\" WHERE ((observation_generation IS NULL AND observation_issued=0 AND observation_accepted=0)\n OR (observation_generation IS NOT NULL AND observation_issued>=1\n AND observation_accepted>=0 AND observation_accepted<=observation_issued)) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"ssl_cache\" WHERE ((observation_generation IS NULL AND observation_issued=0 AND observation_accepted=0)\n OR (observation_generation IS NOT NULL AND observation_issued>=1\n AND observation_accepted>=0 AND observation_accepted<=observation_issued)) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.\"whois_cache\" WHERE ((observation_generation IS NULL AND observation_issued=0 AND observation_accepted=0)\n OR (observation_generation IS NOT NULL AND observation_issued>=1\n AND observation_accepted>=0 AND observation_accepted<=observation_issued)) IS FALSE) AND NOT EXISTS(SELECT 1 FROM public.domain_change_recipients r\n JOIN public.user_domains u ON u.id=r.user_domain_id AND u.user_id=r.user_id\n JOIN public.domain_change_events e ON e.id=r.event_id\n WHERE (e.subsystem='whois' AND e.target_domain<>u.registrable_domain)\n OR (e.subsystem<>'whois' AND e.target_domain<>u.domain))"
SEQUENCE_TABLES: tuple[str, ...] = (
    "audit_log",
    "domain_changes",
    "domain_group",
    "sent_notifications",
    "system_events",
    "user_domains",
    "users",
    "wishlist",
)


def sequence_query(name: str) -> str:
    if name not in SEQUENCE_TABLES:
        raise ValueError("sequence_not_allowed")
    candidate = (
        "(CASE WHEN is_called THEN last_value::numeric+s.seqincrement ELSE last_value::numeric END)"
    )
    high = '(SELECT max(id)::numeric FROM public."' + name + '")'
    return (
        "SELECT ("
        + high
        + " IS NULL OR "
        + high
        + " < "
        + candidate
        + ") AND "
        + candidate
        + ' BETWEEN s.seqmin AND s.seqmax FROM public."'
        + name
        + "_id_seq\",pg_catalog.pg_sequence s WHERE s.seqrelid='public."
        + name
        + "_id_seq'::regclass"
    )


def inspection_script(query: str, *, binary: bool = False) -> bytes:
    """Fixed local read-only session; no server-default serializer settings."""
    allowed = {CATALOG_QUERY, CATALOG_OBJECT_QUERY, CLUSTER_QUERY, IDENTITY_QUERY, INVARIANTS_QUERY}
    allowed.update(sequence_query(name) for name in SEQUENCE_TABLES)
    copies = {copy_query(name) for name, _, _ in RELATIONS}
    if (binary and query not in copies) or (not binary and query not in allowed):
        raise ValueError("inspection_query_not_allowed")
    setup = [
        "BEGIN READ ONLY;",
        "SET LOCAL statement_timeout='5s';",
        "SET LOCAL lock_timeout='5s';",
    ]
    for name, value in SESSION_SETTINGS:
        setup.append('SET LOCAL "' + name + "\" = '" + value + "';")
        setup.append(
            "DO $ww$ BEGIN IF pg_catalog.current_setting('"
            + name
            + "') <> '"
            + value
            + "' THEN RAISE EXCEPTION 'oracle_settings'; END IF; END $ww$;"
        )
    setup.append("COPY (" + query + ") TO STDOUT WITH (FORMAT binary);" if binary else query + ";")
    setup.append("COMMIT;")
    return "\n".join(setup).encode("ascii")
