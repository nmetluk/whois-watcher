"""Actual production root/subapp HTTP path, autospec repos and batch rollback."""

import io
import json
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from unittest.mock import create_autospec

import pytest
from aiogram import Bot, Dispatcher
from aiohttp import FormData, web
from aiohttp.test_utils import TestClient, TestServer
from arq import ArqRedis
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot import webhook
from src.bot.webapp import api
from src.bot.webapp.dependencies import WEBAPP_ARQ_REDIS, WEBAPP_USER
from src.config.limits import Limits
from src.config.settings import Settings
from src.db.models import User, UserDomain, WhoisCache
from src.db.repositories import DomainRepository, WhoisCacheRepository
from src.db.repositories.whois_intents import WhoisIntentRepository
from src.services import csv_io
from src.services.results import BatchAddResult
from src.utils.domains import registrable_domain
from tests.webapp_helpers import admitted_limiter


@pytest.fixture
def store(monkeypatch):
    domains = create_autospec(DomainRepository, instance=True)
    caches = create_autospec(WhoisCacheRepository, instance=True)
    session = create_autospec(AsyncSession, instance=True)
    queue = create_autospec(ArqRedis, instance=True)
    queue.enqueue_job.return_value = None
    rows = {}
    cache_rows = {}
    caps = [
        Limits(
            max_domains_per_user=3,
            max_domains_per_download=10,
            webapp_import_max_bytes=5 * 1024 * 1024,
        )
    ]
    domains.get_for_user.side_effect = lambda uid, name: rows.get(name)
    domains.count_by_user.side_effect = lambda uid: len(rows)

    async def add(uid, name):
        rows[name] = UserDomain(
            id=len(rows) + 1,
            user_id=uid,
            domain=name,
            registrable_domain=registrable_domain(name),
            is_subdomain=name != registrable_domain(name),
            added_at=datetime.now(UTC),
            notify_expiry=True,
            notify_ns_change=False,
            notify_registrar_change=True,
            notify_status_change=True,
        )
        return rows[name]

    async def ensure(name, **fields):
        cache_rows.setdefault(name, WhoisCache(domain=name))
        return cache_rows[name]

    async def bulk_add(uid, names):
        return [
            await add(uid, name) for name in names if name not in rows or rows[name].user_id != uid
        ]

    async def bulk_ensure(names):
        for name in names:
            await ensure(name)
        return list(names)

    domains.add_created.side_effect = add
    domains.bulk_add_created.side_effect = bulk_add
    domains.bulk_existing_for_user.side_effect = lambda uid, names: {
        name for name in names if name in rows and rows[name].user_id == uid
    }
    caches.bulk_ensure.side_effect = bulk_ensure
    caches.warm_targets.side_effect = lambda names: {
        name for name in names if name in cache_rows and cache_rows[name].expires_at is not None
    }
    caches.get.side_effect = lambda name: cache_rows.get(name)
    caches.upsert.side_effect = ensure
    domains.iter_all_with_whois.side_effect = lambda uid: [
        (d, cache_rows.get(name)) for name, d in rows.items() if d.user_id == uid
    ]

    @asynccontextmanager
    async def transaction():
        old, oldcache = dict(rows), dict(cache_rows)
        try:
            yield session
            await session.commit()
        except Exception:
            rows.clear()
            rows.update(old)
            cache_rows.clear()
            cache_rows.update(oldcache)
            await session.rollback()
            raise

    monkeypatch.setattr(api, "get_session", transaction)
    monkeypatch.setattr(api, "get_whois_mutation_session", transaction)
    intents = create_autospec(WhoisIntentRepository, instance=True)
    monkeypatch.setattr(
        api, "WhoisIntentRepository", create_autospec(WhoisIntentRepository, return_value=intents)
    )
    monkeypatch.setattr(csv_io, "get_session", transaction)
    for module in [api, csv_io]:
        monkeypatch.setattr(
            module, "DomainRepository", create_autospec(DomainRepository, return_value=domains)
        )
    monkeypatch.setattr(
        api, "WhoisCacheRepository", create_autospec(WhoisCacheRepository, return_value=caches)
    )
    monkeypatch.setattr(api, "get_limits", lambda: caps[0])
    monkeypatch.setattr(webhook, "get_limits", lambda: caps[0])

    @web.middleware
    async def identity(request, handler):
        request[WEBAPP_USER] = User(id=17, notify_days=[30, 7, 1])
        return await handler(request)

    monkeypatch.setattr(api, "create_webapp_auth_middleware", lambda settings: identity)
    return domains, caches, session, queue, rows, cache_rows, caps


