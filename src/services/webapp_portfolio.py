"""WebApp list shaping and scoped orchestration; SQL remains in repositories."""

from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import DNSCache, EmailIntelCache, SSLCache, UserDomain, WhoisCache
from src.db.repositories import GroupRepository
from src.db.repositories.webapp_portfolio import WebAppPortfolioRepository
from src.services.freshness import freshness
from src.services.health_score import HealthInputs, compute_health_score
from src.services.webapp_groups import GroupNotFoundError
from src.services.webapp_wishlist import wishlist_dto
from src.utils.domains import registrable_domain
from src.utils.idn import from_punycode
from src.utils.portfolio_query import PortfolioQuery


def _fmt_date(d: datetime | date | None) -> str | None:
    """Format as DD.MM.YYYY for webapp model."""
    if d is None:
        return None
    if isinstance(d, datetime):
        d = d.date()
    return f"{d.day:02d}.{d.month:02d}.{d.year:04d}"


def _days_left(expires_at: datetime | None, now: datetime | None = None) -> int | None:
    if expires_at is None:
        return None
    moment = now or datetime.now(UTC)
    # naive vs aware: assume expires_at is aware or treat as UTC date
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    delta = (expires_at.astimezone(UTC).date() - moment.astimezone(UTC).date()).days
    return delta


def _shape_domain(
    ud: UserDomain,
    whois: WhoisCache | None,
    ssl: SSLCache | None,
    dns: DNSCache | None,
    email: EmailIntelCache | None,
    sub_count: int,
    *,
    now: datetime | None = None,
    groups: list[int] | None = None,
    timezone: str = "UTC",
    pending: bool = False,
    dns_enabled: bool = True,
) -> dict[str, Any]:
    """Shape one domain to the exact model from design/webapp/v1/README.md «Структура объекта домена»."""
    no_data = whois is None or whois.expires_at is None
    is_wish = False  # Wishlist membership is independent; note is private user text.

    days_left = _days_left(whois.expires_at if whois else None, now)
    reg = whois.registrar if whois else None
    # Try to split registrar name/host if possible; for now registrar as both or from raw
    registrar = reg
    registrar_host = None

    flags = list(whois.status) if whois and whois.status else []

    # SSL shape
    ssl_obj: dict[str, Any] | None = None
    if ssl and ssl.has_certificate and ssl.not_after:
        ssl_dl = _days_left(ssl.not_after, now)
        grade = "A+"
        if ssl_dl is not None and ssl_dl < 0:
            grade = "expired"
        elif ssl_dl is not None and ssl_dl < 14:
            grade = "B"
        # issuer
        issuer = ssl.issuer_cn or ssl.issuer_o or "Unknown"
        tls = "TLS 1.2"  # not tracked precisely; good enough
        ssl_obj = {
            "issuer": issuer,
            "validTo": _fmt_date(ssl.not_after),
            "daysLeft": ssl_dl,
            "grade": grade,
            "tls": tls,
        }

    # DNS shape
    dns_obj: dict[str, Any] | None = None
    if dns:
        dns_obj = {
            "a": list(dns.a_records or []),
            "aaaa": list(dns.aaaa_records or []),
            "ns": list(dns.ns_records or []),
            "provider": None,  # not in cache yet (rir later)
            "asn": (dns.asn_set[0] if dns.asn_set else None),
            "asnOrg": None,
            "dnssec": False,  # not tracked in current DNSCache; placeholder
        }

    # Email (from intel cache; поля модели EmailIntelCache — ADR 036:
    # mx_records / spf_record+spf_mode / dmarc_policy+dmarc_subpolicy / dkim_selectors.
    # НЕ использовать getattr с дефолтом — маскирует дрейф схемы (CLAUDE.md anti-drift).
    email_obj: dict[str, Any] | None = None
    if email:
        mx: str | None = None
        if email.mx_records:
            first = email.mx_records[0]
            # defensive: legacy/raw shape → str
            mx = first.get("host") if isinstance(first, dict) else str(first)[:64]
        dmarc = email.dmarc_policy or email.dmarc_subpolicy
        email_obj = {
            "mx": mx,
            "hasMX": bool(email.mx_records),
            "spf": bool(email.spf_record),
            "dkim": bool(email.dkim_selectors),
            "dmarc": dmarc,
        }

    # Health
    hi = HealthInputs(
        no_data=no_data,
        days_left=days_left,
        has_ssl=ssl_obj is not None,
        ssl_days_left=ssl_obj["daysLeft"] if ssl_obj else None,
        spf_ok=bool(email_obj and email_obj.get("spf")),
        dmarc=email_obj.get("dmarc") if email_obj else None,
        dnssec=bool(dns_obj and dns_obj.get("dnssec")) if dns_obj else False,
        flags=flags,
    )
    health = compute_health_score(hi)

    # Notify toggles from ud
    notify = {
        "expiry": bool(ud.notify_expiry),
        "ns": bool(ud.notify_ns_change),
        "registrar": bool(ud.notify_registrar_change),
        "status": bool(ud.notify_status_change),
    }

    groups_list: list[int] = groups or []

    return {
        "id": ud.id,
        "name": ud.domain,
        "unicode": from_punycode(ud.domain),
        "noData": no_data,
        "isWishlist": is_wish,
        "registered": _fmt_date(whois.created_at_registrar if whois else None),
        "expires": _fmt_date(whois.expires_at if whois else None),
        "updated": _fmt_date(whois.updated_at_registrar if whois else None),
        "daysLeft": days_left,
        "registrar": registrar,
        "registrarHost": registrar_host,
        "flags": flags,
        "ssl": ssl_obj,
        "dns": dns_obj,
        "email": email_obj,
        "subCount": sub_count,
        "groups": groups_list,
        "health": health,
        "notify": notify,
        "cost": 0,  # prices not tracked in DB yet (future billing/wishlist cost est.)
        "addedAt": _fmt_date(ud.added_at),
        "freshness": freshness(
            ud,
            whois,
            dns,
            ssl,
            email,
            now=now or datetime.now(UTC),
            timezone=timezone,
            pending=pending,
            dns_enabled=dns_enabled,
        ).model_dump(mode="json", by_alias=True),
        "lastCheck": _fmt_date(whois.fetched_at if whois else None) or "недавно",
    }


