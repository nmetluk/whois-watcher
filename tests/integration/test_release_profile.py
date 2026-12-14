"""Owned migrated PG16: metadata profile and ADR048 reset commit/new-session proof."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker

from src.db.models import DNSCache, EmailIntelCache, SSLCache, WhoisCache
from src.db.repositories.release_status import PROFILE_DIGEST, ReleaseStatusRepository
from src.utils.restore_sql import HEAD

pytestmark = pytest.mark.arq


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


async def test_stdlib_operational_repository_matches_async_profile_on_real_pg(real_db_session):
    import asyncio
    import os

    import asyncpg

    from scripts.release_lib.contracts import canonical, digest
    from src.db.repositories.release_operational import OperationalRepository

    # Exercise exact repository SQL on the same real PG through the frozen driver.
    # Host psql is not a backend-test prerequisite; actual psql argv/stream behavior
    # is separately exercised inside the owned native PG16 container.
    async def query(statement):
        connection = await asyncpg.connect(
            host=os.environ.get("POSTGRES_HOST", "127.0.0.1"),
            port=int(os.environ["POSTGRES_PORT"]),
            user=os.environ.get("POSTGRES_USER", "whoiswatcher"),
            password=os.environ["POSTGRES_PASSWORD"],
            database=os.environ.get("POSTGRES_DB", "whoiswatcher"),
            timeout=10,
        )
        try:
            value = await connection.fetchval(statement, timeout=10)
            if isinstance(value, bool):
                return b"t" if value else b"f"
            assert isinstance(value, str)
            return value.encode()
        finally:
            await connection.close(timeout=5)

    prefix = ["owned-pg-query"]

    def execute(args):
        assert args[:1] == prefix
        assert args[1:5] == ["--no-psqlrc", "--tuples-only", "--no-align", "--command"]
        assert len(args) == 6
        return asyncio.run(query(args[-1]))

    value = await asyncio.to_thread(OperationalRepository(execute, prefix).metadata)
    assert value["database"]["head"] == HEAD
    assert value["database"]["name"] == os.environ.get("POSTGRES_DB", "whoiswatcher")
    assert value["database"]["cluster"].isdigit()
    assert (
        digest(canonical(value["profile"]))
        == await ReleaseStatusRepository(real_db_session).fingerprint()
        == PROFILE_DIGEST
    )

    operational = OperationalRepository(execute, prefix)
    before = await ReleaseStatusRepository(real_db_session).freshness_cleared()
    assert await asyncio.to_thread(operational.freshness_cleared) is before
    factory = async_sessionmaker(real_db_session.bind, expire_on_commit=False)
    domain = "operational-" + uuid4().hex + ".example.com"
    try:
        async with factory() as session:
            session.add(
                WhoisCache(
                    domain=domain,
                    fetched_at=datetime.now(UTC),
                    last_successful_fetch_at=datetime.now(UTC),
                    last_result_code="ok",
                )
            )
            await session.commit()
        assert await asyncio.to_thread(operational.freshness_cleared) is False
        async with factory() as session:
            await session.execute(delete(WhoisCache).where(WhoisCache.domain == domain))
            await session.commit()
        assert await asyncio.to_thread(operational.freshness_cleared) is before
    finally:
        async with factory() as session:
            await session.execute(delete(WhoisCache).where(WhoisCache.domain == domain))
            await session.commit()


async def test_migration_recovery_requires_named_exit_and_real_pg_head_profile(
    real_db_session, tmp_path, monkeypatch
):
    import json
    from unittest.mock import create_autospec

    from scripts.release_lib import native
    from scripts.release_lib.contracts import ReleaseError
    from scripts.release_lib.state import Child, Store, atomic
    from src.db.repositories.release_operational import PROFILE_QUERY
    from tests.release_helpers import bundle
    from tests.unit.test_release_portable import target

    artifact = bundle(tmp_path)
    store = Store(tmp_path / "private")
    adapter = native.Native(target(tmp_path), store)
    run = uuid4().hex
    image = artifact.manifest.runtime_identity.id
    item = {
        "Config": {"Labels": {"ww.release.run": run}},
        "Image": image,
        "State": {"Running": False, "ExitCode": 0},
    }
    wire = create_autospec(native.readonly, side_effect=lambda *a, **k: json.dumps([item]).encode())
    monkeypatch.setattr(native, "readonly", wire)

    async def actual_metadata():
        return {
            "database": await ReleaseStatusRepository(real_db_session).database_identity(),
            "profile": (await real_db_session.execute(text(PROFILE_QUERY))).scalar_one(),
        }

    metadata = create_autospec(adapter.metadata, return_value=await actual_metadata())
    monkeypatch.setattr(adapter, "metadata", metadata)
    # Genuine current head/catalog alone cannot prove a particular migration completed.
    assert not adapter.migration_observed(run, artifact)
    wire.assert_not_called()
    child = Child("migration", 12345, "owned:1", "ww-release-" + run + "-migration", None)
    path = store.runs / (run + "-migration.child.json")
    atomic(path, child.data())
    before = path.read_bytes()
    assert adapter.migration_observed(run, artifact)
    assert path.read_bytes() == before  # A lost observer acknowledgement is not replayed/written.
    for key, value in (("Running", True), ("ExitCode", 1)):
        item["State"][key] = value
        assert not adapter.migration_observed(run, artifact)
        item["State"].update(Running=False, ExitCode=0)
        assert adapter.migration_observed(run, artifact)
    for statement in (
        "UPDATE alembic_version SET version_num='unexpected'",
        "DROP INDEX ix_whois_intents_due",
    ):
        nested = await real_db_session.begin_nested()
        try:
            await real_db_session.execute(text(statement))
            metadata.return_value = await actual_metadata()
            assert not adapter.migration_observed(run, artifact)
        finally:
            await nested.rollback()
        metadata.return_value = await actual_metadata()
        assert adapter.migration_observed(run, artifact)
    item["Image"] = artifact.manifest.image_config  # Config digest is not the runtime ID.
    with pytest.raises(ReleaseError, match="migration_identity"):
        adapter.migration_observed(run, artifact)
    assert path.read_bytes() == before
