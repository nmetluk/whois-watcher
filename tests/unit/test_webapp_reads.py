"""Read DTO, HTTP validation, real ORM shaping and true RU/EN templates."""

from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, timedelta, timezone
from unittest.mock import create_autospec

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.webapp import api
from src.bot.webapp.dependencies import WEBAPP_USER
from src.config.settings import Settings
from src.db.models import SentNotification, User, UserDomain, WhoisCache
from src.db.repositories.webapp_portfolio import WebAppPortfolioRepository
from src.db.repositories.webapp_reads import WebAppReadRepository
from src.services import webapp_reads as service
from src.utils.notification_kinds import CHANGE_TYPES, SSL_TYPES
from src.utils.portfolio_query import PortfolioQueryError
from src.utils.webapp_read_contracts import AlertsQuery, CalendarQuery, StatisticsDTO
from tests.webapp_helpers import admitted_limiter

NOW = datetime(2026, 12, 10, 23, 59, tzinfo=UTC)


def empty_stats():
    return StatisticsDTO.model_validate(
        {
            **dict.fromkeys(
                [
                    "totalDomains",
                    "withExpiry",
                    "withoutExpiry",
                    "expired",
                    "expiring7",
                    "expiring30",
                    "sslNear",
                    "noDmarc",
                    "silentWhois",
                    "wishlistCount",
                ],
                0,
            ),
            "avgHealth": None,
            "renewalBudget": None,
            "distribution": dict.fromkeys(["0-30", "30-90", "90+", "expired", "nodata"], 0),
            "topRisks": [],
        }
    )


@pytest.mark.parametrize(
    "month",
    [
        "",
        "2026-1",
        "2026-13",
        "2026-00",
        "0000-01",
        "9999-12",
        "2026-01-more",
        "2026-01-01",
        "x",
        "２０２６-０１",
    ],
)
def test_calendar_strict_invalid_month(month):
    with pytest.raises(PortfolioQueryError, match="invalid_month"):
        CalendarQuery.parse({"month": month}, NOW)


@pytest.mark.parametrize("day", ["", "2026-12-32", "2026-11-30", "2026-12-1", "2026-12-10-more"])
def test_calendar_strict_day(day):
    with pytest.raises(PortfolioQueryError, match="invalid_day"):
        CalendarQuery.parse({"month": "2026-12", "day": day}, NOW)


def test_calendar_defaults_boundaries_and_shared_pagination():
    assert CalendarQuery.parse({}, NOW).month == date(2026, 12, 1)
    assert CalendarQuery.parse({"month": "0001-01"}, NOW).end == date(1, 2, 1)
    assert CalendarQuery.parse({"month": "9998-12"}, NOW).end == date(9999, 1, 1)
    assert (
        CalendarQuery.parse(
            {"month": "2024-02", "day": "2024-02-29", "offset": str((1 << 63) - 1)}, NOW
        ).offset
        == (1 << 63) - 1
    )
    assert AlertsQuery.parse({}) == AlertsQuery()


@pytest.fixture
def repos(monkeypatch):
    read = create_autospec(WebAppReadRepository, instance=True)
    portfolio = create_autospec(WebAppPortfolioRepository, instance=True)
    read.statistics.side_effect = lambda *args: empty_stats()
    read.risks.return_value = []
    portfolio.caches.return_value = ({}, {}, {}, {})
    read.calendar.return_value = ({}, [], 0)
    read.alerts.return_value = ([], 0)
    monkeypatch.setattr(
        service, "WebAppReadRepository", create_autospec(WebAppReadRepository, return_value=read)
    )
    monkeypatch.setattr(
        service,
        "WebAppPortfolioRepository",
        create_autospec(WebAppPortfolioRepository, return_value=portfolio),
    )

    @asynccontextmanager
    async def transaction():
        yield create_autospec(AsyncSession, instance=True)

    monkeypatch.setattr(api, "get_session", transaction)
    monkeypatch.setattr(api, "audit", create_autospec(api.audit))
    return read, portfolio


@asynccontextmanager
async def client(lang="ru"):
    @web.middleware
    async def auth(request, handler):
        request[WEBAPP_USER] = User(id=17, telegram_id=17, language=lang)
        return await handler(request)

    app = web.Application(middlewares=[auth])
    app.add_routes(api.routes)
    async with TestClient(TestServer(app)) as c:
        yield c


@pytest.mark.parametrize(
    "path", ["/statistics", "/dashboard", "/calendar", "/alerts", "/alerts/read"]
)
async def test_production_auth_stays_required(path, repos):
    app = api.create_webapp_app(
        rate_limiter=admitted_limiter(),
        settings=Settings(
            bot_token="123:TEST", webhook_base_url="https://example.com", webhook_secret="secret"
        ),
    )
    async with TestClient(TestServer(app)) as c:
        r = await (c.post(path, json={"ids": [1]}) if path.endswith("/read") else c.get(path))
        assert r.status == 401
    repos[0].statistics.assert_not_awaited()


