"""Real sender, formatter/locales, Bot transport and committed SQL attempt evidence."""

import asyncio
from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from html import unescape
from typing import TypeVar, cast
from unittest.mock import create_autospec

import pytest
from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.exceptions import TelegramForbiddenError
from aiogram.methods import SendMessage
from aiogram.methods.base import TelegramMethod
from aiogram.types import Chat, Message
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import DomainChangeRecipient, SentNotification, User, UserDomain
from src.db.repositories.domain_history import DomainHistoryRepository
from src.tasks import domain_history as sender
from tests.integration.test_history_repository import history_fixture as history_database
from tests.integration.test_history_repository import stage

history_fixture = history_database

T = TypeVar("T")
pytestmark = pytest.mark.arq


class Transport(BaseSession):
    def __init__(self):
        super().__init__()
        self.calls = []
        self.error = None

    async def close(self):
        pass

    async def make_request(self, bot: Bot, method: TelegramMethod[T], timeout=None) -> T:
        assert isinstance(method, SendMessage)
        self.calls.append(method)
        if self.error is not None:
            raise self.error
        return cast(
            T,
            Message(
                message_id=7,
                date=datetime.now(UTC),
                chat=Chat(id=method.chat_id, type="private"),
                text=method.text,
            ),
        )

    async def stream_content(self, url, **kwargs) -> AsyncGenerator[bytes, None]:
        raise AssertionError("external_network_forbidden")
        yield b""


@pytest.fixture
async def delivery(history_fixture, monkeypatch):
    from contextlib import asynccontextmanager

    engine, name, users, subscriptions = history_fixture

    @asynccontextmanager
    async def sessions():
        async with AsyncSession(engine, expire_on_commit=False) as session:
            try:
                yield session
                await session.commit()
            except BaseException:
                await session.rollback()
                raise

    monkeypatch.setattr(sender, "get_session", sessions)
    transport = Transport()
    bot = Bot(token="123456:synthetic", session=transport)
    pending = await stage(engine, name)
    async with AsyncSession(engine) as session:
        recipient = await session.scalar(
            select(DomainChangeRecipient).where(DomainChangeRecipient.user_id == users[0].id)
        )
        assert recipient.id in pending
        identity = recipient.id
    try:
        yield (
            history_fixture,
            identity,
            transport,
            {
                "bot": bot,
                "job_id": "history:v1:" + str(identity),
            },
        )
    finally:
        await bot.session.close()


@pytest.mark.parametrize("language", ["ru", "en"])
async def test_real_transport_locale_timezone_snapshot_and_duplicate_no_resend(delivery, language):
    (engine, name, users, _), identity, transport, ctx = delivery
    async with AsyncSession(engine) as session:
        await session.execute(
            update(User)
            .where(User.id == users[0].id)
            .values(language=language, timezone="Asia/Tokyo")
        )
        await session.commit()
    await sender.send_domain_history_notice_v1(ctx, str(identity))
    await sender.send_domain_history_notice_v1(ctx, str(identity))
    assert len(transport.calls) == 1
    message = transport.calls[0]
    plain = unescape(message.text)
    assert "192.0.2.1" in plain and "192.0.2.2" in plain
    assert ("NS unchanged" if language == "en" else "NS прежние") in plain
    assert ("Before" if language == "en" else "Было") in plain
    assert ("Full snapshot" if language == "en" else "Полный снимок") in plain
    assert "/whois " + name in plain
    assert len(plain.encode("utf-16-le")) // 2 <= 4096
    assert message.reply_markup is not None
    assert all(
        len(button.callback_data.encode()) <= 64
        for row in message.reply_markup.inline_keyboard
        for button in row
    )
    async with AsyncSession(engine) as session:
        row = await session.get(DomainChangeRecipient, identity)
        assert row.delivery_state == "telegram_accepted" and row.telegram_message_id == 7
        assert row.accepted_at is not None and row.attempt_token is not None
        mirror = await session.scalar(
            select(SentNotification).where(SentNotification.user_id == users[0].id)
        )
        assert mirror.notification_type == "dns_a_change" and mirror.domain == name


@pytest.mark.parametrize("failure", ["forbidden", "network", "cancelled"])
async def test_actual_wire_failure_keeps_precise_evidence_and_never_resends(delivery, failure):
    (engine, _, users, _), identity, transport, ctx = delivery
    if failure == "forbidden":
        transport.error = TelegramForbiddenError(
            method=SendMessage(chat_id=1, text="synthetic"), message="synthetic"
        )
        await sender.send_domain_history_notice_v1(ctx, str(identity))
    else:
        original = (
            asyncio.CancelledError("synthetic")
            if failure == "cancelled"
            else RuntimeError("synthetic")
        )
        transport.error = original
        with pytest.raises(type(original)) as raised:
            await sender.send_domain_history_notice_v1(ctx, str(identity))
        assert raised.value is original
    await sender.send_domain_history_notice_v1(ctx, str(identity))
    assert len(transport.calls) == 1
    async with AsyncSession(engine) as session:
        row = await session.get(DomainChangeRecipient, identity)
        assert row.delivery_state == ("rejected" if failure == "forbidden" else "unknown")
        assert row.telegram_message_id is None and row.accepted_at is None
        assert (
            row.error_code
            == {
                "forbidden": "provider_forbidden",
                "network": "network_unknown",
                "cancelled": "cancelled",
            }[failure]
        )
        assert (
            await session.scalar(
                select(func.count())
                .select_from(SentNotification)
                .where(SentNotification.user_id == users[0].id)
            )
            == 0
        )
        assert (await session.get(User, users[0].id)).is_blocked is (failure == "forbidden")


