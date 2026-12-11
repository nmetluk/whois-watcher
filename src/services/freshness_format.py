"""Read-only shared bot freshness formatter; never performs lookups or queues jobs."""

import html
from datetime import UTC, datetime

from src.db.models import DNSCache, EmailIntelCache, SSLCache, UserDomain, WhoisCache
from src.locales import t
from src.services.freshness import display_timezone, observation
from src.utils.idn import from_punycode
from src.utils.timezone import format_in_user_tz


def format_freshness_block(
    whois: WhoisCache | None,
    dns: DNSCache | None,
    ssl: SSLCache | None,
    email: EmailIntelCache | None,
    *,
    original: str,
    parent: str,
    lang: str,
    timezone: str,
    subscription: UserDomain | None = None,
    now: datetime | None = None,
    origin: str | None = None,
    dns_enabled: bool = True,
) -> str:
    moment = now or datetime.now(UTC)
    zone = display_timezone(timezone)

    def stamp(value: datetime | None) -> str:
        return (
            format_in_user_tz(value, zone, fmt="%Y-%m-%d %H:%M:%S %z") + " (" + zone + ")"
            if value
            else t("freshness.missing", lang)
        )

    lines = [
        t(
            "freshness.origin."
            + (origin if origin in ("cache", "live", "stale_cache") else "unknown"),
            lang,
        ),
        t("freshness.title", lang),
    ]
    for kind, row in (("whois", whois), ("dns", dns), ("ssl", ssl), ("email_intel", email)):
        tracking = False
        if subscription is not None:
            tracking = {
                "dns": subscription.track_dns,
                "ssl": subscription.track_ssl,
                "email_intel": subscription.track_email,
            }.get(kind, False)
        enabled = kind == "whois" or bool(subscription and not subscription.is_muted and tracking)
        if kind == "dns":
            enabled = enabled and dns_enabled
        data = observation(
            row, kind, parent if kind == "whois" else original, now=moment, enabled=enabled
        )
        lines.append(
            t(
                "freshness.row",
                lang,
                subsystem=kind.upper().replace("_INTEL", ""),
                target=html.escape(from_punycode(data.target)),
                state=t("freshness.state." + data.state, lang),
                success=stamp(data.last_success_at),
                attempt=stamp(data.last_attempt_at),
                next=stamp(data.next_check_at),
                schedule=t("freshness.schedule." + data.schedule, lang),
            )
        )
        if data.error:
            lines.append(t("freshness.error." + data.error.code, lang))
    return "\n".join(lines)