async def test_dashboard_statistics_shared_dto_empty_null_and_owner(repos):
    async with client() as c:
        a = await (await c.get("/statistics")).json()
        b = await (await c.get("/dashboard")).json()
    assert a == b == empty_stats().model_dump(mode="json", by_alias=True)
    assert a["avgHealth"] is None and a["renewalBudget"] is None
    assert all(call.args[0] == 17 for call in repos[0].statistics.call_args_list)


@pytest.mark.parametrize(
    "url,error",
    [
        ("/calendar?month=bad", "invalid_month"),
        ("/calendar?month=2026-12&day=2026-11-01", "invalid_day"),
        ("/calendar?limit=201", "invalid_pagination"),
        ("/calendar?offset=-1", "invalid_pagination"),
        ("/alerts?filter=unread", "invalid_filter"),
        ("/alerts?filter=anything", "invalid_filter"),
        ("/alerts?limit=0", "invalid_pagination"),
        ("/alerts?offset=9223372036854775808", "invalid_pagination"),
    ],
)
async def test_http_strict_params_before_db(repos, url, error):
    async with client() as c:
        r = await c.get(url)
        assert r.status == 400 and await r.json() == {"error": error}
    repos[0].calendar.assert_not_awaited()
    repos[0].alerts.assert_not_awaited()


async def test_calendar_actual_utc_rows_not_display_date_parsing(repos):
    repos[0].calendar.return_value = (
        {"2026-12-10": 201},
        [(77, "example.com", datetime(2026, 12, 11, 1, tzinfo=timezone(timedelta(hours=3))))],
        201,
    )
    async with client() as c:
        body = await (
            await c.get("/calendar?month=2026-12&day=2026-12-10&offset=200&limit=1")
        ).json()
    assert body["agenda"][0]["id"] == 77 and body["agenda"][0]["dateIso"] == "2026-12-10"
    assert body["agenda"][0]["date"] == "10.12.2026"
    assert body["total"] == 201 and body["heat"]["2026-12-10"] == 201
    assert repos[0].calendar.call_args.args == (
        17,
        CalendarQuery(date(2026, 12, 1), date(2026, 12, 10), 1, 200),
    )


@pytest.mark.parametrize("lang", ["ru", "en"])
@pytest.mark.parametrize("kind", sorted(CHANGE_TYPES | SSL_TYPES | {"expiry", "future_type"}))
def test_every_sender_kind_uses_real_locale_and_zero_days(kind, lang):
    text = service.alert_text(kind, 0, lang)
    assert "webapp." not in text and "0" in text
    assert ("Days before expiry" if lang == "en" else "Дней до истечения") in text
    if kind == "future_type":
        assert text.startswith("Notification" if lang == "en" else "Уведомление")


async def test_journal_id_is_not_tracked_id_and_read_state_explicit(repos):
    row = SentNotification(
        id=999, user_id=17, domain="own.com", notification_type="expiry", days_before=0, sent_at=NOW
    )
    orphan = SentNotification(
        id=1000, user_id=17, domain="wish-only.com", notification_type="future_type", sent_at=NOW
    )
    repos[0].alerts.return_value = ([(row, 77), (orphan, None)], 123)
    async with client("en") as c:
        body = await (await c.get("/alerts?filter=all&limit=2&offset=50")).json()
        assert body["readStateSupported"] is False and body["unreadCount"] is None
        assert body["items"][0]["id"] == 999 and body["items"][0]["domainId"] == 77
        assert body["items"][0]["unread"] is None and body["items"][0]["daysBefore"] == 0
        assert body["items"][1]["domainId"] is None and body["items"][1]["text"] == "Notification"
        r = await c.post("/alerts/read", json={"ids": [999]})
        assert r.status == 501 and await r.json() == {"error": "read_state_unavailable"}
    api.audit.assert_not_awaited()


async def test_risks_actual_orm_one_bounded_batch_and_health(repos):
    ud = UserDomain(
        id=77,
        user_id=17,
        domain="sub.example.com",
        registrable_domain="example.com",
        added_at=NOW,
        notify_expiry=True,
        notify_ns_change=False,
        notify_registrar_change=True,
        notify_status_change=True,
    )
    cache = WhoisCache(
        domain="example.com", expires_at=NOW - timedelta(days=1), status=["clientHold"]
    )
    repos[0].risks.return_value = [(ud, cache)]
    result = await service.statistics(create_autospec(AsyncSession, instance=True), 17, NOW)
    assert result.top_risks[0].id == 77 and result.top_risks[0].health == 0
    repos[1].caches.assert_awaited_once_with(["sub.example.com"])


@pytest.mark.parametrize(
    "path,method",
    [
        ("/statistics", "statistics"),
        ("/dashboard", "statistics"),
        ("/calendar", "calendar"),
        ("/alerts", "alerts"),
    ],
)
async def test_db_failure_does_not_report_successful_empty(repos, path, method):
    getattr(repos[0], method).side_effect = RuntimeError("synthetic read failure")
    async with client() as c:
        response = await c.get(path)
        assert response.status == 500
    api.audit.assert_not_awaited()
