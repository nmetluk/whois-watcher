"""Shared HTTP producer snapshots: regenerate with python -m ... --write."""

import asyncio
import json
import os
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import create_autospec

import pytest
from aiogram import Bot, Dispatcher
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from tests.webapp_helpers import admitted_limiter

if __name__ == "__main__":
    for key, value in {
        "BOT_TOKEN": "123:TEST",
        "WEBHOOK_BASE_URL": "https://local.example",
        "WEBHOOK_SECRET": "synthetic",
        "POSTGRES_PASSWORD": "synthetic",
    }.items():
        os.environ.setdefault(key, value)

from src.bot import webhook
from src.bot.webapp import api
from src.bot.webapp.dependencies import WEBAPP_USER
from src.config.limits import Limits
from src.config.settings import Settings
from src.db.models import (
    DNSCache,
    DomainGroup,
    EmailIntelCache,
    SSLCache,
    User,
    UserDomain,
    WhoisCache,
    Wishlist,
)
from src.db.repositories import GroupRepository, WishlistRepository
from src.db.repositories.webapp_portfolio import WebAppPortfolioRepository
from src.services import webapp_portfolio, webapp_wishlist
from src.ssl.client import _parse_x509
from src.whois.parser import parse_whois_text
from tests.unit.test_ssl_client import _generate_self_signed

NOW = datetime(2026, 12, 10, 12, tzinfo=UTC)
ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "webapp/src/test/portfolio-fixtures.json"


