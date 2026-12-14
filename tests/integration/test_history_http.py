"""Signed public factories → actual SQL history producer; shared fetch/UI wire fixture."""

import json
import time
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from unittest.mock import create_autospec
from uuid import UUID

import pytest
from aiogram import Bot, Dispatcher
from aiohttp.test_utils import TestClient, TestServer
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot import webhook
from src.bot.webapp import api, auth
from src.config.limits import Limits
from src.config.settings import Settings
from src.db.models import DomainChangeRecipient
from src.utils.database_ids import MAX_ID
from tests.integration.test_history_repository import history_fixture as history_database
from tests.integration.test_history_repository import stage
from tests.unit.test_webapp_auth import BOT_TOKEN, _build_init_data
from tests.webapp_helpers import admitted_limiter

history_fixture = history_database
pytestmark = pytest.mark.arq


@asynccontextmanager
async def public_client(
    history_fixture, monkeypatch, mounted, *, enabled=True, limits=None, redis=None, limiter=None
):
    engine, _, users, _ = history_fixture

    @asynccontextmanager
    async def sessions():
        async with AsyncSession(engine, expire_on_commit=False) as session:
            try:
                yield session
                await session.commit()
            except BaseException:
                await session.rollback()
                raise

    monkeypatch.setattr(api, "get_session", sessions)
    monkeypatch.setattr(auth, "get_session", sessions)
    settings = Settings(
        bot_token=BOT_TOKEN, domain_history_enabled=enabled, webapp_origin="https://app.example"
    )
    bot = Bot(BOT_TOKEN)
    if mounted:
        app = webhook.create_app(
            bot=bot,
            dp=Dispatcher(),
            settings=settings,
            redis=redis if redis is not None else create_autospec(Redis, instance=True),
            rate_limiter=limiter if limiter is not None else admitted_limiter(),
            limits=limits,
        )
        app.on_startup.clear()
        app.on_shutdown.clear()
        app.on_cleanup.clear()
        prefix = "/api/webapp"
    else:
        app = api.create_webapp_app(
            settings=settings,
            limits=limits,
            redis=redis,
            rate_limiter=limiter if limiter is not None else admitted_limiter(),
        )
        prefix = ""
    signed = _build_init_data(
        {"auth_date": str(int(time.time())), "user": json.dumps({"id": users[0].telegram_id})},
        BOT_TOKEN,
    )
    try:
        async with TestClient(TestServer(app)) as client:
            yield client, prefix, {"X-Telegram-Init-Data": signed, "Origin": settings.webapp_origin}
    finally:
        await bot.session.close()


def normalized(body):
    """Normalize only generated identities/clocks for an independently consumed static fixture."""
    value = json.loads(json.dumps(body))
    value.update(
        domainId=23,
        original="example.com",
        asOf="2026-12-14T09:00:00Z",
        retainedFrom="2026-09-15T09:00:00Z",
    )
    item = value["items"][0]
    for key, number in (("id", 1), ("eventId", 2), ("observationId", 3)):
        item[key] = "00000000-0000-0000-0000-" + str(number).zfill(12)
    for key in ("detectedAt", "recordedAt"):
        assert datetime.fromisoformat(item[key].replace("Z", "+00:00")).tzinfo is not None
        item[key] = "2026-12-14T09:00:00Z"
    item["target"] = "example.com"
    return value


@pytest.mark.parametrize("mounted", [False, True])
async def test_public_signed_real_sql_page_matches_shared_wire_and_auth_ownership_guards(
    history_fixture, monkeypatch, mounted
):
    engine, name, users, subscriptions = history_fixture
    await stage(engine, name)
    async with public_client(history_fixture, monkeypatch, mounted) as (client, prefix, headers):
        path = f"{prefix}/domain/{subscriptions[0].id}/history"
        response = await client.get(path, headers=headers)
        assert response.status == 200
        body = await response.json()
        expected = json.loads(Path("webapp/src/test/history-page.json").read_text())
        assert normalized(body) == expected
        assert response.headers["Cache-Control"] == "no-store"
        assert len(body["items"]) == 1 and body["domainId"] == subscriptions[0].id
        for suffix in (
            "?limit=0",
            "?limit=101",
            "?cursor=",
            "?subsystem=wish",
            "?limit=1&limit=2",
            "?offset=0",
        ):
            invalid = await client.get(path + suffix, headers=headers)
            assert invalid.status == 400
        for identity in (-1, 0, MAX_ID + 1, subscriptions[1].id):
            rejected = await client.get(f"{prefix}/domain/{identity}/history", headers=headers)
            assert rejected.status == 404
        assert (await client.get(path)).status == 401
        bad = {**headers, "X-Telegram-Init-Data": "invalid"}
        assert (await client.get(path, headers=bad)).status == 401
        expired = _build_init_data(
            {"auth_date": "1", "user": json.dumps({"id": users[0].telegram_id})}, BOT_TOKEN
        )
        assert (
            await client.get(path, headers={**headers, "X-Telegram-Init-Data": expired})
        ).status == 401
        exported = await client.get(
            f"{prefix}/export?kind=history&domainId={subscriptions[0].id}&partLimit=1",
            headers=headers,
        )
        assert exported.status == 200 and (await exported.read()).startswith(b"\xef\xbb\xbf")
        assert exported.headers["X-History-Has-More"] == "false"
        assert exported.headers["Cache-Control"] == "no-store"
        assert "X-History-Next-Cursor" in exported.headers["Access-Control-Expose-Headers"]
        assert exported.headers["Access-Control-Allow-Origin"] == "https://app.example"
    # No read endpoint alters queued/delivery state, cache or observation order.
    async with AsyncSession(engine) as session:
        row = await session.get(DomainChangeRecipient, UUID(body["items"][0]["id"]))
        assert row.delivery_state == "awaiting" and row.attempt_token is None


