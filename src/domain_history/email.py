"""Email summaries exclude raw TXT/key material, including same-mode SPF content changes."""

from src.config.limits import Limits
from src.db.models import EmailIntelCache
from src.db.repositories.domain_history import EventDraft
from src.domain_history.snapshots import Context, MXValue, Values, project
from src.email_intel.diff import EmailIntelDiff
from src.email_intel.types import EmailIntelError, EmailIntelResult


def drafts(
    old: EmailIntelCache,
    result: EmailIntelResult | EmailIntelError,
    diff: EmailIntelDiff,
    limits: Limits,
) -> list[EventDraft]:
    if old.last_successful_check_at is None:
        return []
    changes: list[tuple[str, Values, Values]] = []
    if isinstance(result, EmailIntelResult):
        if diff.mx_changed:
            changes.append(
                (
                    "mx_changed",
                    Values(
                        mx_records=(
                            sorted(
                                [MXValue.model_validate(item) for item in old.mx_records],
                                key=lambda item: (item.host, item.priority),
                            )
                            if old.mx_records is not None
                            else None
                        )
                    ),
                    Values(
                        mx_records=sorted(
                            [
                                MXValue(host=item.host, priority=item.priority)
                                for item in result.mx_records
                            ],
                            key=lambda item: (item.host, item.priority),
                        )
                    ),
                )
            )
        if diff.spf_changed:
            changes.append(
                (
                    "spf_changed",
                    Values.model_validate({"spf_mode": old.spf_mode, "spf_is_multiple": None}),
                    Values(
                        spf_mode=result.spf.mode if result.spf else None,
                        spf_is_multiple=result.spf.is_multiple if result.spf else None,
                    ),
                )
            )
        if diff.dmarc_changed:
            changes.append(
                (
                    "dmarc_changed",
                    Values.model_validate(
                        {
                            "dmarc_policy": old.dmarc_policy,
                            "dmarc_subpolicy": old.dmarc_subpolicy,
                            "dmarc_pct": old.dmarc_pct,
                        }
                    ),
                    Values(
                        dmarc_policy=result.dmarc.policy if result.dmarc else None,
                        dmarc_subpolicy=result.dmarc.subpolicy if result.dmarc else None,
                        dmarc_pct=result.dmarc.pct if result.dmarc else None,
                    ),
                )
            )
        if diff.dkim_changed:
            changes.append(
                (
                    "dkim_changed",
                    Values(
                        dkim_selectors=(
                            sorted(set(old.dkim_selectors))
                            if old.dkim_selectors is not None
                            else None
                        )
                    ),
                    Values(
                        dkim_selectors=sorted(set(result.dkim.selectors if result.dkim else []))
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
    output = []
    for kind, before, after in changes:
        context = Context(
            error_code=result.error_type if isinstance(result, EmailIntelError) else None,
            incomplete=result.incomplete if isinstance(result, EmailIntelError) else False,
        )
        hidden: tuple[str, ...] = ()
        if kind == "spf_changed":
            context = Context(content_changed=True, values_not_stored=True)
            hidden = ("spf_content",)
        output.append(
            EventDraft(
                kind,
                project("email", kind, before, after, context, limits, hidden=hidden),
                old.last_attempt_at if kind.startswith("became_") else old.last_successful_check_at,
            )
        )
    return output
