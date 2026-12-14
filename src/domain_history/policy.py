"""History fanout and current sender policy; no late cache reads or ORM field fallbacks."""

from src.db.models import UserDomain
from src.domain_history.snapshots import Payload
from src.domain_history.vocabulary import KINDS, Subsystem


def monitored(sub: UserDomain, subsystem: Subsystem) -> bool:
    if subsystem == "whois":
        return True
    if subsystem == "dns":
        return sub.track_dns
    if subsystem == "ssl":
        return sub.track_ssl
    return sub.track_email


def producer_skip(sub: UserDomain, subsystem: Subsystem, kind: str, target: str) -> str | None:
    if kind not in KINDS[subsystem]:
        raise ValueError("history_kind")
    if subsystem == "whois" and sub.domain != target:
        return "parent_route_not_supported"
    if sub.is_muted:
        return "mute"
    if subsystem == "email" and not sub.notify_email_change:
        return "toggle"
    # Existing DNS individual toggles / same-NS filter belong to the sender.
    if subsystem == "whois":
        return None if whois_enabled(sub, kind) else "toggle"
    if subsystem == "ssl":
        allowed = (
            sub.notify_ssl_change_issuer if kind == "certificate_changed" else sub.notify_ssl_expiry
        )
        return None if allowed else "toggle"
    return None


def whois_enabled(sub: UserDomain, kind: str) -> bool:
    return {
        "expires_at": sub.notify_expiry,
        "registrar": sub.notify_registrar_change,
        "ns": sub.notify_ns_change,
        "status": sub.notify_status_change,
        "registrant_changed": sub.notify_registrant_change,
        "privacy_changed": sub.notify_registrant_change,
    }[kind]


def sender_skip(
    sub: UserDomain, subsystem: Subsystem, kind: str, target: str, payload: Payload
) -> str | None:
    if not monitored(sub, subsystem):
        return "toggle"
    reason = producer_skip(sub, subsystem, kind, target)
    if reason is not None:
        return reason
    if subsystem == "dns":
        enabled = {
            "a_changed": sub.notify_dns_a_change,
            "aaaa_changed": sub.notify_dns_aaaa_change,
            "ns_changed": sub.notify_dns_ns_change,
            "ns_mismatch_detected": sub.notify_dns_ns_change,
            "ns_mismatch_resolved": sub.notify_dns_ns_change,
            "became_unreachable": sub.notify_dns_unreachable,
            "became_reachable": sub.notify_dns_unreachable,
        }[kind]
        if not enabled:
            return "toggle"
        if (
            kind in ("a_changed", "aaaa_changed")
            and sub.mute_ip_same_ns
            and payload.context.values.ns_unchanged is True
        ):
            return "same_ns"
    return None