async def test_acceptance_commit_failure_is_not_false_success_or_another_wire_attempt(
    delivery, monkeypatch
):
    (engine, _, _, _), identity, transport, ctx = delivery
    original = RuntimeError("synthetic SQL evidence failure")
    finish = create_autospec(DomainHistoryRepository.finish_send, side_effect=original)
    with monkeypatch.context() as patch:
        patch.setattr(DomainHistoryRepository, "finish_send", finish)
        with pytest.raises(RuntimeError) as raised:
            await sender.send_domain_history_notice_v1(ctx, str(identity))
        assert raised.value is original
    await sender.send_domain_history_notice_v1(ctx, str(identity))
    assert len(transport.calls) == 1
    async with AsyncSession(engine) as session:
        row = await session.get(DomainChangeRecipient, identity)
        assert row.delivery_state == "unknown" and row.accepted_at is None


async def test_wire_cancellation_survives_evidence_failure(delivery, monkeypatch):
    _, identity, transport, ctx = delivery
    original = asyncio.CancelledError("synthetic source cancellation")
    transport.error = original
    monkeypatch.setattr(
        DomainHistoryRepository,
        "finish_send",
        create_autospec(
            DomainHistoryRepository.finish_send,
            side_effect=RuntimeError("synthetic cleanup failure"),
        ),
    )
    with pytest.raises(asyncio.CancelledError) as raised:
        await sender.send_domain_history_notice_v1(ctx, str(identity))
    assert raised.value is original and len(transport.calls) == 1


@pytest.mark.parametrize("mode", ["deleted", "muted", "wrong_job"])
async def test_current_lifetime_and_transport_identity_before_wire(delivery, mode):
    (engine, _, _, subscriptions), identity, transport, ctx = delivery
    async with AsyncSession(engine) as session:
        if mode == "deleted":
            await session.execute(delete(UserDomain).where(UserDomain.id == subscriptions[0].id))
        elif mode == "muted":
            await session.execute(
                update(UserDomain).where(UserDomain.id == subscriptions[0].id).values(is_muted=True)
            )
        else:
            ctx["job_id"] = "send_dns_change_notice"
        await session.commit()
    if mode == "wrong_job":
        with pytest.raises(ValueError, match="history_job_identity"):
            await sender.send_domain_history_notice_v1(ctx, str(identity))
    else:
        await sender.send_domain_history_notice_v1(ctx, str(identity))
    assert transport.calls == []


@pytest.mark.parametrize("history_fixture", ["long_ascii", "long_idn"], indirect=True)
@pytest.mark.parametrize("language", ["ru", "en"])
async def test_long_domain_real_keyboard_fallback_escaped_bounded_body_and_full_identity(
    delivery, language
):
    from html.parser import HTMLParser

    from src.bot.keyboards import NotifyAction
    from src.config.limits import Limits
    from src.db.models import DomainChangeEvent
    from src.domain_history.snapshots import Context, Values, project

    (engine, name, users, _), identity, transport, ctx = delivery
    with pytest.raises(ValueError):
        NotifyAction(action="refresh", domain=name).pack()
    payload = project(
        "dns",
        "a_changed",
        Values(a_records=["192.0.2.1"]),
        Values(a_records=["192.0.2.2"]),
        Context(
            old_ns=["<&😀" * 100 for _ in range(64)],
            new_ns=["<&😀" * 100 for _ in range(64)],
            ns_unchanged=False,
        ),
        Limits(),
    )
    async with AsyncSession(engine) as session:
        row = await session.get(DomainChangeRecipient, identity)
        await session.execute(update(User).where(User.id == users[0].id).values(language=language))
        await session.execute(
            update(DomainChangeEvent)
            .where(DomainChangeEvent.id == row.event_id)
            .values(payload=payload.model_dump(mode="json", by_alias=True, exclude_unset=True))
        )
        await session.commit()
    await sender.send_domain_history_notice_v1(ctx, str(identity))
    assert len(transport.calls) == 1
    message = transport.calls[0]
    assert message.reply_markup is None
    assert "/whois " + name in unescape(message.text)
    assert len(unescape(message.text).encode("utf-16-le")) // 2 <= 4096
    assert ("Summary preview" if language == "en" else "Краткий снимок") in unescape(message.text)

    class Parser(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.tags = []
            self.data = []

        def handle_starttag(self, tag, attrs):
            self.tags.append(tag)

        def handle_data(self, data):
            self.data.append(data)

    parser = Parser()
    parser.feed(message.text)
    parser.close()
    assert parser.tags == [] and "".join(parser.data) == unescape(message.text)
    async with AsyncSession(engine) as session:
        row = await session.get(DomainChangeRecipient, identity)
        assert row.delivery_state == "telegram_accepted" and row.telegram_message_id == 7
