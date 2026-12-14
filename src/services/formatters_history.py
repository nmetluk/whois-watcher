"""Bounded semantic HTML preview of immutable history; full values remain in owned history."""

import html
import json
from datetime import datetime

from src.domain_history.snapshots import Payload
from src.locales import t
from src.utils.idn import from_punycode
from src.utils.timezone import format_in_user_tz

# Preview budget is below Telegram's UTF-16/entity-parsed text bound, not a snapshot limit.
_MESSAGE_UNITS = 3800
_VALUE_PREVIEW = 120


def units(value: str) -> int:
    return len(value.encode("utf-16-le")) // 2


def format_history_notice(
    domain: str,
    target: str,
    subsystem: str,
    kind: str,
    payload: Payload,
    observed_at: datetime,
    *,
    lang: str,
    timezone: str,
) -> str:
    """Compose complete HTML elements; only scalar display previews receive an ellipsis."""
    plain = [
        t("history.notice.title", lang, domain=from_punycode(domain)),
        t(
            "history.notice.event",
            lang,
            subsystem=t("history.subsystem." + subsystem, lang),
            kind=t("history.kind." + kind, lang),
        ),
        t("history.notice.time", lang, time=format_in_user_tz(observed_at, timezone)),
    ]
    if target != domain:
        plain.append(t("history.notice.parent", lang, domain=from_punycode(target)))
    if (
        subsystem == "dns"
        and kind in ("a_changed", "aaaa_changed")
        and payload.context.values.ns_unchanged is True
    ):
        available = payload.context.values.new_ns or payload.context.values.old_ns or []
        names = ", ".join(available[:3])
        ns_field = "new_ns" if payload.context.values.new_ns else "old_ns"
        if (
            len(names) > _VALUE_PREVIEW
            or len(available) > 3
            or ns_field in payload.context.truncated
            or ns_field in payload.context.omitted_items
        ):
            names = names[:_VALUE_PREVIEW] + "…"
        plain.append(
            t(
                "history.notice.same_ns",
                lang,
                names=names or t("history.notice.ns_unavailable", lang),
            )
        )
    footer = t("history.notice.details", lang, domain=domain)
    used = sum(units(line) + 1 for line in plain) + units(footer) + 1
    trimmed = False
    for label, snapshot in (
        ("old", payload.old),
        ("new", payload.new),
        ("context", payload.context),
    ):
        for field, value in snapshot.values.model_dump(mode="json", exclude_unset=True).items():
            rendered = json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            if field == "changed_keys" and isinstance(value, list):
                rendered = ", ".join(
                    t(
                        (
                            "history.certificate.issuer"
                            if key == "issuer"
                            else "history.field.not_after"
                        ),
                        lang,
                    )
                    for key in value
                )
            if len(rendered) > _VALUE_PREVIEW:
                rendered = rendered[:_VALUE_PREVIEW] + "…"
                trimmed = True
            line = t(
                "history.notice.value",
                lang,
                side=t("history.side." + label, lang),
                field=t("history.field." + field, lang),
                value=rendered,
            )
            if used + units(line) + 1 + units(t("history.notice.preview", lang)) <= _MESSAGE_UNITS:
                plain.append(line)
                used += units(line) + 1
            else:
                trimmed = True
        if not snapshot.complete:
            trimmed = True
    if trimmed:
        plain.append(t("history.notice.preview", lang))
    plain.append(footer)
    # Escape after composition. Never slice HTML or serialized snapshot bytes.
    return "\n".join(html.escape(line) for line in plain)
