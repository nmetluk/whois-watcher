"""Scoped WebApp rows/count/order and bounded batch caches. No bot /list changes."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Date, Integer, and_, case, cast, false, func, or_, select, type_coerce
from sqlalchemy.sql.elements import ColumnElement

from src.db.models import (
    DNSCache,
    EmailIntelCache,
    SSLCache,
    SubdomainEnumCache,
    UserDomain,
    UserDomainGroup,
    WhoisCache,
    WhoisCheckIntent,
    Wishlist,
)
from src.db.repositories.base import BaseRepository
from src.utils.domains import registrable_domain
from src.utils.portfolio_query import PortfolioQuery, search_terms


def utc_days(column: Any, now: datetime) -> ColumnElement[int]:
    return type_coerce(
        cast(func.timezone("UTC", column), Date) - now.astimezone(UTC).date(), Integer
    )


def health_expression(now: datetime) -> ColumnElement[int]:
    """SQL mirror of compute_health_score for the current WebApp HealthInputs."""
    dl = utc_days(WhoisCache.expires_at, now)
    sdl = utc_days(SSLCache.not_after, now)
    has_ssl = and_(SSLCache.has_certificate.is_(True), SSLCache.not_after.is_not(None))
    dmarc = func.coalesce(
        func.nullif(EmailIntelCache.dmarc_policy, ""), EmailIntelCache.dmarc_subpolicy
    )
    score = (
        100
        - case((dl < 0, 60), (dl < 7, 38), (dl < 30, 20), (dl < 90, 6), else_=0)
        - case((has_ssl, case((sdl < 0, 22), (sdl < 14, 12), else_=0)), else_=10)
        - case((func.coalesce(EmailIntelCache.spf_record, "") != "", 0), else_=6)
        - case((or_(dmarc.is_(None), dmarc == ""), 8), (dmarc == "none", 4), else_=0)
        - 4  # Current DTO DNSSEC is false; DNS cache has no DNSSEC field.
        - case(
            (
                WhoisCache.status.bool_op("&&")(
                    [
                        "clientHold",
                        "serverHold",
                        "pendingDelete",
                        "redemptionPeriod",
                        "BLOCKED",
                        "failed",
                    ]
                ),
                30,
            ),
            else_=0,
        )
    )
    return case(
        (WhoisCache.expires_at.is_(None), 0), else_=func.greatest(0, func.least(100, score))
    )


def search_predicate(domain: Any, query: str) -> ColumnElement[bool]:
    terms = search_terms(query)
    # contains(autoescape) makes %, _ and backslash literal text.
    return or_(
        *[func.lower(domain).contains(t, autoescape=True) for t in terms],
        func.lower(WhoisCache.registrar).contains(query.lower(), autoescape=True),
    )


def tracked_base(uid: int) -> Any:
    return (
        select(UserDomain, WhoisCache)
        .outerjoin(WhoisCache, WhoisCache.domain == UserDomain.registrable_domain)
        .outerjoin(SSLCache, SSLCache.domain == UserDomain.domain)
        .outerjoin(EmailIntelCache, EmailIntelCache.domain == UserDomain.domain)
        .where(UserDomain.user_id == uid)
    )


def portfolio_predicates(now: datetime) -> dict[str, ColumnElement[bool]]:
    dl = utc_days(WhoisCache.expires_at, now)
    predicates: dict[str, ColumnElement[bool]] = {
        "all": ~false(),
        "wish": false(),
        "soon": and_(dl >= 0, dl < 30),
        "crit": and_(dl >= 0, dl < 7),
        "expired": dl < 0,
        "nodata": WhoisCache.expires_at.is_(None),
        "problem": WhoisCache.status.bool_op("&&")(
            ["clientHold", "pendingDelete", "redemptionPeriod"]
        ),
        "silent": or_(
            UserDomain.is_muted.is_(True),
            and_(
                UserDomain.notify_expiry.is_(False),
                UserDomain.notify_ns_change.is_(False),
                UserDomain.notify_registrar_change.is_(False),
                UserDomain.notify_status_change.is_(False),
            ),
        ),
        "ssl_near": and_(
            SSLCache.has_certificate.is_(True),
            SSLCache.not_after.is_not(None),
            utc_days(SSLCache.not_after, now) < 90,
        ),
        "no_dmarc": and_(
            EmailIntelCache.last_successful_check_at.is_not(None),
            or_(EmailIntelCache.last_error.is_(None), EmailIntelCache.last_error == ""),
            or_(EmailIntelCache.dmarc_policy.is_(None), EmailIntelCache.dmarc_policy == ""),
            or_(EmailIntelCache.dmarc_subpolicy.is_(None), EmailIntelCache.dmarc_subpolicy == ""),
        ),
    }
    return predicates


class WebAppPortfolioRepository(BaseRepository):
    async def page(
        self, uid: int, query: PortfolioQuery, now: datetime
    ) -> tuple[list[tuple[UserDomain, WhoisCache | None]], int]:
        base = tracked_base(uid)
        if query.group is not None:
            base = base.where(
                select(UserDomainGroup.user_domain_id)
                .where(
                    UserDomainGroup.user_domain_id == UserDomain.id,
                    UserDomainGroup.group_id == query.group,
                )
                .exists()
            )
        if query.q:
            base = base.where(search_predicate(UserDomain.domain, query.q))
        predicates = portfolio_predicates(now)
        base = base.where(predicates[query.filter])
        total = int(
            (
                await self.session.execute(select(func.count()).select_from(base.subquery()))
            ).scalar_one()
        )
        order: Any = {
            "name": UserDomain.domain.asc(),
            "added": UserDomain.added_at.desc(),
            "expiry": WhoisCache.expires_at.asc().nulls_last(),
            "health": health_expression(now).asc(),
        }[query.sort]
        result = await self.session.execute(
            base.order_by(order, UserDomain.id).limit(query.limit).offset(query.offset)
        )
        return [(r[0], r[1]) for r in result.all()], total

    async def wishlist_page(
        self, uid: int, query: PortfolioQuery
    ) -> tuple[list[tuple[Wishlist, WhoisCache | None]], int]:
        base = (
            select(Wishlist, WhoisCache)
            .outerjoin(WhoisCache, WhoisCache.domain == Wishlist.registrable_domain)
            .where(Wishlist.user_id == uid)
        )
        if query.group is not None:
            base = base.where(false())
        if query.q:
            base = base.where(search_predicate(Wishlist.domain, query.q))
        total = int(
            (
                await self.session.execute(select(func.count()).select_from(base.subquery()))
            ).scalar_one()
        )
        order: Any = {
            "name": [Wishlist.domain.asc(), Wishlist.id],
            "added": [Wishlist.added_at.desc(), Wishlist.id.desc()],
            "expiry": [WhoisCache.expires_at.asc().nulls_last(), Wishlist.id],
            "health": [Wishlist.id],
        }[query.sort]
        result = await self.session.execute(
            base.order_by(*order).limit(query.limit).offset(query.offset)
        )
        return [(r[0], r[1]) for r in result.all()], total

    async def pending_tracked(self, uid: int, ids: list[int]) -> set[int]:
        """One unique-index bounded own-subscription read, never a global work scan."""
        if not ids:
            return set()
        rows = await self.session.scalars(
            select(WhoisCheckIntent.tracked_id)
            .join(UserDomain, UserDomain.id == WhoisCheckIntent.tracked_id)
            .where(
                UserDomain.user_id == uid,
                WhoisCheckIntent.tracked_id.in_(ids),
                WhoisCheckIntent.state.in_(["ready", "publishing", "awaiting_ack", "running"]),
            )
        )
        return {did for did in rows if did is not None}

    async def caches(
        self, domains: list[str]
    ) -> tuple[
        dict[str, SSLCache], dict[str, DNSCache], dict[str, EmailIntelCache], dict[str, int]
    ]:
        if not domains:
            return {}, {}, {}, {}
        ssl = (
            (await self.session.execute(select(SSLCache).where(SSLCache.domain.in_(set(domains)))))
            .scalars()
            .all()
        )
        dns = (
            (await self.session.execute(select(DNSCache).where(DNSCache.domain.in_(set(domains)))))
            .scalars()
            .all()
        )
        email = (
            (
                await self.session.execute(
                    select(EmailIntelCache).where(EmailIntelCache.domain.in_(set(domains)))
                )
            )
            .scalars()
            .all()
        )
        parents = {registrable_domain(d) for d in domains}
        subs = (
            (
                await self.session.execute(
                    select(SubdomainEnumCache).where(
                        SubdomainEnumCache.registrable_domain.in_(parents)
                    )
                )
            )
            .scalars()
            .all()
        )
        return (
            {r.domain: r for r in ssl},
            {r.domain: r for r in dns},
            {r.domain: r for r in email},
            {r.registrable_domain: len(r.subdomains or []) for r in subs},
        )
