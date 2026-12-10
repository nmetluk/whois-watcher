"""Validated query, scoped service and HTTP contracts using ORM/autospec."""

from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta, timezone
from unittest.mock import create_autospec

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.webapp import api
from src.bot.webapp.dependencies import WEBAPP_LIMITS, WEBAPP_USER
from src.config.limits import Limits
from src.db.models import DomainGroup, User, UserDomain, WhoisCache, Wishlist
from src.db.repositories import GroupRepository
from src.db.repositories.webapp_portfolio import WebAppPortfolioRepository
from src.services import webapp_portfolio as service
from src.utils.portfolio_query import (
    FILTERS,
    SORTS,
    PortfolioQuery,
    PortfolioQueryError,
    search_terms,
)


@pytest.mark.parametrize(
    "values,error",
    [
        ({"filter": "bad"}, "invalid_filter"),
        ({"sort": "bad"}, "invalid_sort"),
        *[
            ({k: v}, "invalid_pagination")
            for k, v in [
                ("limit", "0"),
                ("limit", "201"),
                ("limit", "x"),
                ("limit", ""),
                ("offset", "-1"),
                ("offset", "9223372036854775808"),
                ("offset", "１"),
                ("offset", "1.0"),
            ]
        ],
        ({"q": "x" * 513}, "query_too_long"),
        ({"group": "-1"}, "not found"),
    ],
)
def test_query_rejects_invalid(values, error):
    with pytest.raises(PortfolioQueryError, match=error):
        PortfolioQuery.parse(values, 512)


def test_defaults_idn_and_literal_terms():
    assert PortfolioQuery.parse({}, 512) == PortfolioQuery()
    assert PortfolioQuery.parse({}, 512, wishlist=True).sort == "added"
    assert (
        PortfolioQuery.parse({"q": "  ПРИМЕР.РФ  ", "offset": "9223372036854775807"}, 512).q
        == "ПРИМЕР.РФ"
    )
    assert "xn--e1afmkfd.xn--p1ai" in search_terms("ПРИМЕР.РФ")
    assert "xn--e1afmkfd" in search_terms("пример")
    assert search_terms("a%_\\") == {"a%_\\"}


@pytest.fixture
def boundaries(monkeypatch):
    repo = create_autospec(WebAppPortfolioRepository, instance=True)
    groups = create_autospec(GroupRepository, instance=True)
    repo.page.return_value = ([], 207)
    repo.wishlist_page.return_value = ([], 0)
    repo.caches.return_value = ({}, {}, {}, {})
    groups.get.return_value = DomainGroup(id=11, user_id=17, name="Own", kind="client")
    groups.groups_by_user_domain_ids.return_value = {}
    monkeypatch.setattr(
        service,
        "WebAppPortfolioRepository",
        create_autospec(WebAppPortfolioRepository, return_value=repo),
    )
    monkeypatch.setattr(
        service, "GroupRepository", create_autospec(GroupRepository, return_value=groups)
    )

    @asynccontextmanager
    async def transaction():
        yield create_autospec(AsyncSession, instance=True)

    monkeypatch.setattr(api, "get_session", transaction)
    return repo, groups


@asynccontextmanager
async def client():
    @web.middleware
    async def auth(request, handler):
        request[WEBAPP_USER] = User(id=17, telegram_id=17)
        return await handler(request)

    app = web.Application(middlewares=[auth])
    app[WEBAPP_LIMITS] = Limits(webapp_search_max_chars=512)
    app.add_routes(api.routes)
    async with TestClient(TestServer(app)) as c:
        yield c


