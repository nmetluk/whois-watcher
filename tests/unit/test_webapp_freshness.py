"""Signed public factories: own cache freshness reads, no lookup/queue/write."""

from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from unittest.mock import create_autospec

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.webapp import api
from src.db.models import UserDomain, WhoisCache
from src.db.repositories import DomainRepository, SubdomainEnumCacheRepository, WhoisCacheRepository
from src.db.repositories.webapp_portfolio import WebAppPortfolioRepository
from src.services.whois_facade import WhoisFacade
from tests.webapp_helpers import admitted_limiter
from tests.webapp_rate_helpers import signed_client


@pytest.mark.parametrize("mounted", [False, True])
async def test_signed_detail_parent_targets_timezone_privacy_ownership_no_side_effects(
    monkeypatch, mounted
):
    now = datetime.now(UTC)
    ud = UserDomain(
        id=23,
        user_id=17,
        domain="child.example.com",
        registrable_domain="example.com",
        is_subdomain=True,
        track_dns=True,
        track_ssl=True,
        track_email=True,
        is_muted=False,
    )
    cache = WhoisCache(
        domain="example.com",
        last_successful_fetch_at=now - timedelta(hours=2),
        fetched_at=now - timedelta(hours=1),
        last_result_code="timeout",
        last_error="PRIVATE SQL token 192.0.2.1",
        fail_count=1,
    )
    domains = create_autospec(DomainRepository, instance=True)
    domains.get_by_id.side_effect = lambda uid, did: ud if (uid, did) == (17, 23) else None
    domains.bulk_existing_for_user.return_value = set()
    whois = create_autospec(WhoisCacheRepository, instance=True)
    whois.get.return_value = cache
    subs = create_autospec(SubdomainEnumCacheRepository, instance=True)
    subs.get.return_value = None
    repo = create_autospec(WebAppPortfolioRepository, instance=True)
    repo.pending_tracked.return_value = {23}
    lookup = create_autospec(
        WhoisFacade.get_or_fetch, side_effect=AssertionError("GET must not lookup")
    )

    @asynccontextmanager
    async def transaction():
        yield create_autospec(AsyncSession, instance=True)

    async with signed_client(monkeypatch, mounted, limiter=admitted_limiter(), user_id=17) as (
        client,
        prefix,
        headers,
        users,
        _,
        queue,
        audit,
    ):
        users.get_by_telegram_id.return_value.timezone = "Europe/Berlin"
        monkeypatch.setattr(api, "get_session", transaction)
        for name, cls, value in [
            ("DomainRepository", DomainRepository, domains),
            ("WhoisCacheRepository", WhoisCacheRepository, whois),
            ("SubdomainEnumCacheRepository", SubdomainEnumCacheRepository, subs),
            ("WebAppPortfolioRepository", WebAppPortfolioRepository, repo),
        ]:
            monkeypatch.setattr(api, name, create_autospec(cls, return_value=value))
        monkeypatch.setattr(
            api, "_batch_caches", create_autospec(api._batch_caches, return_value=({}, {}, {}, {}))
        )
        monkeypatch.setattr(
            api, "_batch_groups", create_autospec(api._batch_groups, return_value={})
        )
        monkeypatch.setattr(WhoisFacade, "get_or_fetch", lookup)
        assert (await client.get(prefix + "/domain/23")).status == 401
        for _ in range(2):
            response = await client.get(prefix + "/domain/23", headers=headers)
            assert response.status == 200
            body = await response.json()
            f = body["freshness"]
            assert f["displayTimezone"] == "Europe/Berlin"
            assert (
                f["whois"]["target"] == "example.com" and f["dns"]["target"] == "child.example.com"
            )
            assert f["whois"]["state"] == "stale" and f["whois"]["work"] == "pending"
            assert f["whois"]["error"] == {"code": "timeout"}
            assert "PRIVATE" not in str(f) and "SQL" not in str(f)
        for did in ["24", "999", "-1", "9223372036854775808"]:
            assert (await client.get(prefix + "/domain/" + did, headers=headers)).status == 404
        domains.get_by_id.assert_any_await(17, 24)
        whois.get.assert_awaited_with("example.com")
        whois.upsert.assert_not_awaited()
        queue.enqueue_job.assert_not_awaited()
        audit.assert_not_awaited()
        lookup.assert_not_awaited()
        assert repo.pending_tracked.await_count == 2
