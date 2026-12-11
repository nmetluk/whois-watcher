"""Committed global reads, UTC boundaries, ownership and bounded bulk SQL."""

import math
import os
from datetime import UTC, datetime, timedelta, timezone

import pytest
from sqlalchemy import delete, event, insert, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.webapp.dependencies import WEBAPP_USER
from src.db.models import (
    EmailIntelCache,
    SentNotification,
    SSLCache,
    UserDomain,
    WhoisCache,
    Wishlist,
)
from src.db.repositories import DomainRepository, UserRepository, WishlistRepository
from src.db.repositories.webapp_portfolio import WebAppPortfolioRepository
from src.services import webapp_reads as service
from src.services.webapp_portfolio import _shape_domain
from src.utils.notification_kinds import CHANGE_TYPES, SSL_TYPES
from src.utils.portfolio_query import PortfolioQuery
from src.utils.webapp_read_contracts import AlertsQuery, CalendarQuery

pytestmark = pytest.mark.arq
NOW = datetime(2026, 12, 10, 23, 59, tzinfo=UTC)


@pytest.fixture
async def owned(real_db_session):
    if os.getenv("CI") != "1":
        pytest.skip("real PostgreSQL services required")
    s = real_db_session
    owner = await UserRepository(s).create(9_810_001, language="en")
    other = await UserRepository(s).create(9_810_002)
    uid, oid = owner.id, other.id
    await s.commit()
    try:
        yield s, uid, oid
    finally:
        await s.rollback()
        await UserRepository(s).delete(uid)
        await UserRepository(s).delete(oid)
        for model in (WhoisCache, SSLCache, EmailIntelCache):
            await s.execute(delete(model).where(model.domain.like("t0110-%")))
        await s.commit()


