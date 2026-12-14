"""Committed CT cache -> signed detail -> actual asyncpg membership bind count."""

from unittest.mock import create_autospec
from uuid import uuid4

import pytest
import structlog
from sqlalchemy import delete, event
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import SubdomainEnumCache
from src.db.repositories import DomainRepository, UserRepository
from tests.integration.test_webapp_domain_ids_integration import domain_client
from tests.unit.test_webapp_detail_subdomains import CASES, cached_names

pytestmark = pytest.mark.arq


@pytest.mark.parametrize("mounted", [False, True])
@pytest.mark.parametrize("kind,count", CASES)
async def test_committed_detail_bounds_membership_and_scopes_owners(
    real_db_session, monkeypatch, mounted, kind, count
):
    s = real_db_session
    owner = await UserRepository(s).create(int(uuid4().hex[:12], 16))
    other = await UserRepository(s).create(int(uuid4().hex[:12], 16))
    parent = "detail-" + uuid4().hex[:12] + ".com"
    names = cached_names(count, parent)
    domains = DomainRepository(s)
    own_card = await domains.add(owner.id, parent)
    other_card = await domains.add(other.id, parent)
    if names:
        await domains.add(owner.id, names[0], note="Synthetic retained note")
        await domains.add(other.id, names[1])
        if count > 100:
            await domains.add(owner.id, names[-1])
    if kind != "absent":
        s.add(
            SubdomainEnumCache(
                registrable_domain=parent, subdomains=None if kind == "legacy_null" else names
            )
        )
    await s.commit()
    requested, executed = [], []
    original = DomainRepository.bulk_existing_for_user

    async def membership(repo, user_id, values):
        values = list(values)
        requested.append((user_id, values))
        return await original(repo, user_id, values)

    monkeypatch.setattr(
        DomainRepository,
        "bulk_existing_for_user",
        create_autospec(original, side_effect=membership),
    )

    def capture(conn, cursor, statement, parameters, context, executemany):
        sql = " ".join(statement.split()).lower()
        if sql.startswith("select user_domains.domain from") and " in (" in sql:
            assert not executemany
            executed.append(tuple(parameters))

    event.listen(s.bind.sync_engine, "before_cursor_execute", capture)
    try:
        expected = min(count, 100)
        for user, card, foreign_card, tracked_index in (
            (owner, own_card, other_card, 0),
            (other, other_card, own_card, 1),
        ):
            before = len(executed)
            with monkeypatch.context() as context:
                async with domain_client(s.bind, context, user, mounted) as (client, prefix):
                    response = await client.get(prefix + f"/domain/{card.id}")
                    assert response.status == 200
                    body = await response.json()
                    structlog.get_logger(__name__).info(
                        "detail_subdomain_query_probe",
                        storage="postgres",
                        mounted=mounted,
                        cache=kind,
                        cached_names=count,
                        requested_names=len(requested[-1][1]),
                        sql_binds=len(executed[-1]) if len(executed) > before else 0,
                        response_entries=len(body["subdomains"]),
                        response_bytes=len(await response.read()),
                    )
                    assert requested[-1] == (user.id, names[:100])
                    entries = body["subdomains"]
                    assert [item["name"] for item in entries] == requested[-1][1]
                    assert len(entries) == expected
                    assert all(set(item) == {"name", "unicode", "tracked"} for item in entries)
                    if names:
                        assert entries[1]["unicode"] == "bücher." + parent
                        assert [item["tracked"] for item in entries] == [
                            i == tracked_index for i in range(expected)
                        ]
                        assert len(executed) == before + 1
                        parameters = executed[-1]
                        assert (len(requested[-1][1]), len(parameters), len(entries)) == (
                            expected,
                            expected + 1,
                            expected,
                        )
                        assert parameters[0] == user.id and list(parameters[1:]) == names[:100]
                    else:
                        assert len(executed) == before
                    assert (await client.get(prefix + f"/domain/{foreign_card.id}")).status == 404
        assert requested == [(owner.id, names[:100]), (other.id, names[:100])]
        # A new session sees the full cache unchanged by either read.
        async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
            stored = await fresh.get(SubdomainEnumCache, parent)
            if kind == "absent":
                assert stored is None
            else:
                assert stored is not None
                assert stored.subdomains == (None if kind == "legacy_null" else names)
            if count > 100:
                # The shared repository remains uncapped for file/bot callers.
                all_tracked = await DomainRepository(fresh).bulk_existing_for_user(owner.id, names)
                assert names[-1] in all_tracked
                assert requested[-1] == (owner.id, names)
                assert len(executed[-1]) == count + 1
    finally:
        event.remove(s.bind.sync_engine, "before_cursor_execute", capture)
        await UserRepository(s).delete(owner.id)
        await UserRepository(s).delete(other.id)
        await s.execute(
            delete(SubdomainEnumCache).where(SubdomainEnumCache.registrable_domain == parent)
        )
        await s.commit()