class FrozenDateTime(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW if tz is not None else NOW.replace(tzinfo=None)


def samples():
    full = UserDomain(
        id=7,
        user_id=17,
        domain="xn--e1afmkfd.xn--p1ai",
        registrable_domain="xn--e1afmkfd.xn--p1ai",
        added_at=NOW,
        notify_expiry=True,
        notify_ns_change=False,
        notify_registrar_change=True,
        notify_status_change=True,
    )
    empty = UserDomain(
        id=8,
        user_id=17,
        domain="empty.example.com",
        registrable_domain="example.com",
        added_at=NOW,
        notify_expiry=False,
        notify_ns_change=False,
        notify_registrar_change=True,
        notify_status_change=False,
    )
    cache = WhoisCache(
        domain=full.domain,
        registrar="Fixture Registrar",
        expires_at=NOW + timedelta(days=10),
        created_at_registrar=NOW - timedelta(days=365),
        updated_at_registrar=NOW - timedelta(days=1),
        fetched_at=NOW,
        status=["clientHold"],
    )
    parsed = parse_whois_text(
        (ROOT / "tests/fixtures/whois/example_de.txt").read_text(encoding="utf-8"), "example.de"
    )
    assert parsed.is_registered is True and parsed.expires_at is None and parsed.registrar is None
    denic = WhoisCache(
        domain="example.de",
        expires_at=parsed.expires_at,
        registrar=parsed.registrar,
        status=parsed.status,
        last_successful_fetch_at=NOW,
        fetched_at=NOW,
    )
    registered = WhoisCache(
        domain="example.com",
        registrar=cache.registrar,
        expires_at=cache.expires_at,
        created_at_registrar=cache.created_at_registrar,
        updated_at_registrar=cache.updated_at_registrar,
        fetched_at=cache.fetched_at,
        status=cache.status,
    )
    wishes = [
        (
            Wishlist(
                id=9,
                user_id=17,
                domain="denic.example.de",
                registrable_domain="example.de",
                is_subdomain=True,
                added_at=NOW,
            ),
            denic,
        ),
        (
            Wishlist(
                id=10,
                user_id=17,
                domain=full.domain,
                registrable_domain=full.domain,
                is_subdomain=False,
                added_at=NOW,
            ),
            None,
        ),
        (
            Wishlist(
                id=11,
                user_id=17,
                domain="reg.example.com",
                registrable_domain="example.com",
                is_subdomain=True,
                added_at=NOW,
            ),
            registered,
        ),
        (
            Wishlist(
                id=12,
                user_id=17,
                domain="error.example.com",
                registrable_domain="example.com",
                is_subdomain=True,
                added_at=NOW,
            ),
            WhoisCache(domain="example.com", last_error="synthetic", fetched_at=NOW),
        ),
    ]
    return full, empty, cache, wishes


async def http_samples(monkeypatch, mounted):
    full, empty, cache, wishes = samples()
    repo = create_autospec(WebAppPortfolioRepository, instance=True)
    groups = create_autospec(GroupRepository, instance=True)
    wishlist = create_autospec(WishlistRepository, instance=True)
    repo.caches.return_value = (
        {
            full.domain: SSLCache(
                domain=full.domain,
                has_certificate=True,
                not_after=NOW + timedelta(days=20),
                issuer_cn="Fixture CA",
            )
        },
        {
            full.domain: DNSCache(
                domain=full.domain,
                a_records=["192.0.2.1"],
                aaaa_records=[],
                ns_records=["ns.example.com"],
                asn_set=[64512],
            )
        },
        {
            full.domain: EmailIntelCache(
                domain=full.domain,
                mx_records=[{"host": "mx.example.com"}],
                spf_record="v=spf1 -all",
                dkim_selectors=["fixture"],
                dmarc_policy="reject",
            )
        },
        {full.registrable_domain: 3},
    )
    parsed_ssl = _parse_x509(
        full.domain, _generate_self_signed(common_name=" ", issuer_org="Test CA")
    )
    assert parsed_ssl.has_certificate is True
    assert parsed_ssl.issuer_cn == " " and parsed_ssl.issuer_o == "Test CA"
    ssl_caches = repo.caches.return_value[0]
    ordinary_ssl = ssl_caches[full.domain]
    whitespace_ssl = SSLCache(
        domain=parsed_ssl.domain,
        has_certificate=parsed_ssl.has_certificate,
        not_after=parsed_ssl.not_after,
        issuer_cn=parsed_ssl.issuer_cn,
        issuer_o=parsed_ssl.issuer_o,
    )
    groups.get.return_value = DomainGroup(id=11, user_id=17, name="Fixture group", kind="personal")
    groups.groups_by_user_domain_ids.return_value = {7: [11]}
    monkeypatch.setattr(
        webapp_portfolio,
        "WebAppPortfolioRepository",
        create_autospec(WebAppPortfolioRepository, return_value=repo),
    )
    monkeypatch.setattr(
        webapp_portfolio, "GroupRepository", create_autospec(GroupRepository, return_value=groups)
    )
    monkeypatch.setattr(
        api, "WishlistRepository", create_autospec(WishlistRepository, return_value=wishlist)
    )
    monkeypatch.setattr(api, "datetime", FrozenDateTime)
    monkeypatch.setattr(webapp_wishlist, "datetime", FrozenDateTime)

    @asynccontextmanager
    async def session():
        yield create_autospec(AsyncSession, instance=True)

    monkeypatch.setattr(api, "get_session", session)

    @web.middleware
    async def identity(request, handler):
        request[WEBAPP_USER] = User(id=17, telegram_id=1700)
        return await handler(request)

    monkeypatch.setattr(api, "create_webapp_auth_middleware", lambda settings: identity)
    settings = Settings(
        bot_token="123:TEST", webhook_base_url="https://local.example", webhook_secret="synthetic"
    )
    bot = Bot("123:TEST")
    if mounted:
        app = webhook.create_app(
            rate_limiter=admitted_limiter(),
            bot=bot,
            dp=Dispatcher(),
            settings=settings,
            redis=create_autospec(Redis, instance=True),
        )
        app.on_startup.clear()
        app.on_shutdown.clear()
        app.on_cleanup.clear()
        prefix = "/api/webapp"
    else:
        app = api.create_webapp_app(
            rate_limiter=admitted_limiter(), settings=settings, limits=Limits()
        )
        prefix = ""
    cases = {
        "tracked": ({"limit": 2}, [(full, cache), (empty, None)], 7),
        "tracked_group": (
            {
                "group": 11,
                "q": " \u0085пример.рф\u0085 ",
                "sort": "health",
                "limit": 2,
                "offset": 2,
            },
            [(full, cache)],
            3,
        ),
        "wish_legacy": ({"filter": "wish"}, wishes, 4),
        "wish_group": (
            {
                "filter": "wish",
                "group": 11,
                "sort": "name",
                "q": " example ",
                "limit": 2,
                "offset": 2,
            },
            wishes[2:],
            4,
        ),
        "ssl_whitespace": ({}, [(full, cache)], 1),
        "fresh_success": ({}, [(full, cache)], 1),
        "empty": ({}, [], 0),
        "past_last": ({"offset": 50}, [], 50),
    }
    result = {}
    try:
        async with TestClient(TestServer(app)) as client:
            for key, (query, rows, total) in cases.items():
                ssl_caches[full.domain] = (
                    whitespace_ssl if key == "ssl_whitespace" else ordinary_ssl
                )
                cache.last_result_code = "ok" if key == "fresh_success" else None
                cache.last_successful_fetch_at = NOW if key == "fresh_success" else None
                cache.fail_count = 0
                cache.last_error = None
                repo.page.return_value = (rows, total)
                repo.wishlist_page.return_value = (rows, total)
                wishlist.list_with_whois.return_value = (rows, total)
                response = await client.get(prefix + "/portfolio", params=query)
                assert response.status == 200
                result[key] = {"request": query, "response": await response.json()}
    finally:
        await bot.session.close()
    return result


@pytest.mark.parametrize("mounted", [False, True])
async def test_canonical_http_producers_match_shared_frontend_fixture(monkeypatch, mounted):
    assert await http_samples(monkeypatch, mounted) == json.loads(
        FIXTURE.read_text(encoding="utf-8")
    )


if __name__ == "__main__":
    import sys

    if sys.argv[1:] != ["--write"]:
        raise SystemExit("Use --write to regenerate synthetic HTTP producer fixtures")
    with pytest.MonkeyPatch.context() as patch:
        generated = asyncio.run(http_samples(patch, False))
    FIXTURE.write_text(json.dumps(generated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