async def test_global_statistics_match_portfolio_python_health_and_mutations(owned):
    s, uid, oid = owned
    names = [f"t0110-{i:03}.com" for i in range(250)]
    days = [None, -1, 0, 6, 7, 29, 30, 89, 90, 400]
    await s.execute(
        insert(UserDomain),
        [
            {
                "user_id": uid,
                "domain": d,
                "registrable_domain": d,
                "is_subdomain": False,
                "is_muted": i % 4 == 0,
            }
            for i, d in enumerate(names)
        ],
    )
    await s.execute(
        insert(WhoisCache),
        [
            {
                "domain": d,
                "expires_at": (
                    NOW + timedelta(days=400 if i < 100 else days[i % 10])
                    if i < 100 or days[i % 10] is not None
                    else None
                ),
                "status": ["clientHold"] if i >= 100 and i % 7 == 0 else [],
            }
            for i, d in enumerate(names)
        ],
    )
    await s.execute(
        insert(SSLCache),
        [
            {
                "domain": d,
                "has_certificate": i < 100 or i % 3 != 0,
                "not_after": (
                    NOW + timedelta(days=400 if i < 100 else 89 if i % 2 else 90)
                    if i < 100 or i % 5
                    else None
                ),
            }
            for i, d in enumerate(names)
        ],
    )
    await s.execute(
        insert(EmailIntelCache),
        [
            {
                "domain": d,
                "last_successful_check_at": NOW if i < 100 or i % 3 else None,
                "last_error": "failed" if i >= 100 and i % 7 == 0 else None,
                "spf_record": "v=spf1" if i < 100 or i % 2 else None,
                "dmarc_policy": "reject" if i < 100 or i % 5 == 0 else None,
                "dmarc_subpolicy": None,
            }
            for i, d in enumerate(names)
        ],
    )
    for sub in ["t0110-a.t0110-105.com", "t0110-b.t0110-105.com"]:
        await DomainRepository(s).add(uid, sub)
    await DomainRepository(s).add(oid, "t0110-foreign.com")
    await WishlistRepository(s).add(oid, "t0110-foreign-wish.com")
    await s.execute(
        insert(Wishlist),
        [
            {"user_id": uid, "domain": d, "registrable_domain": d, "is_subdomain": False}
            for d in names[:23]
        ],
    )
    await s.commit()
    async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
        await fresh.execute(text("SET TIME ZONE 'Pacific/Honolulu'"))
        stats = await service.statistics(fresh, uid, NOW)
        assert stats.total_domains == 252 and stats.wishlist_count == 23
        portfolio = WebAppPortfolioRepository(fresh)
        for field, f in [
            ("without_expiry", "nodata"),
            ("expired", "expired"),
            ("expiring7", "crit"),
            ("expiring30", "soon"),
            ("ssl_near", "ssl_near"),
            ("no_dmarc", "no_dmarc"),
            ("silent_whois", "silent"),
        ]:
            assert (
                getattr(stats, field)
                == (await portfolio.page(uid, PortfolioQuery(filter=f, limit=1), NOW))[1]
            )
        all_rows = []
        for offset in (0, 200):
            all_rows.extend(
                (await portfolio.page(uid, PortfolioQuery(limit=200, offset=offset), NOW))[0]
            )
        ssl, dns, email, subs = await portfolio.caches([d.domain for d, _ in all_rows])
        scores = [
            (
                _shape_domain(
                    d, w, ssl.get(d.domain), dns.get(d.domain), email.get(d.domain), 0, now=NOW
                )["health"],
                d.id,
            )
            for d, w in all_rows
        ]
        assert stats.avg_health == math.floor(sum(score for score, _ in scores) / 252)
        first100 = {d.id for d, _ in all_rows if d.domain in names[:100]}
        assert len(stats.top_risks) == 5 and all(r.id not in first100 for r in stats.top_risks)
        assert [(r.health, r.id) for r in stats.top_risks] == sorted(
            (score, did) for score, did in scores if score < 70
        )[:5]
        dist = stats.distribution.model_dump(by_alias=True)
        assert (
            sum(dist.values()) == 252
            and dist["0-30"] == stats.expiring30
            and dist["nodata"] == stats.without_expiry
        )
        expected = {k: 0 for k in ["0-30", "30-90", "90+", "expired", "nodata"]}
        for _, w in all_rows:
            dl = (
                (w.expires_at.astimezone(UTC).date() - NOW.date()).days
                if w and w.expires_at
                else None
            )
            if dl is None:
                key = "nodata"
            elif dl < 0:
                key = "expired"
            elif dl < 30:
                key = "0-30"
            elif dl < 90:
                key = "30-90"
            else:
                key = "90+"
            expected[key] += 1
        assert dist == expected
    await DomainRepository(s).remove(uid, names[0])
    await DomainRepository(s).add(uid, "t0110-new.com")
    await WishlistRepository(s).remove(uid, names[0])
    await WishlistRepository(s).add(uid, "t0110-new-wish.com")
    await s.commit()
    async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
        assert (await service.statistics(fresh, uid, NOW)).total_domains == 252
        await DomainRepository(fresh).remove(uid, names[1])
        await WishlistRepository(fresh).remove(uid, names[1])
        await fresh.commit()
    async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
        stats = await service.statistics(fresh, uid, NOW)
        assert stats.total_domains == 251 and stats.wishlist_count == 22
        empty = await service.statistics(fresh, oid, NOW)
        assert empty.total_domains == 1 and empty.avg_health == 0
        await DomainRepository(fresh).remove(oid, "t0110-foreign.com")
        await fresh.commit()
        empty = await service.statistics(fresh, oid, NOW)
        assert (
            empty.total_domains == 0
            and empty.avg_health is None
            and empty.renewal_budget is None
            and empty.top_risks == []
        )


