"""Actual PostgreSQL scoped pages, global order/parity and bounded 50k bulk smoke."""

import os
from datetime import UTC, datetime, timedelta, timezone
from itertools import product

import pytest
from sqlalchemy import delete, event, insert, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.webapp.dependencies import WEBAPP_USER
from src.db.models import EmailIntelCache, SSLCache, UserDomain, WhoisCache, Wishlist
from src.db.repositories import GroupRepository, UserRepository
from src.db.repositories.webapp_portfolio import WebAppPortfolioRepository, health_expression
from src.services.webapp_portfolio import _shape_domain, portfolio_page
from src.utils.portfolio_query import PortfolioQuery

pytestmark = pytest.mark.arq
NOW = datetime(2026, 12, 10, 23, 59, tzinfo=UTC)


@pytest.fixture
async def owned(real_db_session):
    if os.getenv("CI") != "1":
        pytest.skip("real PostgreSQL services required")
    s = real_db_session
    user = await UserRepository(s).create(9_809_001)
    other = await UserRepository(s).create(9_809_002)
    await s.commit()
    try:
        yield s, user.id, other.id
    finally:
        await s.rollback()
        await UserRepository(s).delete(user.id)
        await UserRepository(s).delete(other.id)
        for model in (WhoisCache, SSLCache, EmailIntelCache):
            await s.execute(delete(model).where(model.domain.like("t0109-%")))
        await s.commit()


