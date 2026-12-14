"""Closed version-one vocabulary; independent of DB, workers and user configuration."""

from typing import Literal

Subsystem = Literal["whois", "dns", "ssl", "email"]
SUBSYSTEMS: tuple[Subsystem, ...] = ("whois", "dns", "ssl", "email")
KINDS: dict[Subsystem, tuple[str, ...]] = {
    "whois": ("expires_at", "registrar", "ns", "status", "registrant_changed", "privacy_changed"),
    "dns": (
        "a_changed",
        "aaaa_changed",
        "ns_changed",
        "ns_mismatch_detected",
        "ns_mismatch_resolved",
        "became_unreachable",
        "became_reachable",
    ),
    "ssl": ("certificate_changed", "became_unreachable", "became_reachable"),
    "email": (
        "mx_changed",
        "spf_changed",
        "dmarc_changed",
        "dkim_changed",
        "became_unreachable",
        "became_reachable",
    ),
}
QUEUE_STATES = (
    "not_requested",
    "pending",
    "job_returned",
    "dedup_unconfirmed",
    "enqueue_failed",
    "enqueue_unknown",
)
DELIVERY_STATES = (
    "not_requested",
    "awaiting",
    "unknown",
    "telegram_accepted",
    "rejected",
    "suppressed",
)
REASONS = (
    "mute",
    "toggle",
    "blocked",
    "same_ns",
    "parent_route_not_supported",
    "missing_subscription",
    "provider_forbidden",
    "provider_bad_request",
    "network_unknown",
    "cancelled",
    "commit_unknown",
    "local_render_error",
    "queue_unavailable",
    "queue_unknown",
    "privacy_summary",
)
SOURCES = (
    "unknown",
    "dns",
    "tls",
    "rdap",
    "whois",
    "proxy_rdap",
    "proxy_whois",
    "proxy_whois_ru",
    "proxy_none",
)
PRODUCERS = ("check_domain", "check_dns", "check_ssl", "check_email_intel")


def sql_members(values: tuple[str, ...]) -> str:
    """Only module-owned closed literals, never user input."""
    return ",".join("'" + value + "'" for value in values)


KIND_CHECK = " OR ".join(
    "(subsystem='" + subsystem + "' AND kind IN (" + sql_members(kinds) + "))"
    for subsystem, kinds in KINDS.items()
)
ORDER_CHECK = """(observation_generation IS NULL AND observation_issued=0 AND observation_accepted=0)
 OR (observation_generation IS NOT NULL AND observation_issued>=1
 AND observation_accepted>=0 AND observation_accepted<=observation_issued)"""
V1_MAX_BYTES = 65536
V1_ARRAY_ITEMS = 256
V1_STRING_BYTES = 1024
HISTORY_FUNCTION = "send_domain_history_notice_v1"
HISTORY_JOB_PREFIX = "history:v1:"
EXPORT_CHUNK = 200