async def test_calendar_full_month_heat_pages_days_and_timezone_boundaries(owned):
    s, uid, oid = owned
    parent = "t0110-calendar.com"
    await s.execute(
        insert(WhoisCache),
        [
            {
                "domain": parent,
                "expires_at": datetime(2026, 12, 16, 1, tzinfo=timezone(timedelta(hours=3))),
            }
        ],
    )  # UTC Dec15
    await s.execute(
        insert(UserDomain),
        [
            {
                "user_id": uid,
                "domain": f"t0110-cal-{i:03}.{parent}",
                "registrable_domain": parent,
                "is_subdomain": True,
            }
            for i in range(205)
        ],
    )
    boundaries = [
        ("t0110-before.com", datetime(2026, 12, 1, 1, tzinfo=timezone(timedelta(hours=3)))),
        ("t0110-start.com", datetime(2026, 12, 1, tzinfo=UTC)),
        ("t0110-end.com", datetime(2026, 12, 31, 23, 59, tzinfo=UTC)),
        ("t0110-after.com", datetime(2027, 1, 1, tzinfo=UTC)),
    ]
    for name, expiry in boundaries:
        await DomainRepository(s).add(uid, name)
        await s.execute(insert(WhoisCache), [{"domain": name, "expires_at": expiry}])
    await DomainRepository(s).add(uid, "t0110-unknown.com")
    await DomainRepository(s).add(oid, "t0110-foreign-calendar.com")
    await s.commit()
    async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
        await fresh.execute(text("SET TIME ZONE 'Asia/Tokyo'"))
        found = []
        for offset in range(0, 250, 50):
            result = await service.calendar(
                fresh,
                uid,
                CalendarQuery.parse({"month": "2026-12", "offset": str(offset)}, NOW),
                NOW,
            )
            assert (
                result.heat == {"2026-12-01": 1, "2026-12-15": 205, "2026-12-31": 1}
                and result.total == 207
            )
            found.extend(result.agenda)
        assert len(found) == len({r.id for r in found}) == 207
        assert [(r.date_iso, r.id) for r in found] == sorted((r.date_iso, r.id) for r in found)
        day = await service.calendar(
            fresh,
            uid,
            CalendarQuery.parse({"month": "2026-12", "day": "2026-12-15", "offset": "200"}, NOW),
            NOW,
        )
        assert day.total == 205 and len(day.agenda) == 5 and day.heat == result.heat
        assert all(r.date_iso == "2026-12-15" and r.days_left == 5 for r in day.agenda)
        assert (
            await service.calendar(
                fresh, uid, CalendarQuery.parse({"month": "2026-12", "day": "2026-12-02"}, NOW), NOW
            )
        ).total == 0
        assert (
            await service.calendar(fresh, uid, CalendarQuery.parse({"month": "0001-01"}, NOW), NOW)
        ).total == 0
        assert (
            await service.calendar(fresh, uid, CalendarQuery.parse({"month": "9998-12"}, NOW), NOW)
        ).total == 0


async def test_journal_categories_pages_ids_deleted_wish_only_foreign_and_unknown(owned):
    s, uid, oid = owned
    tracked = await DomainRepository(s).add(uid, "t0110-own.com")
    did = tracked.id
    await DomainRepository(s).add(oid, "t0110-other-only.com")
    deleted = await DomainRepository(s).add(uid, "t0110-deleted.com")
    await DomainRepository(s).remove_by_id(uid, deleted.id)
    await WishlistRepository(s).add(uid, "t0110-wish-only.com")
    kinds = sorted(CHANGE_TYPES | SSL_TYPES | {"expiry", "future_type"})
    await s.execute(
        insert(SentNotification),
        [
            {
                "user_id": uid,
                "domain": "t0110-own.com",
                "notification_type": kind,
                "days_before": i,
                "sent_at": NOW,
            }
            for i, kind in enumerate(kinds * 3)
        ],
    )
    await s.execute(
        insert(SentNotification),
        [
            {"user_id": uid, "domain": name, "notification_type": "expiry", "sent_at": NOW}
            for name in ["t0110-deleted.com", "t0110-wish-only.com", "t0110-other-only.com"]
        ],
    )
    await s.execute(
        insert(SentNotification),
        [
            {
                "user_id": oid,
                "domain": "t0110-foreign-note.com",
                "notification_type": "expiry",
                "sent_at": NOW,
            }
        ],
    )
    await s.commit()
    async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
        all_items = []
        for offset in range(0, len(kinds) * 3 + 3, 50):
            page = await service.alerts(fresh, uid, AlertsQuery(offset=offset), "en")
            all_items.extend(page.items)
            assert page.read_state_supported is False and page.unread_count is None
        assert len(all_items) == len({r.id for r in all_items}) == len(kinds) * 3 + 3
        assert [r.id for r in all_items] == sorted([r.id for r in all_items], reverse=True)
        assert all(
            r.domain_id == did if r.domain == "t0110-own.com" else r.domain_id is None
            for r in all_items
        )
        assert any(r.id != did and r.domain_id == did for r in all_items)
        assert all(r.unread is None and r.domain != "t0110-foreign-note.com" for r in all_items)
        for filter_name, allowed in [
            ("expiry", {"expiry"}),
            ("ssl", SSL_TYPES),
            ("changes", CHANGE_TYPES),
        ]:
            page = await service.alerts(
                fresh, uid, AlertsQuery(filter=filter_name, limit=200), "ru"
            )
            expected = [r for r in all_items if r.type in allowed]
            assert page.total == len(expected) and [r.id for r in page.items] == [
                r.id for r in expected
            ]
        unknown = [r for r in all_items if r.type == "future_type"]
        assert unknown and all(
            r.text == "Notification" or r.text.startswith("Notification · Days") for r in unknown
        )
        await DomainRepository(fresh).remove_by_id(uid, did)
        await fresh.commit()
    async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
        assert all(
            r.domain_id is None
            for r in (await service.alerts(fresh, uid, AlertsQuery(), "en")).items
        )