async def portfolio_page(
    session: AsyncSession,
    uid: int,
    query: PortfolioQuery,
    now: datetime,
    *,
    timezone: str = "UTC",
    dns_enabled: bool = True,
) -> dict[str, Any]:
    groups = GroupRepository(session)
    if query.group is not None and await groups.get(uid, query.group) is None:
        raise GroupNotFoundError
    repo = WebAppPortfolioRepository(session)
    if query.filter == "wish":
        wish_rows, total = await repo.wishlist_page(uid, query)
        items = [wishlist_dto(w, c, now=now) for w, c in wish_rows]
    else:
        rows, total = await repo.page(uid, query, now)
        ssl, dns, email, subs = await repo.caches([ud.domain for ud, _ in rows])
        membership = (
            await groups.groups_by_user_domain_ids([ud.id for ud, _ in rows]) if rows else {}
        )
        pending = await repo.pending_tracked(uid, [ud.id for ud, _ in rows])
        items = [
            _shape_domain(
                ud,
                wh,
                ssl.get(ud.domain),
                dns.get(ud.domain),
                email.get(ud.domain),
                subs.get(ud.registrable_domain or registrable_domain(ud.domain), 0),
                now=now,
                groups=membership.get(ud.id),
                timezone=timezone,
                pending=ud.id in pending,
                dns_enabled=dns_enabled,
            )
            for ud, wh in rows
        ]
    return {"items": items, "total": total, "limit": query.limit, "offset": query.offset}
