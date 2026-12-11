"""Owned migrated PG16: metadata profile and ADR048 reset commit/new-session proof."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker

from src.db.models import DNSCache, EmailIntelCache, SSLCache, WhoisCache
from src.db.repositories.release_status import PROFILE_DIGEST, ReleaseStatusRepository

pytestmark = pytest.mark.arq
HEAD = "20261211_freshness"


async def test_real_profile_rejects_missing_index_constraint_and_wrong_head(real_db_session):
    session = real_db_session
    repo = ReleaseStatusRepository(session)
    assert await repo.fingerprint() == PROFILE_DIGEST
    assert await repo.verify(HEAD)
    assert not await repo.verify("unexpected")
    for statement in (
        "DROP INDEX ix_whois_intents_due",
        "ALTER TABLE whois_cache DROP CONSTRAINT ck_whois_result_code",
    ):
        nested = await session.begin_nested()
        try:
            await session.execute(text(statement))
            assert not await repo.verify(HEAD)
        finally:
            await nested.rollback()
        assert await repo.verify(HEAD)


async def test_metadata_only_reset_commits_preserving_observations(real_db_session):
    factory = async_sessionmaker(real_db_session.bind, expire_on_commit=False)
    domain = "release-" + uuid4().hex + ".example.com"
    now = datetime.now(UTC)
    rows = [
        WhoisCache(
            domain=domain,
            fetched_at=now,
            last_successful_fetch_at=now,
            last_result_code="ok",
            registrar="preserved",
        ),
        DNSCache(
            domain=domain,
            last_checked_at=now,
            last_successful_check_at=now,
            last_result_code="ok",
            a_records=["192.0.2.1"],
        ),
        SSLCache(
            domain=domain,
            last_checked_at=now,
            last_successful_check_at=now,
            last_result_code="ok",
            issuer_cn="preserved",
        ),
        EmailIntelCache(
            domain=domain,
            fetched_at=now,
            last_attempt_at=now,
            last_successful_check_at=now,
            last_result_code="ok",
            spf_record="v=spf1 -all",
        ),
    ]
    try:
        async with factory() as session:
            session.add_all(rows)
            await session.commit()
        async with factory() as session:
            assert not await ReleaseStatusRepository(session).freshness_cleared()
            await ReleaseStatusRepository(session).invalidate_freshness()
            await session.commit()
        async with factory() as session:
            assert await ReleaseStatusRepository(session).freshness_cleared()
            for model, original in zip(
                (WhoisCache, DNSCache, SSLCache, EmailIntelCache), rows, strict=True
            ):
                row = (
                    await session.execute(select(model).where(model.domain == domain))
                ).scalar_one()
                assert row.last_result_code is None
                for field in (
                    "fetched_at",
                    "last_checked_at",
                    "last_successful_fetch_at",
                    "last_successful_check_at",
                    "registrar",
                    "a_records",
                    "issuer_cn",
                    "spf_record",
                ):
                    if field in model.__table__.columns:
                        assert getattr(row, field) == getattr(original, field)
                if model is EmailIntelCache:
                    assert row.last_attempt_at is None
    finally:
        async with factory() as session:
            for model in (WhoisCache, DNSCache, SSLCache, EmailIntelCache):
                await session.execute(delete(model).where(model.domain == domain))
            await session.commit()