async def test_bulk_50k_global_aggregate_and_calendar_are_bounded(owned):
    s, uid, _ = owned
    parent = "t0110-bulk-parent.com"
    await s.execute(insert(WhoisCache), [{"domain": parent, "expires_at": NOW + timedelta(days=3)}])
    await s.execute(
        text(
            "INSERT INTO user_domains (user_id,domain,registrable_domain,is_subdomain) SELECT :uid, 't0110-bulk-' || n || '.t0110-bulk-parent.com', :parent, true FROM generate_series(1,50000) AS n"
        ),
        {"uid": uid, "parent": parent},
    )
    await s.commit()
    statements = []

    def capture(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
        event.listen(fresh.bind.sync_engine, "before_cursor_execute", capture)
        try:
            stats = await service.statistics(fresh, uid, NOW)
            assert (
                stats.total_domains == 50000
                and stats.expiring7 == 50000
                and len(stats.top_risks) == 5
                and stats.avg_health == 34
            )
            assert len(statements) == 7  # prior six + one indexed own-intent batch
            assert sum("whois_check_intents" in sql for sql in statements) == 1
            assert "LIMIT" in statements[1]
            cal = await service.calendar(
                fresh, uid, CalendarQuery.parse({"month": "2026-12", "offset": "25000"}, NOW), NOW
            )
            assert (
                cal.total == 50000 and len(cal.agenda) == 50 and cal.heat == {"2026-12-13": 50000}
            )
            assert (
                len(statements) == 10 and "LIMIT" in statements[-1] and "GROUP BY" in statements[-3]
            )
            assert len(fresh.identity_map) <= 10
        finally:
            event.remove(fresh.bind.sync_engine, "before_cursor_execute", capture)


async def test_committed_http_all_read_entrypoints_and_profile_counts(owned, monkeypatch):
    from contextlib import asynccontextmanager

    from aiohttp import web
    from aiohttp.test_utils import TestClient, TestServer

    from src.bot.webapp import api

    s, uid, oid = owned
    tracked = await DomainRepository(s).add(uid, "t0110-http.com")
    did = tracked.id
    await s.execute(insert(WhoisCache), [{"domain": "t0110-http.com", "expires_at": NOW}])
    await WishlistRepository(s).add(uid, "t0110-http-wish.com")
    await DomainRepository(s).add(oid, "t0110-http-foreign.com")
    await s.execute(
        insert(SentNotification),
        [
            {
                "id": did + 9999999,
                "user_id": uid,
                "domain": "t0110-http.com",
                "notification_type": "expiry",
                "days_before": 0,
                "sent_at": NOW,
            }
        ],
    )
    await s.commit()

    @asynccontextmanager
    async def transaction():
        async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
            yield fresh

    @web.middleware
    async def auth(request, handler):
        async with transaction() as fresh:
            request[WEBAPP_USER] = await UserRepository(fresh).get_by_id(uid)
        return await handler(request)

    class FrozenEvaluation(datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW + timedelta(days=1)

    monkeypatch.setattr(api, "datetime", FrozenEvaluation)
    monkeypatch.setattr(api, "get_session", transaction)
    app = web.Application(middlewares=[auth])
    app.add_routes(api.routes)
    async with TestClient(TestServer(app)) as c:
        stats = await (await c.get("/statistics")).json()
        assert stats == await (await c.get("/dashboard")).json()
        assert stats["topRisks"][0]["freshness"]["asOf"] == (
            NOW + timedelta(days=1)
        ).isoformat().replace("+00:00", "Z")
        assert stats["totalDomains"] == stats["wishlistCount"] == 1
        profile = (await (await c.get("/settings")).json())["profile"]
        assert (
            profile["domainsCount"] == stats["totalDomains"]
            and profile["wishlistCount"] == stats["wishlistCount"]
        )
        cal = await (await c.get("/calendar?month=2026-12")).json()
        assert (
            cal["total"] == 1
            and cal["agenda"][0]["id"] == did
            and cal["agenda"][0]["dateIso"] == "2026-12-10"
        )
        alerts = await (await c.get("/alerts?filter=expiry")).json()
        assert (
            alerts["total"] == 1
            and alerts["items"][0]["domainId"] == did
            and alerts["items"][0]["id"] != did
        )
        assert alerts["items"][0]["text"].endswith("Days before expiry: 0")
        r = await c.post("/alerts/read", json={"ids": [did + 9999999]})
        assert r.status == 501 and await r.json() == {"error": "read_state_unavailable"}