@asynccontextmanager
async def client_for(queue):
    # Use the same root factory as production, not a standalone subapp.
    root = webhook.create_app(
        rate_limiter=admitted_limiter(),
        bot=Bot("123:TEST"),
        dp=Dispatcher(),
        settings=Settings(
            bot_token="123:TEST", webhook_base_url="https://test.example", webhook_secret="secret"
        ),
        redis=create_autospec(Redis, instance=True),
    )
    root.on_startup.clear()
    root.on_shutdown.clear()
    root.on_cleanup.clear()
    if queue is not None:
        root[WEBAPP_ARQ_REDIS] = queue
    async with TestClient(TestServer(root)) as c:
        yield c


def upload(content, extra=False):
    form = FormData()
    form.add_field(
        "file",
        io.BytesIO(content),
        filename="arbitrary.bin",
        content_type="application/octet-stream",
    )
    if extra:
        form.add_field("other", "not allowed")
    return form


async def test_real_status_summary_and_preserve_legacy_imported(store):
    domains, caches, _, queue, rows, cache_rows, _ = store
    await domains.add_created(17, "existing.com")
    cache_rows["warm.com"] = WhoisCache(
        domain="warm.com", expires_at=datetime(2030, 1, 1, tzinfo=UTC)
    )
    async with client_for(queue) as c:
        response = await c.post(
            "/api/webapp/import",
            data=upload(b"warm.com\npending.com\nexisting.com\nlimit.com\ninvalid\npending.com"),
        )
        assert response.status == 200
        body = await response.json()
        assert {
            k: body[k]
            for k in [
                "added",
                "added_pending",
                "already_tracked",
                "limit_reached",
                "invalid",
                "duplicates_in_file",
            ]
        } == dict.fromkeys(
            [
                "added",
                "added_pending",
                "already_tracked",
                "limit_reached",
                "invalid",
                "duplicates_in_file",
            ],
            1,
        )
        assert body["imported"] == 3 and body["total"] == 6
        assert (
            sum(
                body[k]
                for k in [
                    "added",
                    "added_pending",
                    "already_tracked",
                    "limit_reached",
                    "invalid",
                    "duplicates_in_file",
                ]
            )
            == body["total"]
        )
        assert set(rows) == {"warm.com", "pending.com", "existing.com"}


@pytest.mark.parametrize(
    "payload",
    [
        None,
        [],
        {},
        {"text": None},
        {"text": True},
        {"text": 1},
        {"text": {}},
        {"text": "example.com", "content": "example.com"},
        {"text": "example.com", "user_id": 18},
    ],
)
async def test_strict_json(store, payload):
    async with client_for(store[3]) as c:
        assert (
            await c.post(
                "/api/webapp/import",
                data=json.dumps(payload),
                headers={"Content-Type": "application/json"},
            )
        ).status == 400
    store[0].add_created.assert_not_awaited()
    store[0].bulk_add_created.assert_not_awaited()


@pytest.mark.parametrize("kind", ["multipart", "json"])
async def test_root_over_1mib_and_exact_byte_boundaries(store, kind):
    cap = 1024 * 1024 + 64
    store[6][0] = Limits(webapp_import_max_bytes=cap, max_domains_per_download=10)
    content = b"example.com\n#" + b"x" * (cap - len(b"example.com\n#"))
    async with client_for(store[3]) as c:
        for size, status in [(cap, 200), (cap + 1, 413)]:
            value = content + (b"x" if size > cap else b"")
            kwargs = (
                {"data": upload(value)}
                if kind == "multipart"
                else {
                    "data": io.BytesIO(json.dumps({"content": value.decode()}).encode()),
                    "headers": {"Content-Type": "application/json"},
                }
            )
            response = await c.post("/api/webapp/import", **kwargs)
            assert response.status == status, await response.text()
    assert len(store[4]) == 1


