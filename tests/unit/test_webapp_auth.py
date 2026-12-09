"""Unit tests for WebApp initData validator (TASK-0066).

Uses the exact algorithm. Includes:
- self-signed valid vector (roundtrip)
- forged hash → mismatch
- expired auth_date → 401 path
- malformed → errors
"""

from __future__ import annotations

import hashlib
import hmac
import time
from urllib.parse import quote

import pytest

from src.bot.webapp.auth import (
    WebAppAuthResult,
    validate_init_data,
)


def _sign_init_data(data_check_string: str, bot_token: str) -> str:
    """Helper: produce correct hash for a data_check_string (mimics Telegram)."""
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    return hmac.new(secret, data_check_string.encode(), hashlib.sha256).hexdigest()


def _build_init_data(pairs: dict[str, str], bot_token: str) -> str:
    """Build a valid initData string + correct hash for given pairs (no 'hash' in pairs)."""
    # Note: Telegram side puts encoded values; we simulate by quoting where needed.
    items = []
    for k in sorted(pairs):
        v = pairs[k]
        # values that are JSON or complex are already "encoded" in real, here we quote for the wire
        items.append(f"{k}={quote(v, safe='')}")
    data_str = "&".join(items)
    # now compute check string using UNQUOTED values (as validator does)
    unq = dict(pairs)
    dcs = "\n".join(f"{k}={unq[k]}" for k in sorted(unq))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    h = hmac.new(secret, dcs.encode(), hashlib.sha256).hexdigest()
    return f"{data_str}&hash={h}"


BOT_TOKEN = "123456:ABCDEF-ghIklzyx57W2v1u123ew11-test-token-for-webapp"


def test_validate_valid_roundtrip():
    now = int(time.time())
    user_json = '{"id":123456789,"first_name":"Test","username":"tester","language_code":"ru"}'
    pairs = {
        "auth_date": str(now - 10),
        "query_id": "test123",
        "user": user_json,
    }
    init = _build_init_data(pairs, BOT_TOKEN)
    res = validate_init_data(init, BOT_TOKEN, ttl_seconds=3600)
    assert isinstance(res, WebAppAuthResult)
    assert res.telegram_id == 123456789
    assert res.username == "tester"
    assert res.auth_date == now - 10


def test_validate_bad_signature():
    now = int(time.time())
    user_json = '{"id":123456789}'
    pairs = {"auth_date": str(now - 5), "user": user_json}
    init = _build_init_data(pairs, BOT_TOKEN)
    # tamper hash
    init_bad = init.replace("hash=", "hash=deadbeef")
    with pytest.raises(ValueError, match="signature mismatch"):
        validate_init_data(init_bad, BOT_TOKEN, 3600)


def test_validate_expired():
    old = int(time.time()) - 100000
    user_json = '{"id":42}'
    pairs = {"auth_date": str(old), "user": user_json}
    init = _build_init_data(pairs, BOT_TOKEN)
    with pytest.raises(ValueError, match="expired"):
        validate_init_data(init, BOT_TOKEN, ttl_seconds=60)


def test_validate_missing_fields():
    with pytest.raises(ValueError):
        validate_init_data("", BOT_TOKEN, 3600)
    with pytest.raises(ValueError, match="hash"):
        validate_init_data("user=%7B%7D&auth_date=1", BOT_TOKEN, 3600)
    with pytest.raises(ValueError, match="user"):
        validate_init_data("hash=abc&auth_date=1", BOT_TOKEN, 3600)


def test_validate_bad_user_json():
    now = int(time.time())
    pairs = {"auth_date": str(now), "user": "not-json"}
    init = _build_init_data(pairs, BOT_TOKEN)
    with pytest.raises(ValueError, match="bad user"):
        validate_init_data(init, BOT_TOKEN, 3600)


@pytest.mark.parametrize(
    "device,initial", [("en", "en"), ("en-US", "en"), ("xx", "ru"), (None, "ru")]
)
@pytest.mark.parametrize("existing", [True, False])
async def test_signed_device_language_only_initializes_new_users(
    monkeypatch, device, initial, existing
):
    import json
    from contextlib import asynccontextmanager
    from unittest.mock import create_autospec

    from aiohttp import web
    from aiohttp.test_utils import TestClient, TestServer
    from sqlalchemy.ext.asyncio import AsyncSession

    from src.bot.webapp import auth
    from src.config.settings import Settings
    from src.db.models import User
    from src.db.repositories.users import UserRepository

    user = User(id=17, telegram_id=1700, language="ru")
    repo = create_autospec(UserRepository, instance=True)
    repo.get_by_telegram_id.return_value = user if existing else None

    async def create(telegram_id, **fields):
        assert telegram_id == 1700
        user.language = fields["language"]
        return user

    repo.create.side_effect = create

    @asynccontextmanager
    async def session():
        yield create_autospec(AsyncSession, instance=True)

    monkeypatch.setattr(auth, "get_session", session)
    monkeypatch.setattr(auth, "UserRepository", create_autospec(UserRepository, return_value=repo))
    settings = Settings(bot_token=BOT_TOKEN, default_language="ru")
    app = web.Application(middlewares=[auth.create_webapp_auth_middleware(settings)])

    async def protected(request):
        return web.json_response({"language": request["user"].language})

    app.router.add_get("/", protected)
    init_data = _build_init_data(
        {
            "auth_date": str(int(time.time())),
            "user": json.dumps({"id": 1700, "language_code": device}),
        },
        BOT_TOKEN,
    )
    async with TestClient(TestServer(app)) as client:
        response = await client.get("/", headers={"X-Telegram-Init-Data": init_data})
        assert response.status == 200
        assert (await response.json())["language"] == ("ru" if existing else initial)
    repo.update_settings.assert_not_awaited()
    if existing:
        repo.create.assert_not_awaited()
        repo.touch_last_active.assert_awaited_once_with(17)
    else:
        repo.create.assert_awaited_once_with(telegram_id=1700, username=None, language=initial)
