"""Committed import/export, ownership, rollback and CSV round trip on PostgreSQL."""

import csv
import io
import os
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from unittest.mock import create_autospec

import pytest
from aiohttp import FormData, web
from aiohttp.test_utils import TestClient, TestServer
from arq import ArqRedis
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.webapp import api
from src.bot.webapp.dependencies import WEBAPP_ARQ_REDIS, WEBAPP_LIMITS, WEBAPP_USER
from src.config.limits import Limits
from src.db.models import WhoisCache
from src.db.repositories import (
    DomainRepository,
    GroupRepository,
    UserRepository,
    WhoisCacheRepository,
    WishlistRepository,
)
from src.db.repositories.whois_intents import WhoisIntentRepository
from src.services import csv_io

pytestmark = pytest.mark.arq


async def test_import_export_committed_owner_rollback_and_roundtrip(real_db_session, monkeypatch):
    if os.getenv("CI") != "1":
        pytest.skip("real PostgreSQL services required")
    s = real_db_session
    owner, other = (
        await UserRepository(s).create(9_808_001),
        await UserRepository(s).create(9_808_002),
    )
    uid, oid = owner.id, other.id
    domain = await DomainRepository(s).add(uid, "existing.com")
    did = domain.id
    note = '\t=HYPERLINK("x")\nnot-a-new-domain.com'
    domain.note = note
    domain.notify_expiry = False
    domain.notify_days = [99, 2]
    group = await GroupRepository(s).create(uid, name="Preserved", kind="personal")
    gid = group.id
    await GroupRepository(s).attach(uid, gid, did)
    await WishlistRepository(s).add(uid, "existing.com")
    foreign = await DomainRepository(s).add(oid, "foreign.com")
    foreign.note = "FOREIGN PRIVATE NOTE"
    await s.commit()
    queue = create_autospec(ArqRedis, instance=True)
    queue.enqueue_job.return_value = None
    caps = Limits(max_domains_per_user=205, max_domains_per_download=300)

    @asynccontextmanager
    async def transaction():
        async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
            try:
                yield fresh
                await fresh.commit()
            except Exception:
                await fresh.rollback()
                raise

    @asynccontextmanager
    async def client(user):
        @web.middleware
        async def identity(request, handler):
            request[WEBAPP_USER] = user
            return await handler(request)

        app = web.Application(middlewares=[identity])
        app[WEBAPP_ARQ_REDIS] = queue
        app[WEBAPP_LIMITS] = caps
        app.add_routes(api.routes)
        async with TestClient(TestServer(app)) as c:
            yield c

    monkeypatch.setattr(api, "get_session", transaction)
    monkeypatch.setattr(api, "get_whois_mutation_session", transaction)
    monkeypatch.setattr(csv_io, "get_session", transaction)
    try:
        async with client(owner) as c:
            form = FormData()
            form.add_field(
                "file",
                io.BytesIO(
                    "existing.com\nsub.example.com\nпример.рф\ninvalid\nsub.example.com".encode()
                ),
                filename="domains.csv",
            )
            response = await c.post("/import", data=form)
            assert response.status == 200
            body = await response.json()
            assert (
                body["added_pending"] == 2
                and body["already_tracked"] == 1
                and body["invalid"] == 1
                and body["duplicates_in_file"] == 1
            )
            assert body["imported"] == 3 and body["total"] == 5
            queue.enqueue_job.assert_not_awaited()
            original_stage = WhoisIntentRepository.stage_tracked_many
            calls = 0

            async def fail_second(repository, *args, **kwargs):
                nonlocal calls
                calls += 1
                result = await original_stage(repository, *args, **kwargs)
                if calls == 2:
                    raise RuntimeError("test SQL failure, must not leak")
                return result

            with monkeypatch.context() as scoped:
                scoped.setattr(WhoisIntentRepository, "stage_tracked_many", fail_second)
                scoped.setattr(caps, "webapp_import_chunk_size", 1)
                failed = await c.post(
                    "/import", json={"text": "first-rollback.com\nsecond-rollback.com"}
                )
            assert failed.status == 503 and await failed.json() == {"error": "import_failed"}
            queue.enqueue_job.assert_not_awaited()
        async with transaction() as fresh:
            saved = await DomainRepository(fresh).get_by_id(uid, did)
            assert (
                saved.note == note and saved.notify_expiry is False and saved.notify_days == [99, 2]
            )
            assert [g.id for g in await GroupRepository(fresh).get_groups_for_domain(uid, did)] == [
                gid
            ]
            assert await WishlistRepository(fresh).exists(uid, "existing.com")
            for name in ["first-rollback.com", "second-rollback.com"]:
                assert await DomainRepository(fresh).get_for_user(uid, name) is None
                assert await WhoisCacheRepository(fresh).get(name) is None
            for i in range(202):
                await DomainRepository(fresh).add(uid, f"export-{i}.example.com")
            await WhoisCacheRepository(fresh).upsert(
                "example.com",
                registrar="=formula",
                status=["@status"],
                expires_at=datetime(2030, 1, 1, tzinfo=UTC),
            )
        async with client(owner) as c:
            response = await c.get("/export")
            assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
            data = await response.read()
            rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"), newline="")))
            assert len(rows) == 206 and all(len(r) == 8 for r in rows)
            assert "FOREIGN PRIVATE NOTE" not in data.decode("utf-8-sig")
            assert next(r for r in rows[1:] if r[0] == "existing.com")[7] == "'" + note
            assert next(r for r in rows[1:] if r[0] == "sub.example.com")[3] == "'=formula"
            assert "not-a-new-domain.com" not in csv_io.parse_domain_file(data, 300).valid_domains
            previous_queue_count = queue.enqueue_job.await_count
            form = FormData()
            form.add_field("file", io.BytesIO(data), filename="roundtrip.csv")
            again = await c.post("/import", data=form)
            assert again.status == 200
            summary = await again.json()
            assert summary["already_tracked"] == summary["imported"] == summary["total"] == 205
            assert summary["added"] == summary["added_pending"] == summary["invalid"] == 0
            assert queue.enqueue_job.await_count == previous_queue_count
        async with client(other) as c:
            data = await (await c.get("/export")).read()
            assert csv_io.parse_domain_file(data, 300).valid_domains == ["foreign.com"]
            assert "FOREIGN PRIVATE NOTE" in data.decode("utf-8-sig") and note not in data.decode(
                "utf-8-sig"
            )
        async with transaction() as fresh:
            assert await DomainRepository(fresh).count_by_user(uid) == 205
            assert (await DomainRepository(fresh).get_by_id(uid, did)).note == note
            assert await WishlistRepository(fresh).exists(uid, "existing.com")
    finally:
        await UserRepository(s).delete(uid)
        await UserRepository(s).delete(oid)
        await s.execute(
            delete(WhoisCache).where(
                WhoisCache.domain.in_(
                    [
                        "example.com",
                        "xn--e1afmkfd.xn--p1ai",
                        "existing.com",
                        "first-rollback.com",
                        "second-rollback.com",
                    ]
                )
            )
        )
        await s.commit()


