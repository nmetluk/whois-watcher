"""DNS history from the locked previous row and this observation, never late cache state."""

from src.config.limits import Limits
from src.db.models import DNSCache
from src.db.repositories.domain_history import EventDraft
from src.dns_monitor import DNSError, DNSRecords
from src.dns_monitor.diff import DNSDiff
from src.domain_history.snapshots import Context, Values, project


def drafts(
    old: DNSCache,
    result: DNSRecords | DNSError,
    asn: list[int],
    diff: DNSDiff,
    mismatch: list[str],
    whois_ns: list[str],
    limits: Limits,
) -> list[EventDraft]:
    # A failed first check did not establish the retained records or availability baseline.
    if old.last_successful_check_at is None:
        return []
    changes: list[tuple[str, Values, Values]] = []
    if isinstance(result, DNSRecords):
        if diff.a_changed:
            changes.append(
                (
                    "a_changed",
                    Values(a_records=old.a_records, asn_set=old.asn_set),
                    Values(a_records=list(result.a_records), asn_set=asn),
                )
            )
        if diff.aaaa_changed:
            changes.append(
                (
                    "aaaa_changed",
                    Values(aaaa_records=old.aaaa_records, asn_set=old.asn_set),
                    Values(aaaa_records=list(result.aaaa_records), asn_set=asn),
                )
            )
        if diff.ns_changed:
            changes.append(
                (
                    "ns_changed",
                    Values(ns_records=old.ns_records),
                    Values(ns_records=list(result.ns_records)),
                )
            )
        for kind in mismatch:
            changes.append(
                (
                    kind,
                    Values(ns_mismatch_active=old.ns_mismatch_active),
                    Values(ns_mismatch_active=kind == "ns_mismatch_detected"),
                )
            )
    for kind, active in (
        ("became_unreachable", diff.became_unreachable),
        ("became_reachable", diff.became_reachable),
    ):
        if active:
            changes.append(
                (
                    kind,
                    Values(is_reachable=old.is_reachable),
                    Values(is_reachable=kind == "became_reachable"),
                )
            )
    context = Context(
        ns_unchanged=(
            diff.ns_unchanged
            if isinstance(result, DNSRecords) and old.ns_records and result.ns_records
            else None
        ),
        old_ns=old.ns_records,
        new_ns=list(result.ns_records) if isinstance(result, DNSRecords) else None,
        whois_ns=whois_ns or None,
        incomplete=result.incomplete if isinstance(result, DNSError) else False,
    )
    # A successful result has no failure category. Absence of this optional
    # diagnostic does not fabricate an error or spend the minimum envelope.
    if isinstance(result, DNSError):
        context.error_code = result.error_type
    return [
        EventDraft(
            kind,
            project("dns", kind, before, after, context, limits),
            old.last_checked_at if kind.startswith("became_") else old.last_successful_check_at,
        )
        for kind, before, after in changes
    ]
