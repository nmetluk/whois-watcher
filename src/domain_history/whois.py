"""WHOIS change facts without registrant identity, contacts or raw responses."""

from src.config.limits import Limits
from src.db.models import WhoisCache
from src.db.repositories.domain_history import EventDraft
from src.domain_history.snapshots import Context, Values, iso, project
from src.whois.diff import WhoisDiff
from src.whois.types import WhoisData


def drafts(old: WhoisCache, result: WhoisData, diff: WhoisDiff, limits: Limits) -> list[EventDraft]:
    if old.last_successful_fetch_at is None:
        return []
    changes: list[tuple[str, Values, Values]] = []
    if diff.expires_at_changed:
        changes.append(
            (
                "expires_at",
                Values(expires_at=iso(old.expires_at)),
                Values(expires_at=iso(result.expires_at)),
            )
        )
    if diff.registrar_changed:
        changes.append(
            ("registrar", Values(registrar=old.registrar), Values(registrar=result.registrar))
        )
    if diff.name_servers_changed:
        changes.append(
            (
                "ns",
                Values(
                    name_servers=(
                        sorted(set(old.name_servers)) if old.name_servers is not None else None
                    )
                ),
                Values(name_servers=sorted(set(result.name_servers))),
            )
        )
    if diff.status_changed:
        changes.append(
            (
                "status",
                Values(status=sorted(set(old.status)) if old.status is not None else None),
                Values(status=sorted(set(result.status))),
            )
        )
    if diff.registrant_changed:
        changes.append(("registrant_changed", Values(), Values()))
    if diff.registrant_privacy_changed and result.registrant is not None:
        changes.append(
            (
                "privacy_changed",
                Values(is_redacted=old.registrant_is_redacted),
                Values(is_redacted=result.registrant.is_redacted),
            )
        )
    return [
        EventDraft(
            kind,
            project(
                "whois",
                kind,
                before,
                after,
                (
                    Context(content_changed=True, values_not_stored=True)
                    if kind == "registrant_changed"
                    else Context()
                ),
                limits,
                hidden=("registrant_identity",) if kind == "registrant_changed" else (),
            ),
            old.last_successful_fetch_at,
        )
        for kind, before, after in changes
    ]