async def test_pages_global_sorts_filters_ownership_search_and_wishlist(owned):
    s, uid, oid = owned
    domains = [f"t0109-{i:03}.com" for i in range(225)]
    await s.execute(
        insert(UserDomain),
        [
            {
                "user_id": uid,
                "domain": d,
                "registrable_domain": d,
                "is_subdomain": False,
                "added_at": NOW - timedelta(days=i // 3),
            }
            for i, d in enumerate(domains)
        ],
    )
    await s.execute(
        insert(WhoisCache),
        [
            {
                "domain": d,
                "expires_at": NOW + timedelta(days=(i % 45) - 1),
                "registrar": "Needle %_\\ literal" if i == 220 else "Registrar",
                "status": ["clientHold"] if i % 2 else [],
            }
            for i, d in enumerate(domains)
        ],
    )
    await s.execute(
        insert(UserDomain),
        [
            {
                "user_id": oid,
                "domain": "t0109-foreign.com",
                "registrable_domain": "t0109-foreign.com",
                "is_subdomain": False,
            }
        ],
    )
    await s.execute(
        insert(UserDomain),
        [
            {
                "user_id": uid,
                "domain": "xn--e1afmkfd.xn--p1ai",
                "registrable_domain": "xn--e1afmkfd.xn--p1ai",
                "is_subdomain": False,
            }
        ],
    )
    group = await GroupRepository(s).create(uid, name="Scoped", kind="client")
    foreign = await GroupRepository(s).create(oid, name="Foreign", kind="client")
    gid, fgid = group.id, foreign.id
    ids = dict(
        (
            await s.execute(
                select(UserDomain.domain, UserDomain.id).where(UserDomain.user_id == uid)
            )
        ).all()
    )
    await GroupRepository(s).attach(uid, gid, ids[domains[220]])
    await s.execute(
        insert(Wishlist),
        [
            {
                "user_id": uid,
                "domain": d,
                "registrable_domain": d,
                "is_subdomain": False,
                "added_at": NOW,
            }
            for d in domains
        ],
    )
    await s.commit()
    async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
        repo = WebAppPortfolioRepository(fresh)
        # DB timezone must not move UTC calendar-day boundaries.
        await fresh.execute(text("SET TIME ZONE 'Pacific/Honolulu'"))
        for sort in ("name", "expiry", "added", "health"):
            pages = []
            for offset in range(0, 250, 50):
                rows, total = await repo.page(uid, PortfolioQuery(sort=sort, offset=offset), NOW)
                assert total == 226 and len(rows) <= 50
                pages.extend(rows)
            assert len({ud.id for ud, _ in pages}) == 226
            if sort == "name":
                assert [ud.domain for ud, _ in pages] == sorted([*domains, "xn--e1afmkfd.xn--p1ai"])
            if sort == "expiry":
                assert [c.expires_at for _, c in pages if c] == sorted(
                    c.expires_at for _, c in pages if c
                )
            if sort == "added":
                assert [ud.added_at for ud, _ in pages] == sorted(
                    [ud.added_at for ud, _ in pages], reverse=True
                )
            if sort == "health":
                scores = [
                    _shape_domain(ud, c, None, None, None, 0, now=NOW)["health"] for ud, c in pages
                ]
                assert scores == sorted(scores)
        for filter_name, predicate in [
            ("crit", lambda dl: 0 <= dl < 7),
            ("soon", lambda dl: 0 <= dl < 30),
            ("expired", lambda dl: dl < 0),
        ]:
            rows, total = await repo.page(uid, PortfolioQuery(filter=filter_name, limit=200), NOW)
            expected = {d for i, d in enumerate(domains) if predicate(i % 45 - 1)}
            assert total == len(expected) and {ud.domain for ud, _ in rows} == expected
            grouped, total = await repo.page(
                uid, PortfolioQuery(filter=filter_name, group=gid), NOW
            )
            assert {ud.domain for ud, _ in grouped} == ({domains[220]} & expected)
            assert total == len(grouped)
        for q in ["NEEDLE", "%", "_", "\\", "%_\\", "t0109-220"]:
            rows, total = await repo.page(uid, PortfolioQuery(q=q), NOW)
            assert total == 1 and rows[0][0].domain == domains[220]
        for q in ["ПРИМЕР.РФ", "пример", "xn--e1afmkfd"]:
            rows, total = await repo.page(uid, PortfolioQuery(q=q), NOW)
            assert total == 1 and rows[0][0].domain == "xn--e1afmkfd.xn--p1ai"
        assert (await repo.page(uid, PortfolioQuery(group=gid, q="needle"), NOW))[1] == 1
        assert (await repo.page(uid, PortfolioQuery(q="foreign"), NOW))[1] == 0
        from src.services.webapp_groups import GroupNotFoundError

        with pytest.raises(GroupNotFoundError):
            await portfolio_page(fresh, uid, PortfolioQuery(group=fgid), NOW)
        for sort in ("name", "expiry", "added", "health"):
            found = []
            for offset in range(0, 250, 50):
                rows, total = await repo.wishlist_page(
                    uid, PortfolioQuery(filter="wish", sort=sort, offset=offset)
                )
                assert total == 225
                found.extend(r.id for r, _ in rows)
            assert len(found) == len(set(found)) == 225
        assert (await repo.wishlist_page(uid, PortfolioQuery(filter="wish", q="%_\\")))[1] == 1
        assert (await repo.wishlist_page(uid, PortfolioQuery(filter="wish", group=gid)))[1] == 0
        result = await portfolio_page(fresh, uid, PortfolioQuery(filter="wish", limit=3), NOW)
        assert len(result["items"]) == 3 and all(
            r["id"] < 0 and r["health"] == 0 for r in result["items"]
        )


async def test_health_parity_utc_boundaries_ssl_email_and_nulls(owned):
    s, uid, _ = owned
    cases = list(
        product(
            [None, -1, 0, 6, 7, 29, 30, 89, 90],
            [None, -1, 0, 13, 14, 89, 90],
            [None, "", "none", "reject"],
            [False, True],
        )
    )
    whois_rows = []
    domain_rows = []
    ssl_rows = []
    email_rows = []
    for i, (days, ssl_days, dmarc, bad) in enumerate(cases):
        name = f"t0109-parity-{i}.com"
        domain_rows.append(
            {
                "user_id": uid,
                "domain": name,
                "registrable_domain": name,
                "is_subdomain": False,
                "added_at": NOW,
            }
        )
        whois_rows.append(
            {
                "domain": name,
                "expires_at": NOW + timedelta(days=days) if days is not None else None,
                "status": (
                    [
                        [
                            "clientHold",
                            "serverHold",
                            "pendingDelete",
                            "redemptionPeriod",
                            "BLOCKED",
                            "failed",
                        ][(i // 2) % 6]
                    ]
                    if bad
                    else []
                ),
            }
        )
        ssl_rows.append(
            {
                "domain": name,
                "has_certificate": ssl_days is not None,
                "not_after": NOW + timedelta(days=ssl_days) if ssl_days is not None else None,
            }
        )
        email_rows.append(
            {
                "domain": name,
                "spf_record": "v=spf1" if bad else "",
                "dmarc_policy": dmarc,
                "dmarc_subpolicy": "reject" if dmarc == "" else None,
                "last_successful_check_at": NOW,
                "last_error": "failed" if bad else None,
            }
        )
    await s.execute(insert(UserDomain), domain_rows)
    await s.execute(insert(WhoisCache), whois_rows)
    await s.execute(insert(SSLCache), ssl_rows)
    await s.execute(insert(EmailIntelCache), email_rows)
    await s.commit()
    async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
        await fresh.execute(text("SET TIME ZONE 'Asia/Tokyo'"))
        stmt = (
            select(UserDomain, WhoisCache, SSLCache, EmailIntelCache, health_expression(NOW))
            .join(WhoisCache, WhoisCache.domain == UserDomain.domain)
            .join(SSLCache, SSLCache.domain == UserDomain.domain)
            .join(EmailIntelCache, EmailIntelCache.domain == UserDomain.domain)
            .where(UserDomain.user_id == uid)
        )
        expected_ssl = set()
        expected_dmarc = set()
        for ud, wh, ssl, email, sql_score in (await fresh.execute(stmt)).all():
            dto = _shape_domain(ud, wh, ssl, None, email, 0, now=NOW)
            assert sql_score == dto["health"], (ud.domain, sql_score, dto)
            if ssl.has_certificate and dto["ssl"]["daysLeft"] < 90:
                expected_ssl.add(ud.domain)
            if not email.last_error and not email.dmarc_policy and not email.dmarc_subpolicy:
                expected_dmarc.add(ud.domain)
        repo = WebAppPortfolioRepository(fresh)
        for f, expected in [("ssl_near", expected_ssl), ("no_dmarc", expected_dmarc)]:
            names = []
            for offset in range(0, len(cases), 200):
                rows, total = await repo.page(
                    uid, PortfolioQuery(filter=f, limit=200, offset=offset), NOW
                )
                assert total == len(expected)
                names.extend(ud.domain for ud, _ in rows)
            assert set(names) == expected
        # Convert timezone-aware expiry first: local next day is UTC today.
        wh = await fresh.get(WhoisCache, "t0109-parity-0.com")
        wh.expires_at = datetime(2026, 12, 11, 1, tzinfo=timezone(timedelta(hours=3)))
        await fresh.commit()
        rows, _ = await repo.page(uid, PortfolioQuery(filter="crit", q="t0109-parity-0.com"), NOW)
        assert (
            len(rows) == 1
            and _shape_domain(rows[0][0], rows[0][1], None, None, None, 0, now=NOW)["daysLeft"] == 0
        )


async def test_bulk_50k_one_page_uses_constant_batch_queries(owned):
    s, uid, _ = owned
    # One INSERT SELECT, never 50k individual inserts/HTTP calls.
    await s.execute(
        text(
            "INSERT INTO user_domains (user_id,domain,registrable_domain,is_subdomain) SELECT :uid, 't0109-bulk-' || n || '.com', 't0109-bulk-' || n || '.com', false FROM generate_series(1,50000) AS n"
        ),
        {"uid": uid},
    )
    await s.commit()
    statements = []

    def capture(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
        event.listen(fresh.bind.sync_engine, "before_cursor_execute", capture)
        try:
            result = await portfolio_page(
                fresh, uid, PortfolioQuery(sort="health", offset=25000), NOW
            )
        finally:
            event.remove(fresh.bind.sync_engine, "before_cursor_execute", capture)
        assert result["total"] == 50000 and len(result["items"]) == 50
        assert len(statements) == 8  # prior seven + one indexed own-intent batch read
        assert sum("whois_check_intents" in sql for sql in statements) == 1
        assert "LIMIT" in statements[1] and "OFFSET" in statements[1]
        assert all(" IN (" in sql for sql in statements[2:])


async def test_exact_unknown_failed_silent_problem_predicates_and_http(owned, monkeypatch):
    from contextlib import asynccontextmanager

    from aiohttp import web
    from aiohttp.test_utils import TestClient, TestServer

    from src.bot.webapp import api
    from src.db.models import User

    s, uid, oid = owned
    names = [f"t0109-filters-{i}.com" for i in range(9)]
    await s.execute(
        insert(UserDomain),
        [
            {
                "user_id": uid,
                "domain": d,
                "registrable_domain": d,
                "is_subdomain": False,
                "is_muted": i == 0,
                "notify_expiry": i != 1,
                "notify_ns_change": False,
                "notify_registrar_change": i != 1,
                "notify_status_change": i != 1,
            }
            for i, d in enumerate(names)
        ],
    )
    await s.execute(
        insert(WhoisCache),
        [
            {
                "domain": d,
                "expires_at": NOW + timedelta(days=400) if i != 0 else None,
                "status": ["redemptionPeriod"] if i == 2 else [],
            }
            for i, d in enumerate(names[:8])
        ],
    )
    await s.execute(
        insert(SSLCache),
        [
            {"domain": names[i], "has_certificate": cert, "not_after": expiry}
            for i, cert, expiry in [
                (0, True, None),
                (1, False, NOW),
                (2, True, NOW - timedelta(days=1)),
                (3, True, NOW + timedelta(days=90)),
            ]
        ],
    )
    await s.execute(
        insert(EmailIntelCache),
        [
            {
                "domain": names[i],
                "last_successful_check_at": success,
                "last_error": error,
                "dmarc_policy": policy,
                "dmarc_subpolicy": subpolicy,
            }
            for i, success, error, policy, subpolicy in [
                (0, None, None, None, None),
                (1, NOW, "failed", None, None),
                (2, NOW, None, None, None),
                (3, NOW, None, None, "reject"),
                (4, NOW, None, "none", None),
            ]
        ],
    )
    own = await GroupRepository(s).create(uid, name="Filter group", kind="client")
    foreign = await GroupRepository(s).create(oid, name="Foreign", kind="client")
    rows = (await s.execute(select(UserDomain).where(UserDomain.user_id == uid))).scalars().all()
    for row in rows:
        await GroupRepository(s).attach(uid, own.id, row.id)
    await s.execute(
        insert(Wishlist),
        [
            {"user_id": uid, "domain": d, "registrable_domain": d, "is_subdomain": False}
            for d in names
        ],
    )
    await s.commit()
    async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
        repo = WebAppPortfolioRepository(fresh)
        for f, expected in [
            ("silent", {names[0], names[1]}),
            ("nodata", {names[0], names[8]}),
            ("problem", {names[2]}),
            ("ssl_near", {names[2]}),
            ("no_dmarc", {names[2]}),
        ]:
            for group in (None, own.id):
                found, total = await repo.page(uid, PortfolioQuery(filter=f, group=group), NOW)
                assert total == len(expected) and {r.domain for r, _ in found} == expected

    @asynccontextmanager
    async def transaction():
        async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
            yield fresh

    @web.middleware
    async def auth(request, handler):
        request[WEBAPP_USER] = User(id=uid, telegram_id=9_809_001)
        return await handler(request)

    monkeypatch.setattr(api, "get_session", transaction)
    app = web.Application(middlewares=[auth])
    app.add_routes(api.routes)
    async with TestClient(TestServer(app)) as c:
        for url in [
            "/portfolio?sort=name&limit=2&offset=2",
            "/wishlist?sort=name&limit=2&offset=2",
            "/portfolio?filter=wish&sort=name&limit=2&offset=2",
        ]:
            response = await c.get(url)
            assert response.status == 200
            body = await response.json()
            assert body["total"] == 9 and [r["name"] for r in body["items"]] == names[2:4]
            assert all((r["id"] < 0) == r["isWishlist"] for r in body["items"])
        response = await c.get(
            "/portfolio", params={"group": str(own.id), "q": "filters-8", "filter": "nodata"}
        )
        assert response.status == 200 and (await response.json())["total"] == 1
        for url in [
            f"/portfolio?group={foreign.id}",
            f"/portfolio?group={foreign.id}&filter=wish",
            f"/wishlist?group={foreign.id}",
        ]:
            assert (await c.get(url)).status == 404
        assert (await (await c.get(f"/portfolio?group={own.id}&filter=wish")).json())["total"] == 0


async def test_parent_whois_original_ssl_email_and_missing_cache_health_parity(owned):
    s, uid, _ = owned
    parent = "t0109-parent.com"
    name = "t0109-sub.t0109-parent.com"
    await s.execute(
        insert(UserDomain),
        [
            {"user_id": uid, "domain": name, "registrable_domain": parent, "is_subdomain": True},
            {
                "user_id": uid,
                "domain": "t0109-missing.com",
                "registrable_domain": "t0109-missing.com",
                "is_subdomain": False,
            },
        ],
    )
    await s.execute(
        insert(WhoisCache),
        [
            {"domain": parent, "expires_at": NOW + timedelta(days=6), "registrar": "Parent needle"},
            {"domain": name, "expires_at": NOW + timedelta(days=400), "registrar": "Wrong source"},
        ],
    )
    await s.execute(
        insert(SSLCache),
        [
            {"domain": parent, "has_certificate": True, "not_after": NOW + timedelta(days=400)},
            {"domain": name, "has_certificate": True, "not_after": NOW + timedelta(days=1)},
        ],
    )
    await s.execute(
        insert(EmailIntelCache),
        [
            {
                "domain": parent,
                "last_successful_check_at": NOW,
                "last_error": None,
                "dmarc_policy": "reject",
            },
            {
                "domain": name,
                "last_successful_check_at": NOW,
                "last_error": None,
                "dmarc_policy": None,
            },
        ],
    )
    await s.commit()
    async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
        stmt = (
            select(UserDomain, WhoisCache, SSLCache, EmailIntelCache, health_expression(NOW))
            .select_from(UserDomain)
            .outerjoin(WhoisCache, WhoisCache.domain == UserDomain.registrable_domain)
            .outerjoin(SSLCache, SSLCache.domain == UserDomain.domain)
            .outerjoin(EmailIntelCache, EmailIntelCache.domain == UserDomain.domain)
            .where(UserDomain.user_id == uid)
        )
        for ud, wh, ssl, email, score in (await fresh.execute(stmt)).all():
            assert score == _shape_domain(ud, wh, ssl, None, email, 0, now=NOW)["health"]
        for f in ("crit", "ssl_near", "no_dmarc"):
            result = await portfolio_page(
                fresh, uid, PortfolioQuery(filter=f, q="parent needle"), NOW
            )
            assert result["total"] == 1 and result["items"][0]["name"] == name
            assert result["items"][0]["daysLeft"] == 6
            assert result["items"][0]["ssl"]["daysLeft"] == 1
            assert result["items"][0]["email"]["dmarc"] is None
