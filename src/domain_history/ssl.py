"""One combined certificate rotation event, with retained previous good values."""

from typing import Literal

from src.config.limits import Limits
from src.db.models import SSLCache
from src.db.repositories.domain_history import EventDraft
from src.domain_history.snapshots import Context, Values, iso, project
from src.ssl.diff import SSLDiff
from src.ssl.types import SSLCertificate, SSLError


def drafts(
    old: SSLCache, result: SSLCertificate | SSLError, diff: SSLDiff, limits: Limits
) -> list[EventDraft]:
    if old.last_successful_check_at is None or not old.has_certificate:
        return []
    changes: list[tuple[str, Values, Values]] = []
    context = Context(error_code=result.error_type if isinstance(result, SSLError) else None)
    changed_keys: list[Literal["issuer", "not_after"]] = []
    if diff.issuer_changed:
        changed_keys.append("issuer")
    if diff.not_after_changed:
        changed_keys.append("not_after")
    certificate_context = Context(changed_keys=changed_keys or None)
    if isinstance(result, SSLCertificate) and (diff.issuer_changed or diff.not_after_changed):
        changes.append(
            (
                "certificate_changed",
                Values(
                    not_after=iso(old.not_after), issuer_cn=old.issuer_cn, issuer_o=old.issuer_o
                ),
                Values(
                    not_after=iso(result.not_after),
                    issuer_cn=result.issuer_cn,
                    issuer_o=result.issuer_o,
                ),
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
    return [
        EventDraft(
            kind,
            project(
                "ssl",
                kind,
                before,
                after,
                certificate_context if kind == "certificate_changed" else context,
                limits,
            ),
            old.last_checked_at if kind.startswith("became_") else old.last_successful_check_at,
        )
        for kind, before, after in changes
    ]