@pytest.mark.parametrize("mounted", [False, True])
async def test_history_off_is_unavailable_not_empty_and_active_limit_is_lazy(
    history_fixture, monkeypatch, mounted
):
    _, name, _, subscriptions = history_fixture
    async with public_client(history_fixture, monkeypatch, mounted, enabled=False) as (
        client,
        prefix,
        headers,
    ):
        assert (
            await client.get(f"{prefix}/domain/{subscriptions[0].id}/history", headers=headers)
        ).status == 501
        assert (
            await client.get(
                f"{prefix}/export?kind=history&domainId={subscriptions[0].id}", headers=headers
            )
        ).status == 501
    async with public_client(
        history_fixture, monkeypatch, mounted, limits=Limits(history_page_max=1)
    ) as (client, prefix, headers):
        monkeypatch.setattr(
            api,
            "get_limits",
            create_autospec(api.get_limits, side_effect=AssertionError("eager global limits")),
        )
        response = await client.get(
            f"{prefix}/domain/{subscriptions[0].id}/history?limit=2", headers=headers
        )
        assert response.status == 400


@pytest.mark.parametrize("mounted", [False, True])
async def test_history_read_and_csv_share_real_redis_admission_before_business_sql(
    history_fixture, real_redis, monkeypatch, mounted
):
    from src.services.webapp_rate_limits import RedisApiRateLimiter

    _, _, users, subscriptions = history_fixture
    user_id = users[0].id
    keys = [f"webapp:rate:v1:{user_id}:{name}" for name in ("read", "export")]
    limits = Limits(webapp_read_requests=3, webapp_export_requests=1)
    try:
        async with public_client(
            history_fixture,
            monkeypatch,
            mounted,
            limits=limits,
            redis=real_redis,
            limiter=RedisApiRateLimiter(real_redis),
        ) as (client, prefix, headers):
            business = create_autospec(api.get_session, side_effect=api.get_session)
            monkeypatch.setattr(api, "get_session", business)
            path = f"{prefix}/domain/{subscriptions[0].id}/history"
            response = await client.get(path, headers=headers)
            assert response.status == 200 and (await response.json())["items"] == []
            assert business.call_count == 1
            export = f"{prefix}/export?kind=history&domainId={subscriptions[0].id}"
            response = await client.get(export, headers=headers)
            assert response.status == 200 and (await response.read()).startswith(b"\xef\xbb\xbf")
            assert business.call_count == 2
            # HEAD still consumes the same named export admission; decline does
            # not debit the generic read budget or enter a business transaction.
            rejected = await client.head(export, headers=headers)
            assert rejected.status == 429 and int(rejected.headers["Retry-After"]) > 0
            assert business.call_count == 2
            assert await real_redis.get(keys[0]) == "2"
            assert await real_redis.get(keys[1]) == "1"
            assert (await client.get(path, headers=headers)).status == 200
            assert business.call_count == 3
            rejected = await client.get(path, headers=headers)
            assert rejected.status == 429 and await rejected.json() == {"error": "rate_limited"}
            assert business.call_count == 3
        assert await real_redis.ping()  # lifecycle borrows the existing root client
    finally:
        await real_redis.delete(*keys)


@pytest.mark.parametrize("mounted", [False, True])
@pytest.mark.parametrize("owner_id", [1234567, MAX_ID - 1])
async def test_signed_filtered_export_parts_cover_large_ids_and_real_microsecond_times(
    history_fixture, monkeypatch, mounted, owner_id
):
    import csv
    import io

    from sqlalchemy import update

    from src.db.models import UserDomain

    engine, name, _, subscriptions = history_fixture
    async with AsyncSession(engine) as session:
        for offset, sub in enumerate(subscriptions):
            await session.execute(
                update(UserDomain).where(UserDomain.id == sub.id).values(id=owner_id + offset)
            )
        await session.commit()
    for offset, sub in enumerate(subscriptions):
        sub.id = owner_id + offset
    for _ in range(3):
        await stage(engine, name)
    async with public_client(history_fixture, monkeypatch, mounted) as (client, prefix, headers):
        path = f"{prefix}/export?kind=history&domainId={owner_id}&subsystem=dns"
        full = await client.get(path, headers=headers)
        assert full.status == 200
        full_rows = list(
            csv.reader(io.StringIO((await full.read()).decode("utf-8-sig"), newline=""))
        )
        assert len(full_rows) == 4
        identifiers = []
        cursor = None
        for index in range(3):
            url = path + "&partLimit=1"
            if cursor is not None:
                url += "&partCursor=" + cursor
            response = await client.get(url, headers=headers)
            assert response.status == 200, await response.text()
            rows = list(
                csv.reader(io.StringIO((await response.read()).decode("utf-8-sig"), newline=""))
            )
            assert len(rows) == 2 and rows[0] == full_rows[0]
            identifiers.append(rows[1][2])
            cursor = response.headers.get("X-History-Next-Cursor")
            assert response.headers["X-History-Has-More"] == ("true" if index < 2 else "false")
            if index < 2:
                assert cursor is not None and len(cursor) <= 512
            else:
                assert cursor is None
        assert identifiers == [row[2] for row in full_rows[1:]]
        assert len(set(identifiers)) == 3