async def test_record_cap_no_truncation_or_writes(store):
    store[6][0] = Limits(max_domains_per_download=2)
    async with client_for(store[3]) as c:
        response = await c.post(
            "/api/webapp/import", json={"text": "example.com\nexample.com\ninvalid"}
        )
        assert response.status == 413 and (await response.json())["error"] == "too_many_records"
    store[0].add_created.assert_not_awaited()
    store[0].bulk_add_created.assert_not_awaited()
    store[3].enqueue_job.assert_not_awaited()


@pytest.mark.parametrize("failure", ["intent", "db"])
async def test_unexpected_error_rolls_back_whole_batch(store, failure):
    domains, _, session, queue, rows, cache_rows, caps = store
    caps[0] = Limits(max_domains_per_user=3, webapp_import_chunk_size=1)
    await domains.add_created(17, "existing.com")
    if failure == "intent":
        api.WhoisIntentRepository.return_value.stage_tracked_many.side_effect = [
            None,
            RuntimeError("SECRET SQL / credential"),
        ]
    else:
        original = domains.bulk_add_created.side_effect

        async def broken(uid, names):
            created = await original(uid, names)
            if "second.com" in names:
                raise RuntimeError("SECRET SQL / credential")
            return created

        domains.bulk_add_created.side_effect = broken
    async with client_for(queue) as c:
        response = await c.post("/api/webapp/import", json={"text": "first.com\nsecond.com"})
        assert response.status == 503
        assert await response.json() == {"error": "import_failed"}
    assert set(rows) == {"existing.com"} and not cache_rows
    session.rollback.assert_awaited_once()


async def test_missing_queue_and_invalid_transport_no_writes(store):
    async with client_for(None) as c:
        assert (await c.post("/api/webapp/import", json={"text": "example.com"})).status == 503
        assert (
            await c.post(
                "/api/webapp/import", data=b"example.com", headers={"Content-Type": "text/plain"}
            )
        ).status == 415
        assert (
            await c.post("/api/webapp/import", data=upload(b"example.com", extra=True))
        ).status == 400
        assert (await c.post("/api/webapp/import", json={"text": "# empty\n"})).status == 400
        assert (
            await c.post(
                "/api/webapp/import", data="{broken", headers={"Content-Type": "application/json"}
            )
        ).status == 400
    store[0].add_created.assert_not_awaited()
    store[0].bulk_add_created.assert_not_awaited()


async def test_domain_service_invalid_status_is_counted(store, monkeypatch):
    service = create_autospec(api.DomainService, instance=True)
    service.add_many_for_user.return_value = [BatchAddResult("example.com", "invalid_domain")]
    monkeypatch.setattr(
        api, "DomainService", create_autospec(api.DomainService, return_value=service)
    )
    async with client_for(store[3]) as c:
        body = await (await c.post("/api/webapp/import", json={"text": "example.com"})).json()
        assert body["invalid"] == 1 and body["imported"] == 0


async def test_export_real_bytes_and_header_only_empty(store):
    async with client_for(None) as c:
        empty = await c.get("/api/webapp/export")
        assert empty.status == 200 and empty.headers["Cache-Control"] == "no-store"
        assert empty.headers["Content-Type"].startswith("text/csv")
        assert empty.headers["Content-Disposition"].startswith('attachment; filename="domains_')
        assert (await empty.read()).startswith(b"\xef\xbb\xbf")
        for i in range(205):
            await store[0].add_created(17, f"example{i}.com")
        await store[0].add_created(18, "foreign.com")
        response = await c.get("/api/webapp/export")
        data = await response.read()
        parsed = csv_io.parse_domain_file(data, 1000)
        assert len(parsed.valid_domains) == 205 and "foreign.com" not in parsed.valid_domains


@pytest.mark.parametrize("size,status", [(1, 200), (2, 200), (3, 413)])
async def test_exact_record_boundary(store, size, status):
    store[6][0] = Limits(max_domains_per_download=2)
    async with client_for(store[3]) as c:
        response = await c.post(
            "/api/webapp/import", json={"text": "\n".join(f"domain{i}.com" for i in range(size))}
        )
        assert response.status == status
    assert len(store[4]) == (size if status == 200 else 0)


