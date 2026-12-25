"""Mounted only inside fresh synthetic release containers, never in shipped image.

Real main/worker/ARQ registration, lifecycle, DB and Redis remain in use. Only the
Telegram and WHOIS transport boundaries are controlled, with signature checks.
"""

from __future__ import annotations

import importlib
import json
import runpy
import sys
import time
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from typing import cast
from unittest.mock import create_autospec

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from aiogram.methods.base import TelegramMethod, TelegramType
from aiogram.types import Chat, Message, PhotoSize, User, WebhookInfo

from src.bot import app
from src.config.limits import Limits
from src.whois.types import WhoisData


class OfflineSession(AiohttpSession):
    async def make_request(
        self, bot: Bot, method: TelegramMethod[TelegramType], timeout: int | None = None
    ) -> TelegramType:
        name = method.__api_method__
        if name == "getMe":
            result = User(
                id=123456, is_bot=True, first_name="Owned release", username="owned_release_bot"
            )
        elif name == "getWebhookInfo":
            result = WebhookInfo(
                url="https://owned.invalid/webhook",
                has_custom_certificate=False,
                pending_update_count=0,
            )
        elif name == "sendMessage":
            result = Message(
                message_id=1,
                date=datetime.now(UTC),
                chat=Chat(id=int(method.chat_id), type="private"),
                text=method.text,
            )
        elif name == "sendPhoto":
            from chart_first_use import record_photo

            width, height = await record_photo(method.photo, method.chat_id, method.caption)
            result = Message(
                message_id=1,
                date=datetime.now(UTC),
                chat=Chat(id=int(method.chat_id), type="channel"),
                caption=method.caption,
                photo=[
                    PhotoSize(file_id="owned", file_unique_id="owned", width=width, height=height)
                ],
            )
        elif name in (
            "setWebhook",
            "deleteWebhook",
            "setMyCommands",
            "deleteMyCommands",
            "answerCallbackQuery",
        ):
            result = True
        else:
            raise AssertionError("unplanned offline Telegram method")
        return cast(TelegramType, result)


def create_bot(token: str) -> Bot:
    return Bot(
        token, session=OfflineSession(), default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )


async def lookup(domain: str, *, limits: Limits | None = None) -> WhoisData:
    if domain != "example.com" and not domain.endswith(".example.com"):
        raise AssertionError("unplanned offline WHOIS domain")
    return WhoisData(
        domain=domain,
        is_registered=True,
        registrar="Owned synthetic registrar",
        expires_at=datetime.now(UTC) + timedelta(days=90),
    )


def main() -> None:
    started = time.monotonic()
    role = sys.argv[1]
    if role not in ("bot", "worker", "scheduler"):
        raise ValueError("offline role")
    original_create_bot = app.create_bot
    app.create_bot = create_autospec(original_create_bot, side_effect=create_bot)
    client = importlib.import_module("src.whois.client")
    # Resolve imported aliases BEFORE either real callable is replaced. Importing
    # the task after the first patch would try to spec an already mocked alias.
    task = importlib.import_module("src.tasks.check_domain")
    client.lookup_domain = create_autospec(client.lookup_domain, side_effect=lookup)
    # Patch the task's imported transport before ARQ captures real task functions.
    task.lookup_domain = create_autospec(task.lookup_domain, side_effect=lookup)
    configuration = importlib.import_module("src.tasks.arq_config")
    configuration.create_bot = create_autospec(original_create_bot, side_effect=create_bot)
    if len(sys.argv) == 5 and sys.argv[2] == "--chart-first" and role == "worker":
        from chart_first_use import run

        run(sys.argv[3], sys.argv[4])
        return
    sys.argv = ["src.main" if role == "bot" else "src.worker"]
    if role == "scheduler":
        sys.argv.append("--scheduler")
    try:
        runpy.run_module(sys.argv[0], run_name="__main__")
    except BaseException as error:
        with suppress(Exception):
            from scripts.release_lib.probe_observation import role_failure

            role_failure(role, error)
        # Same exception/cancellation propagates. Exception notes appear AFTER
        # the traceback, inside the existing bounded owned-container log tail.
        # Main elapsed excludes imports before main; process CPU is total.
        error.add_note(
            "OWNED_ROLE_FAILURE:"
            + json.dumps(
                {
                    "role": role,
                    "mainElapsedMs": int((time.monotonic() - started) * 1000),
                    "processCpuMs": int(time.process_time() * 1000),
                    "arqConnectTimeout": configuration.WorkerSettings.redis_settings.conn_timeout,
                },
                sort_keys=True,
            )
        )
        raise


if __name__ == "__main__":
    main()