@pytest.mark.parametrize("separator", ["\u2028", "\u2029", "\u0085", "\v", "\f"])
async def test_committed_csv_cell_separators_never_create_wishlist_or_tracked_domains(
    real_db_session, monkeypatch, separator
):
    if os.getenv("CI") != "1":
        pytest.skip("real PostgreSQL services required")
    s = real_db_session
    user = await UserRepository(s).create(9_808_011)
    uid = user.id
    domain = await DomainRepository(s).add(uid, "original.example.com")
    note = "memo" + separator + "unexpected.example.com"
    domain.note = note
    await s.commit()
    queue = create_autospec(ArqRedis, instance=True)
    queue.enqueue_job.return_value = None

    @asynccontextmanager
    async def transaction():
        async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
            try:
                yield fresh
                await fresh.commit()
            except Exception:
                await fresh.rollback()
                raise

    @web.middleware
    async def identity(request, handler):
        request[WEBAPP_USER] = user
        return await handler(request)

    monkeypatch.setattr(api, "get_session", transaction)
    monkeypatch.setattr(api, "get_whois_mutation_session", transaction)
    monkeypatch.setattr(csv_io, "get_session", transaction)
    app = web.Application(middlewares=[identity])
    app[WEBAPP_ARQ_REDIS] = queue
    app[WEBAPP_LIMITS] = Limits(max_domains_per_download=10)
    app.add_routes(api.routes)
    try:
        async with TestClient(TestServer(app)) as c:
            response = await c.get("/export")
            assert response.status == 200
            data = await response.read()
            standard = list(csv.reader(io.StringIO(data.decode("utf-8-sig"), newline="")))
            assert len(standard) == 2 and len(standard[1]) == 8
            assert standard[1][7] == note
            form = FormData()
            form.add_field("file", io.BytesIO(data), filename="roundtrip.csv")
            response = await c.post("/import", data=form)
            assert response.status == 200
            result = await response.json()
            assert result["total"] == result["already_tracked"] == result["imported"] == 1
            assert (
                result["added"]
                == result["added_pending"]
                == result["invalid"]
                == result["duplicates_in_file"]
                == 0
            )
            assert result["errors"] == []
        async with AsyncSession(s.bind, expire_on_commit=False) as fresh:
            saved = await DomainRepository(fresh).iter_all_with_whois(uid)
            assert [row.domain for row, _ in saved] == ["original.example.com"]
            assert saved[0][0].note == note
            assert await DomainRepository(fresh).get_for_user(uid, "unexpected.example.com") is None
            assert await WishlistRepository(fresh).count_by_user(uid) == 0
        queue.enqueue_job.assert_not_awaited()
    finally:
        await UserRepository(s).delete(uid)
        await s.commit()