async def test_export_import_auth_and_cors(store, monkeypatch):
    from src.bot.webapp.auth import create_webapp_auth_middleware

    settings = Settings(
        bot_token="123:TEST",
        webhook_base_url="https://test.example",
        webhook_secret="secret",
        webapp_origin="https://allowed.example",
    )
    app = api.create_webapp_app(rate_limiter=admitted_limiter(), settings=settings)
    async with TestClient(TestServer(app)) as c:
        response = await c.get("/export", headers={"Origin": "https://allowed.example"})
        assert (
            response.headers["Access-Control-Expose-Headers"]
            == "Content-Disposition, Retry-After, X-History-Has-More, X-History-Next-Cursor"
        )
    monkeypatch.setattr(api, "create_webapp_auth_middleware", create_webapp_auth_middleware)
    app = api.create_webapp_app(rate_limiter=admitted_limiter(), settings=settings)
    async with TestClient(TestServer(app)) as c:
        assert (await c.get("/export")).status == 401
        assert (await c.post("/import", json={"text": "example.com"})).status == 401


def test_limit_default_and_env(monkeypatch):
    assert Limits().webapp_import_max_bytes == 5 * 1024 * 1024
    monkeypatch.setenv("WEBAPP_IMPORT_MAX_BYTES", "12345")
    assert Limits().webapp_import_max_bytes == 12345


@pytest.mark.parametrize("size,status", [(11, 200), (12, 413)])
async def test_chunked_upload_counts_bytes_without_content_length(store, size, status):
    store[6][0] = Limits(webapp_import_max_bytes=11)
    content = b"example.com" + (b"x" if size == 12 else b"")

    async def stream():
        yield b'--boundary\r\nContent-Disposition: form-data; name="file"; filename="fake.txt"\r\nContent-Type: text/plain\r\n\r\n'
        yield content
        yield b"\r\n--boundary--\r\n"

    async with client_for(store[3]) as c:
        response = await c.post(
            "/api/webapp/import",
            data=stream(),
            headers={"Content-Type": "multipart/form-data; boundary=boundary"},
        )
        assert response.status == status
    assert len(store[4]) == (1 if status == 200 else 0)


@pytest.mark.parametrize("separator", ["\u2028", "\u2029", "\u0085", "\v", "\f"])
async def test_production_root_export_import_does_not_create_domain_from_note(store, separator):
    domains, _, _, queue, rows, _, _ = store
    original = await domains.add_created(17, "original.example.com")
    original.note = "memo" + separator + "unexpected.example.com"
    queue.enqueue_job.reset_mock()
    domains.add_created.reset_mock()
    domains.bulk_add_created.reset_mock()
    async with client_for(queue) as c:
        response = await c.get("/api/webapp/export")
        assert response.status == 200
        data = await response.read()
        import csv

        standard = list(csv.reader(io.StringIO(data.decode("utf-8-sig"), newline="")))
        assert len(standard) == 2 and len(standard[1]) == 8
        assert standard[1][7] == original.note
        response = await c.post("/api/webapp/import", data=upload(data))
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
    assert set(rows) == {"original.example.com"}
    assert original.note == "memo" + separator + "unexpected.example.com"
    domains.add_created.assert_not_awaited()
    domains.bulk_add_created.assert_not_awaited()
    queue.enqueue_job.assert_not_awaited()


async def test_small_compressed_json_preserves_decoded_byte_cap_on_production_root(store):
    import gzip
    import json

    domains, _, _, queue, rows, _, caps = store
    caps[0] = Limits(webapp_import_max_bytes=11)
    async with client_for(queue) as c:

        async def post(text):
            return await c.post(
                "/api/webapp/import",
                data=gzip.compress(json.dumps({"text": text}).encode()),
                headers={"Content-Type": "application/json", "Content-Encoding": "gzip"},
            )

        good = await post("example.com")
        assert good.status == 200 and (await good.json())["added_pending"] == 1
        bad = await post("example.net\nx")
        assert bad.status == 413 and await bad.json() == {"error": "file_too_large"}
    assert list(rows) == ["example.com"]
    domains.bulk_add_created.assert_awaited_once_with(17, ["example.com"])
