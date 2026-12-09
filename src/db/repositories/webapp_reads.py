"""Bounded SQL aggregates, calendar and scoped notification journal."""

from datetime import UTC, datetime, time

from sqlalchemy import Date, and_, cast, func, select

from src.db.models import SentNotification, UserDomain, WhoisCache, Wishlist
from src.db.repositories.base import BaseRepository
from src.db.repositories.webapp_portfolio import (
    health_expression,
    portfolio_predicates,
    tracked_base,
    utc_days,
)
from src.utils.notification_kinds import CHANGE_TYPES, SSL_TYPES
from src.utils.webapp_read_contracts import AlertsQuery, CalendarQuery, StatisticsDTO


class WebAppReadRepository(BaseRepository):
    async def statistics(self, uid: int, now: datetime) -> StatisticsDTO:
        predicates = portfolio_predicates(now)
        dl = utc_days(WhoisCache.expires_at, now)
        counters = {
            "withoutExpiry": "nodata",
            "expired": "expired",
            "expiring7": "crit",
            "expiring30": "soon",
            "sslNear": "ssl_near",
            "noDmarc": "no_dmarc",
            "silentWhois": "silent",
        }
        wish = select(func.count()).where(Wishlist.user_id == uid).scalar_subquery()
        stmt = tracked_base(uid).with_only_columns(
            func.count().label("totalDomains"),
            func.count().filter(WhoisCache.expires_at.is_not(None)).label("withExpiry"),
            *[func.count().filter(predicates[f]).label(key) for key, f in counters.items()],
            func.floor(func.avg(health_expression(now))).label("avgHealth"),
            func.count().filter(and_(dl >= 30, dl < 90)).label("mid"),
            func.count().filter(dl >= 90).label("far"),
            wish.label("wishlistCount"),
            maintain_column_froms=True,
        )
        row = (await self.session.execute(stmt)).mappings().one()
        data = {
            key: int(row[key]) for key in ["totalDomains", "withExpiry", "wishlistCount", *counters]
        }
        return StatisticsDTO.model_validate(
            data
            | {
                "avgHealth": int(row["avgHealth"]) if row["avgHealth"] is not None else None,
                "renewalBudget": None,
                "distribution": {
                    "0-30": data["expiring30"],
                    "30-90": int(row["mid"]),
                    "90+": int(row["far"]),
                    "expired": data["expired"],
                    "nodata": data["withoutExpiry"],
                },
                "topRisks": [],
            }
        )

    async def risks(self, uid: int, now: datetime) -> list[tuple[UserDomain, WhoisCache | None]]:
        score = health_expression(now)
        result = await self.session.execute(
            tracked_base(uid).where(score < 70).order_by(score, UserDomain.id).limit(5)
        )
        return [(r[0], r[1]) for r in result.all()]

    async def calendar(
        self, uid: int, query: CalendarQuery
    ) -> tuple[dict[str, int], list[tuple[int, str, datetime]], int]:
        day = cast(func.timezone("UTC", WhoisCache.expires_at), Date)
        base = (
            select(UserDomain.id, UserDomain.domain, WhoisCache.expires_at)
            .join(WhoisCache, WhoisCache.domain == UserDomain.registrable_domain)
            .where(
                UserDomain.user_id == uid,
                WhoisCache.expires_at >= datetime.combine(query.month, time.min, UTC),
                WhoisCache.expires_at < datetime.combine(query.end, time.min, UTC),
            )
        )
        heat_rows = await self.session.execute(
            base.with_only_columns(day, func.count()).group_by(day)
        )
        heat = {r[0].isoformat(): int(r[1]) for r in heat_rows.all()}
        if query.day is not None:
            base = base.where(day == query.day)
        total = int(
            (
                await self.session.execute(select(func.count()).select_from(base.subquery()))
            ).scalar_one()
        )
        rows = await self.session.execute(
            base.order_by(day, UserDomain.id).limit(query.limit).offset(query.offset)
        )
        return heat, [(r[0], r[1], r[2]) for r in rows.all()], total

    async def alerts(
        self, uid: int, query: AlertsQuery
    ) -> tuple[list[tuple[SentNotification, int | None]], int]:
        base = (
            select(SentNotification, UserDomain.id)
            .outerjoin(
                UserDomain,
                and_(UserDomain.user_id == uid, UserDomain.domain == SentNotification.domain),
            )
            .where(SentNotification.user_id == uid)
        )
        kinds = {"expiry": {"expiry"}, "ssl": SSL_TYPES, "changes": CHANGE_TYPES}
        if query.filter != "all":
            base = base.where(SentNotification.notification_type.in_(kinds[query.filter]))
        total = int(
            (
                await self.session.execute(select(func.count()).select_from(base.subquery()))
            ).scalar_one()
        )
        rows = await self.session.execute(
            base.order_by(SentNotification.sent_at.desc(), SentNotification.id.desc())
            .limit(query.limit)
            .offset(query.offset)
        )
        return [(r[0], r[1]) for r in rows.all()], total
