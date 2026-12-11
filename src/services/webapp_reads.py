"""Typed read services. Journal reflects stored rows, without invented read receipts."""

import json
from datetime import UTC, datetime
from typing import Literal

from sqlalchemy.ext.asyncio import AsyncSession

from src.db.repositories.webapp_portfolio import WebAppPortfolioRepository
from src.db.repositories.webapp_reads import WebAppReadRepository
from src.locales import t
from src.services.webapp_portfolio import _shape_domain
from src.utils.domains import registrable_domain
from src.utils.notification_kinds import CHANGE_TYPES, SSL_TYPES
from src.utils.webapp_read_contracts import (
    AlertDTO,
    AlertsDTO,
    AlertsQuery,
    CalendarDTO,
    CalendarEntryDTO,
    CalendarQuery,
    RiskDTO,
    StatisticsDTO,
)


def _display(moment: datetime) -> str:
    day = moment.astimezone(UTC).date()
    return f"{day.day:02}.{day.month:02}.{day.year:04}"


async def statistics(
    session: AsyncSession,
    uid: int,
    now: datetime,
    *,
    timezone: str = "UTC",
    dns_enabled: bool = True,
) -> StatisticsDTO:
    repo = WebAppReadRepository(session)
    result = await repo.statistics(uid, now)
    rows = await repo.risks(uid, now)
    ssl, dns, email, sub = await WebAppPortfolioRepository(session).caches(
        [d.domain for d, _ in rows]
    )
    pending = await WebAppPortfolioRepository(session).pending_tracked(
        uid, [ud.id for ud, _ in rows]
    )
    result.top_risks = [
        RiskDTO.model_validate_json(
            json.dumps(
                _shape_domain(
                    ud,
                    wh,
                    ssl.get(ud.domain),
                    dns.get(ud.domain),
                    email.get(ud.domain),
                    sub.get(ud.registrable_domain or registrable_domain(ud.domain), 0),
                    now=now,
                    timezone=timezone,
                    pending=ud.id in pending,
                    dns_enabled=dns_enabled,
                )
            )
        )
        for ud, wh in rows
    ]
    return result


async def calendar(
    session: AsyncSession, uid: int, query: CalendarQuery, now: datetime
) -> CalendarDTO:
    heat, rows, total = await WebAppReadRepository(session).calendar(uid, query)
    return CalendarDTO(
        month=f"{query.month.year:04}-{query.month.month:02}",
        day=query.day.isoformat() if query.day else None,
        heat=heat,
        total=total,
        limit=query.limit,
        offset=query.offset,
        agenda=[
            CalendarEntryDTO(
                id=did,
                domain=name,
                date=_display(expiry),
                date_iso=expiry.astimezone(UTC).date().isoformat(),
                days_left=(expiry.astimezone(UTC).date() - now.astimezone(UTC).date()).days,
            )
            for did, name, expiry in rows
        ],
    )


def alert_text(kind: str, days: int | None, lang: str) -> str:
    known = kind in SSL_TYPES or kind in CHANGE_TYPES or kind == "expiry"
    text = t("webapp.journal." + (kind if known else "unknown"), lang)
    return text + (" · " + t("webapp.journal.days", lang, days=days) if days is not None else "")


async def alerts(session: AsyncSession, uid: int, query: AlertsQuery, lang: str) -> AlertsDTO:
    rows, total = await WebAppReadRepository(session).alerts(uid, query)
    items = []
    for row, did in rows:
        kind = row.notification_type
        category: Literal["expiry", "ssl", "changes", "other"]
        if kind == "expiry":
            category = "expiry"
        elif kind in SSL_TYPES:
            category = "ssl"
        elif kind in CHANGE_TYPES:
            category = "changes"
        else:
            category = "other"
        items.append(
            AlertDTO(
                id=row.id,
                domain_id=did,
                domain=row.domain,
                type=kind,
                category=category,
                days_before=row.days_before,
                text=alert_text(kind, row.days_before, lang),
                at=_display(row.sent_at),
                at_iso=row.sent_at.astimezone(UTC).isoformat(),
            )
        )
    return AlertsDTO(
        items=items, total=total, limit=query.limit, offset=query.offset, filter=query.filter
    )
