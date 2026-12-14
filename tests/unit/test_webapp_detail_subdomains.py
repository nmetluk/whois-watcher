"""Signed detail keeps membership inputs and displayed CT names in one bounded order."""

from contextlib import asynccontextmanager
from unittest.mock import create_autospec

import pytest
import structlog
from sqlalchemy.dialects.postgresql.asyncpg import dialect
from sqlalchemy.engine import Result, ScalarResult
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.webapp import api
from src.db.models import SubdomainEnumCache
from src.db.repositories import DomainRepository, SubdomainEnumCacheRepository, WhoisCacheRepository
from src.db.repositories.webapp_portfolio import WebAppPortfolioRepository
from tests.unit.test_webapp_settings import make_domain
from tests.webapp_helpers import admitted_limiter
from tests.webapp_rate_helpers import signed_client

CASES = [("absent", 0), ("legacy_null", 0), ("list", 0), ("list", 100), ("list", 101)]


def cached_names(count: int, parent: str = "example.com") -> list[str]:
    """An intentionally non-alphabetic stored order, with an IDN near the front."""
    return [
        "z." + parent,
        "xn--bcher-kva." + parent,
        "a." + parent,
        *(f"s{i:03d}." + parent for i in range(count)),
    ][:count]


@pytest.mark.parametrize("mounted", [False, True])
@pytest.mark.parametrize("kind,count", CASES)
async def test_signed_detail_queries_only_displayed_names(monkeypatch, mounted, kind, count):
    names = cached_names(count)
    row = (
        None
        if kind == "absent"
        else SubdomainEnumCache(
            registrable_domain="example.com", subdomains=None if kind == "legacy_null" else names
        )
    )
    sql = create_autospec(AsyncSession, instance=True)
    result = create_autospec(Result, instance=True)
    scalars = create_autospec(ScalarResult, instance=True)
    result.scalars.return_value = scalars
    compiled_params = []

    async def execute(statement):
        compiled = statement.compile(dialect=dialect(), compile_kwargs={"render_postcompile": True})
        compiled_params.append(compiled.params)
        assert compiled.params["user_id_1"] == 17
        scalars.all.return_value = names[:1]  # The visible IDN belongs only to another user.
        return result

    sql.execute.side_effect = execute
    domains = create_autospec(DomainRepository, instance=True)
    domains.get_by_id.side_effect = lambda uid, did: (
        make_domain() if (uid, did) == (17, 23) else None
    )
    domains.bulk_existing_for_user.side_effect = DomainRepository(sql).bulk_existing_for_user
    whois = create_autospec(WhoisCacheRepository, instance=True)
    whois.get.return_value = None
    subs = create_autospec(SubdomainEnumCacheRepository, instance=True)
    subs.get.return_value = row
    portfolio = create_autospec(WebAppPortfolioRepository, instance=True)
    portfolio.pending_tracked.return_value = set()

    @asynccontextmanager
    async def transaction():
        yield sql

    async with signed_client(monkeypatch, mounted, limiter=admitted_limiter(), user_id=17) as (
        client,
        prefix,
        headers,
        _,
        _,
        queue,
        audit,
    ):
        monkeypatch.setattr(api, "get_session", transaction)
        for name, cls, value in [
            ("DomainRepository", DomainRepository, domains),
            ("WhoisCacheRepository", WhoisCacheRepository, whois),
            ("SubdomainEnumCacheRepository", SubdomainEnumCacheRepository, subs),
            ("WebAppPortfolioRepository", WebAppPortfolioRepository, portfolio),
        ]:
            monkeypatch.setattr(api, name, create_autospec(cls, return_value=value))
        monkeypatch.setattr(
            api, "_batch_caches", create_autospec(api._batch_caches, return_value=({}, {}, {}, {}))
        )
        monkeypatch.setattr(
            api, "_batch_groups", create_autospec(api._batch_groups, return_value={})
        )
        assert (await client.get(prefix + "/domain/23")).status == 401
        response = await client.get(prefix + "/domain/23", headers=headers)
        assert response.status == 200
        body = await response.json()
        _, requested = domains.bulk_existing_for_user.await_args.args
        expected = min(count, 100)
        binds = len(compiled_params[0]) if compiled_params else 0
        structlog.get_logger(__name__).info(
            "detail_subdomain_query_probe",
            storage="compiled",
            mounted=mounted,
            cache=kind,
            cached_names=count,
            requested_names=len(requested),
            sql_binds=binds,
            response_entries=len(body["subdomains"]),
            response_bytes=len(await response.read()),
        )
        assert (len(requested), binds, len(body["subdomains"])) == (
            expected,
            expected + 1 if expected else 0,
            expected,
        )
        assert requested == [item["name"] for item in body["subdomains"]] == names[:100]
        assert sql.execute.await_count == (1 if names else 0)
        if names:
            assert body["subdomains"][0] == {"name": names[0], "unicode": names[0], "tracked": True}
            assert body["subdomains"][1] == {
                "name": names[1],
                "unicode": "bücher.example.com",
                "tracked": False,
            }
        if row is not None:
            assert row.subdomains == (None if kind == "legacy_null" else names)
        assert (await client.get(prefix + "/domain/24", headers=headers)).status == 404
        domains.bulk_existing_for_user.assert_awaited_once_with(17, names[:100])
        queue.enqueue_job.assert_not_awaited()
        audit.assert_not_awaited()