@pytest.mark.parametrize("filter_name", sorted(FILTERS - {"wish"}))
@pytest.mark.parametrize("sort", sorted(SORTS))
async def test_http_passes_one_complete_query_to_scoped_repository(boundaries, filter_name, sort):
    repo, groups = boundaries
    async with client() as c:
        r = await c.get(
            "/portfolio",
            params={
                "filter": filter_name,
                "sort": sort,
                "q": " Registrar ",
                "group": "11",
                "limit": "3",
                "offset": "201",
            },
        )
        assert r.status == 200
        assert await r.json() == {
            "items": [],
            "total": 207,
            "limit": 3,
            "offset": 201,
            "filter": filter_name,
            "sort": sort,
            "q": "Registrar",
        }
    uid, query, now = repo.page.call_args.args
    assert uid == 17 and query == PortfolioQuery("Registrar", filter_name, sort, 3, 201, 11)
    assert now.tzinfo == UTC
    groups.get.assert_awaited_once_with(17, 11)
    repo.caches.assert_awaited_once_with([])


async def test_group_wishlist_empty_and_foreign_missing_404(boundaries):
    repo, groups = boundaries
    async with client() as c:
        r = await c.get("/portfolio?filter=wish&group=11")
        assert r.status == 200 and (await r.json())["total"] == 0
        repo.wishlist_page.assert_awaited_once()
        groups.get.return_value = None
        for url in ("/portfolio?group=99", "/wishlist?group=99", "/wishlist?group=0"):
            r = await c.get(url)
            assert r.status == 404
    repo.page.assert_not_awaited()


@pytest.mark.parametrize(
    "params,error",
    [
        ({"limit": "201"}, "invalid_pagination"),
        ({"filter": "unknown"}, "invalid_filter"),
        ({"sort": "backwards"}, "invalid_sort"),
        ({"q": "a" * 513}, "query_too_long"),
    ],
)
async def test_http_rejects_before_db(boundaries, params, error):
    async with client() as c:
        r = await c.get("/portfolio", params=params)
        assert r.status == 400 and await r.json() == {"error": error}
    boundaries[0].page.assert_not_awaited()


async def test_actual_orm_shape_uses_same_now_and_batch_membership(boundaries):
    repo, groups = boundaries
    now = datetime(2026, 12, 10, 23, 59, tzinfo=UTC)
    ud = UserDomain(
        id=4,
        user_id=17,
        domain="sub.example.com",
        registrable_domain="example.com",
        added_at=now,
        notify_expiry=True,
        notify_ns_change=False,
        notify_registrar_change=True,
        notify_status_change=True,
    )
    cache = WhoisCache(
        domain="example.com",
        expires_at=datetime(2026, 12, 11, 1, tzinfo=timezone(timedelta(hours=3))),
    )
    repo.page.return_value = ([(ud, cache)], 1)
    groups.groups_by_user_domain_ids.return_value = {4: [11]}
    result = await service.portfolio_page(
        create_autospec(AsyncSession, instance=True), 17, PortfolioQuery(), now
    )
    assert result["items"][0]["daysLeft"] == 0
    assert result["items"][0]["groups"] == [11]
    repo.caches.assert_awaited_once_with(["sub.example.com"])
    groups.groups_by_user_domain_ids.assert_awaited_once_with([4])


@pytest.mark.parametrize("path", ["/wishlist", "/portfolio?filter=wish"])
async def test_wishlist_http_forwards_literal_search_global_sort_and_page(
    boundaries, monkeypatch, path
):
    from src.db.repositories import WishlistRepository

    repo = create_autospec(WishlistRepository, instance=True)
    row = Wishlist(
        id=7,
        user_id=17,
        domain="xn--e1afmkfd.xn--p1ai",
        registrable_domain="xn--e1afmkfd.xn--p1ai",
        is_subdomain=False,
        added_at=datetime.now(UTC),
    )
    repo.list_with_whois.return_value = ([(row, None)], 250)
    monkeypatch.setattr(
        api, "WishlistRepository", create_autospec(WishlistRepository, return_value=repo)
    )
    async with client() as c:
        response = await c.get(
            path + ("&" if "?" in path else "?") + "q=%25_&sort=name&limit=2&offset=200"
        )
        assert response.status == 200
        body = await response.json()
        assert body["total"] == 250 and body["offset"] == 200 and body["items"][0]["id"] == -7
    repo.list_with_whois.assert_awaited_once_with(17, q="%_", sort="name", limit=2, offset=200)
