"""Private browser fixture: production root/API, real PG/Redis, offline Bot transport.

Control is JSON-lines over owned stdin/stdout, never an HTTP/test production route.
No database/handler/session/admission mocks. Each oracle uses a NEW DB session.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import secrets
import socket
import sys
import time
from collections.abc import AsyncGenerator
from pathlib import Path
from typing import TypeVar, cast

import structlog
from aiogram import Bot, Dispatcher
from aiogram.client.session.base import BaseSession
from aiogram.methods import DeleteWebhook, SetMyCommands, SetWebhook
from aiogram.methods.base import TelegramMethod
from aiohttp import web
from redis.asyncio import Redis
from sqlalchemy import select

from src.bot.webhook import create_app
from src.config.settings import get_settings
from src.db.models import DomainGroup, UserDomain, UserDomainGroup, Wishlist
from src.db.repositories.users import UserRepository
from src.db.session import get_session
from tests.unit.test_webapp_auth import _build_init_data

T = TypeVar("T")
ROOT = Path(__file__).resolve().parents[2]


class OfflineBot(BaseSession):
    async def close(self) -> None:
        pass

    async def make_request(
        self, bot: Bot, method: TelegramMethod[T], timeout: int | None = None
    ) -> T:
        if not isinstance(method, SetWebhook | DeleteWebhook | SetMyCommands):
            raise AssertionError("unexpected_external_bot_method")
        return cast(T, True)

    async def stream_content(
        self,
        url: str,
        headers: dict[str, str] | None = None,
        timeout: int = 30,
        chunk_size: int = 65536,
        raise_for_status: bool = True,
    ) -> AsyncGenerator[bytes, None]:
        raise AssertionError("external_bot_stream_forbidden")
        yield b""  # Async-generator protocol; never reached.


class Fixture:
    def __init__(self) -> None:
        self.users: dict[int, int] = {}
        self.network_attempts = 0
        self.requests: list[dict[str, object]] = []
        self.token = os.environ["BOT_TOKEN"]
        self.stop = asyncio.Event()
        self.redis: Redis[str] | None = None

    def no_egress(self, event: str, args: tuple[object, ...]) -> None:
        if event == "socket.getaddrinfo":
            target = args[0]
        elif event in ("socket.connect", "socket.sendto"):
            address = args[-1]
            target = address[0] if isinstance(address, tuple) and address else None
        else:
            return
        if target not in ("127.0.0.1", "localhost", "::1"):
            self.network_attempts += 1
            raise RuntimeError("external_network_forbidden")

    async def command(self, value: dict[str, object]) -> object:
        operation = value["op"]
        if operation == "seed":
            language = value["language"]
            assert language in ("ru", "en")
            identities = [9_128_000_000 + secrets.randbelow(900_000_000) for _ in range(3)]
            async with get_session() as session:
                for tid in identities[:2]:
                    user = await UserRepository(session).create(tid, language=str(language))
                    self.users[tid] = user.id
            now = int(time.time())

            def signed(tid: int, date: int) -> str:
                return _build_init_data(
                    {
                        "auth_date": str(date),
                        "query_id": "synthetic-browser",
                        "user": json.dumps(
                            {"id": tid, "first_name": "Synthetic", "language_code": "ru"}
                        ),
                    },
                    self.token,
                )

            owner = signed(identities[0], now)
            forged = signed(identities[2], now)
            self.requests.clear()
            return {
                "owner": owner,
                "other": signed(identities[1], now),
                "expired": signed(identities[2], now - get_settings().webapp_initdata_ttl - 60),
                "forged": forged[:-1] + ("0" if forged[-1] != "0" else "1"),
                "telegramId": identities[0],
                "otherTelegramId": identities[1],
                "invalidTelegramId": identities[2],
                "suffix": secrets.token_hex(4),
            }
        if operation == "snapshot":
            tid = int(str(value["telegramId"]))
            assert tid in self.users
            # Independent committed-state oracle: no reused business/session identity map.
            async with get_session() as session:
                user = await UserRepository(session).get_by_telegram_id(tid)
                assert user is not None
                domains = (
                    await session.scalars(
                        select(UserDomain)
                        .where(UserDomain.user_id == user.id)
                        .order_by(UserDomain.id)
                    )
                ).all()
                wishes = (
                    await session.scalars(select(Wishlist).where(Wishlist.user_id == user.id))
                ).all()
                groups = (
                    await session.scalars(select(DomainGroup).where(DomainGroup.user_id == user.id))
                ).all()
                members = (
                    await session.execute(
                        select(UserDomainGroup.user_domain_id, UserDomainGroup.group_id)
                        .join(UserDomain, UserDomain.id == UserDomainGroup.user_domain_id)
                        .where(UserDomain.user_id == user.id)
                    )
                ).all()
                invalid_tid = int(str(value.get("invalidTelegramId", 0)))
                invalid_user = await UserRepository(session).get_by_telegram_id(invalid_tid)
                return {
                    "user": {
                        "id": user.id,
                        "language": user.language,
                        "timezone": user.timezone,
                        "notifyHour": user.notify_at_hour,
                    },
                    "domains": [
                        {
                            "id": d.id,
                            "domain": d.domain,
                            "notify_expiry": d.notify_expiry,
                            "is_muted": d.is_muted,
                        }
                        for d in domains
                    ],
                    "wishlist": [w.domain for w in wishes],
                    "groups": [{"id": g.id, "name": g.name} for g in groups],
                    "memberships": [[a, b] for a, b in members],
                    "invalidUserCreated": invalid_user is not None,
                    "networkAttempts": self.network_attempts,
                    "requests": list(self.requests),
                }
        if operation == "fault":
            tid = int(str(value["telegramId"]))
            assert tid in self.users and isinstance(value["enabled"], bool)
            assert self.redis is not None
            key = f"webapp:rate:v1:{self.users[tid]}:write"
            if value["enabled"]:
                await self.redis.set(key, "controlled-bad-state", ex=60)
            else:
                await self.redis.delete(key)
            return {"ok": True}
        if operation == "stop":
            self.stop.set()
            return {"networkAttempts": self.network_attempts}
        raise ValueError("unknown_fixture_command")

    async def control(self) -> None:
        while not self.stop.is_set():
            line = await asyncio.to_thread(sys.stdin.readline)
            if not line:
                self.stop.set()
                return
            if len(line) > 65536:
                raise ValueError("fixture_command_limit")
            value = json.loads(line)
            try:
                result = await self.command(value)
                response = {"id": value["id"], "ok": True, "result": result}
            except Exception:
                # Never echo signatures/credentials/RPC payload/SQL/provider text.
                response = {"id": value["id"], "ok": False, "error": "fixture_command_failed"}
            print(json.dumps(response, separators=(",", ":")), flush=True)


async def main() -> None:
    assert os.environ.get("WEBAPP_E2E") == "1", "test_fixture_only"
    assert os.environ["POSTGRES_HOST"] in ("127.0.0.1", "localhost")
    assert os.environ["REDIS_HOST"] in ("127.0.0.1", "localhost")
    assert os.environ["POSTGRES_DB"].startswith("ww_e2e_"), "dedicated_test_database_only"
    logging.disable(logging.CRITICAL)  # Test IPC stdout is private; never publish request headers.
    structlog.configure(logger_factory=structlog.ReturnLoggerFactory())
    fixture = Fixture()
    os.environ.update(
        BOT_TOKEN=fixture.token,
        WEBHOOK_BASE_URL="https://synthetic.invalid",
        WEBHOOK_SECRET=os.environ["WEBHOOK_SECRET"],
        ENVIRONMENT="development",
    )
    # Bind first: configure EXACT same-origin CORS before building the real root.
    bound = socket.socket()
    bound.bind(("127.0.0.1", 0))
    bound.setblocking(False)
    origin = "http://127.0.0.1:" + str(bound.getsockname()[1])
    os.environ["WEBAPP_ORIGIN"] = origin
    get_settings.cache_clear()
    settings = get_settings()
    sys.addaudithook(fixture.no_egress)
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    fixture.redis = redis
    assert await redis.ping()
    app = create_app(
        bot=Bot(fixture.token, session=OfflineBot()),
        dp=Dispatcher(),
        settings=settings,
        redis=redis,
    )
    dist = ROOT / "webapp/dist"
    assert (dist / "index.html").is_file(), "build_frontend_first"
    assert all(fixture.token.encode() not in p.read_bytes() for p in (dist / "assets").glob("*.js"))

    async def index(request: web.Request) -> web.StreamResponse:
        return web.FileResponse(dist / "index.html", headers={"Cache-Control": "no-store"})

    @web.middleware
    async def observed(request: web.Request, handler):
        response = await handler(request)
        if request.path.startswith("/api/webapp/"):
            assert len(fixture.requests) < 512
            fixture.requests.append(
                {"method": request.method, "path": request.path, "status": response.status}
            )
        return response

    app.middlewares.append(observed)
    app.router.add_get("/app/", index)
    app.router.add_static("/app/assets/", dist / "assets")
    runner = web.AppRunner(app, access_log=None)
    try:
        await runner.setup()
        await web.SockSite(runner, bound).start()
        print(json.dumps({"ready": True, "origin": origin}), flush=True)
        await fixture.control()
    finally:
        await runner.cleanup()
        bound.close()
    assert fixture.network_attempts == 0, "unexpected_external_attempt"


if __name__ == "__main__":
    asyncio.run(main())
