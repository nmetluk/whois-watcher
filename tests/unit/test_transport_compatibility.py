"""Small localhost aiogram/aiohttp compatibility gate for the explicit transport override."""

import asyncio
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, create_autospec

import pytest
from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError, TelegramServerError
from aiogram.types import BufferedInputFile, Message
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from arq import ArqRedis
from redis.asyncio import Redis

from src.bot import webhook
from src.config.settings import Settings
from tests.webapp_helpers import admitted_limiter


@asynccontextmanager
async def telegram_api():
    seen = []
    release = asyncio.Event()

    async def handler(request):
        method = request.match_info["method"]
        seen.append(method)
        if method == "sendDocument":
            parts = await request.multipart()
            fields = {}
            files = {}
            while part := await parts.next():
                content = bytes(await part.read())
                if part.filename:
                    files[part.filename] = content
                else:
                    fields[part.name] = content.decode()
            assert files == {"fixture.txt": b"ordinary small file"} and fields["chat_id"] == "99"
            result = {
                "message_id": 12,
                "date": 1700000000,
                "chat": {"id": 99, "type": "private"},
                "document": {
                    "file_id": "local-file",
                    "file_unique_id": "local-unique",
                    "file_name": "fixture.txt",
                },
            }
        elif method == "sendMessage":
            form = await request.post()
            value = form["text"]
            if value == "bad":
                return web.json_response(
                    {"ok": False, "error_code": 400, "description": "Bad Request: synthetic"},
                    status=400,
                )
            if value == "server":
                return web.json_response(
                    {"ok": False, "error_code": 500, "description": "synthetic server error"},
                    status=500,
                )
            if value == "timeout":
                await release.wait()
            result = {
                "message_id": 11,
                "date": 1700000000,
                "chat": {"id": 99, "type": "private"},
                "text": value,
            }
        elif method == "getMe":
            result = {
                "id": 123,
                "is_bot": True,
                "first_name": "Local test",
                "username": "local_test_bot",
            }
        else:
            assert method in {"setWebhook", "deleteWebhook", "setMyCommands"}
            result = True
        return web.json_response({"ok": True, "result": result})

    app = web.Application()
    app.router.add_post("/bot{token}/{method}", handler)
    async with TestServer(app) as server:
        session = AiohttpSession(
            api=TelegramAPIServer.from_base(str(server.make_url("/")).rstrip("/")), timeout=1
        )
        bot = Bot("123:TEST", session=session)
        try:
            yield bot, seen, release
        finally:
            release.set()
            await session.close()


async def test_real_bot_client_json_file_errors_and_session_lifecycle():
    async with telegram_api() as (bot, seen, release):
        native = await bot.session.create_session()
        assert (await bot.get_me()).id == 123
        assert (await bot.send_message(99, "ordinary text")).text == "ordinary text"
        message = await bot.send_document(
            99, BufferedInputFile(b"ordinary small file", filename="fixture.txt")
        )
        assert message.document.file_name == "fixture.txt"
        with pytest.raises(TelegramBadRequest):
            await bot.send_message(99, "bad")
        with pytest.raises(TelegramServerError):
            await bot.send_message(99, "server")
        with pytest.raises(TelegramNetworkError, match="timeout"):
            await bot.send_message(99, "timeout", request_timeout=0.05)
        release.set()
        assert (await bot.get_me()).username == "local_test_bot"
        assert seen[:3] == ["getMe", "sendMessage", "sendDocument"]
        await bot.session.close()
        assert native.closed
        reopened = await bot.session.create_session()
        assert reopened is not native and not reopened.closed
        assert (await bot.get_me()).id == 123
    assert reopened.closed


async def test_real_inbound_root_subapp_webhook_auth_and_di(monkeypatch):
    async with telegram_api() as (bot, seen, _):
        dispatcher = Dispatcher()
        dispose = create_autospec(webhook.dispose_engine)
        monkeypatch.setattr(webhook, "dispose_engine", dispose)
        handled = asyncio.Event()
        pool = create_autospec(ArqRedis, instance=True)
        redis = create_autospec(Redis, instance=True)
        # Redis.close is a decorated sync wrapper returning an awaitable.
        pool.close = AsyncMock(spec=ArqRedis.close, return_value=None)
        redis.close = AsyncMock(spec=Redis.close, return_value=None)

        async def message_handler(message: Message, arq_redis: ArqRedis):
            assert message.text == "ordinary inbound" and message.bot is bot and arq_redis is pool
            handled.set()

        dispatcher.message.register(message_handler)
        monkeypatch.setattr(
            webhook, "create_pool", create_autospec(webhook.create_pool, return_value=pool)
        )
        settings = Settings(
            bot_token="123:TEST",
            webhook_base_url="https://local.example",
            webhook_secret="synthetic-secret",
        )
        root = webhook.create_app(
            rate_limiter=admitted_limiter(), bot=bot, dp=dispatcher, settings=settings, redis=redis
        )
        async with TestClient(TestServer(root)) as c:
            assert (await c.get("/health")).status == 200
            assert (await c.get("/api/webapp/portfolio")).status == 401
            update = {
                "update_id": 1,
                "message": {
                    "message_id": 1,
                    "date": 1700000000,
                    "chat": {"id": 99, "type": "private"},
                    "from": {"id": 99, "is_bot": False, "first_name": "Synthetic"},
                    "text": "ordinary inbound",
                },
            }
            assert (await c.post(settings.webhook_path, json=update)).status == 401
            response = await c.post(
                settings.webhook_path,
                json=update,
                headers={"X-Telegram-Bot-Api-Secret-Token": "synthetic-secret"},
            )
            assert response.status == 200
            await asyncio.wait_for(handled.wait(), 2)
        assert "setWebhook" in seen and "deleteWebhook" in seen and seen.count("setMyCommands") == 2
        dispose.assert_awaited_once()
        pool.close.assert_awaited_once()
        redis.close.assert_awaited_once()
