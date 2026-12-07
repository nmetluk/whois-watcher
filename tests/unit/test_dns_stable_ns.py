"""NS-based IP filtering uses the original check, not a later mutable cache."""

from contextlib import asynccontextmanager
from datetime import UTC, datetime
from unittest.mock import AsyncMock, create_autospec, patch

import pytest
from aiogram import Bot
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.handlers.notify_config import _ALLOWED_TOGGLE_FIELDS, on_notify_config
from src.bot.keyboards import _TOGGLE_FIELDS, NotifyConfig, notify_config_keyboard
from src.db.models import DNSCache, User, UserDomain
from src.db.repositories import DNSCacheRepository, DomainRepository, NotificationRepository
from src.db.repositories.users import UserRepository
from src.dns_monitor import DNSRecords, compute_dns_diff
from src.tasks.notify_dns_changes import _TYPE_MAP, send_dns_change_notice


@pytest.mark.parametrize(
    ("old_ns", "new_ns", "unchanged"),
    [
        (["NS1.example.com.", "ns2.example.com"], ["ns2.example.com.", "ns1.example.com"], True),
        (["ns1.example.com"], ["ns3.example.com"], False),
        ([], [], False),
        (["ns1.example.com"], [], False),
        ([], ["ns1.example.com"], False),
    ],
)
def test_ns_stability_requires_known_equal_sets(old_ns, new_ns, unchanged):
    old = DNSCache(ns_records=old_ns, last_checked_at=datetime.now(UTC))
    new = DNSRecords(domain="example.com", is_reachable=True, ns_records=new_ns)
    diff = compute_dns_diff(old, new, [])
    assert diff.ns_unchanged is unchanged
    if unchanged:
        assert not diff.ns_changed


@pytest.mark.parametrize("language", ["ru", "en"])
@pytest.mark.parametrize("change_type", ["a_changed", "aaaa_changed"])
@pytest.mark.parametrize(
    "mute,unchanged,suppressed",
    [(True, True, True), (False, True, False), (True, False, False), (True, None, False)],
)
async def test_delivery_filter_and_snapshot(language, change_type, mute, unchanged, suppressed):
    ud = UserDomain(
        domain="example.com",
        is_muted=False,
        track_dns=True,
        notify_dns_a_change=True,
        notify_dns_aaaa_change=True,
        mute_ip_same_ns=mute,
    )
    user = User(id=1, telegram_id=123, language=language, is_blocked=False)
    bot = create_autospec(Bot, instance=True)
    domain_repo = create_autospec(DomainRepository, instance=True)
    domain_repo.get_for_user.return_value = ud
    user_repo = create_autospec(UserRepository, instance=True)
    user_repo.get_by_ids.return_value = [user]
    cache_repo = create_autospec(DNSCacheRepository, instance=True)
    cache_repo.get.return_value = DNSCache(a_records=["192.0.2.99"], aaaa_records=[])
    notif_repo = create_autospec(NotificationRepository, instance=True)

    @asynccontextmanager
    async def session():
        yield AsyncMock(spec=AsyncSession)

    with (
        patch("src.tasks.notify_dns_changes.get_session", session),
        patch(
            "src.tasks.notify_dns_changes.DomainRepository", autospec=True, return_value=domain_repo
        ),
        patch("src.tasks.notify_dns_changes.UserRepository", autospec=True, return_value=user_repo),
        patch(
            "src.tasks.notify_dns_changes.DNSCacheRepository",
            autospec=True,
            return_value=cache_repo,
        ),
        patch(
            "src.tasks.notify_dns_changes.NotificationRepository",
            autospec=True,
            return_value=notif_repo,
        ),
    ):
        await send_dns_change_notice(
            {"bot": bot},
            1,
            "example.com",
            change_type,
            ns_unchanged=unchanged,
            ns_records=["ns1.example.com", "<ns2>"],
            records=["192.0.2.2"],
        )
    if suppressed:
        bot.send_message.assert_not_awaited()
        notif_repo.record_sent.assert_not_awaited()
    else:
        body = bot.send_message.await_args.kwargs["text"]
        assert "192.0.2.2" in body
        assert "192.0.2.99" not in body
        assert ("ns1.example.com" in body) is (unchanged is True)
        if unchanged:
            assert "&lt;ns2&gt;" in body
            assert ("не изменились" if language == "ru" else "have not changed") in body
        notif_repo.record_sent.assert_awaited_once()


def test_notification_fields_exist_and_buttons_are_allowed():
    for field, _ in _TOGGLE_FIELDS:
        assert field in UserDomain.__table__.columns
        assert field in _ALLOWED_TOGGLE_FIELDS
    for _, _, field in _TYPE_MAP.values():
        assert field in UserDomain.__table__.columns


async def test_new_toggle_callback_persists_setting():
    from aiogram.fsm.context import FSMContext
    from aiogram.types import CallbackQuery, Message

    ud = UserDomain(domain="example.com", mute_ip_same_ns=False)
    user = User(id=1)
    query = create_autospec(CallbackQuery, instance=True)
    query.answer = AsyncMock(spec=CallbackQuery.answer)
    query.message = create_autospec(Message, instance=True)
    query.message.edit_reply_markup = AsyncMock(spec=Message.edit_reply_markup)
    data = NotifyConfig(action="toggle", domain="example.com", field="mute_ip_same_ns")
    with (
        patch(
            "src.bot.handlers.notify_config._load_user_domain",
            autospec=True,
            return_value=(user, ud),
        ),
        patch("src.bot.handlers.notify_config._persist", autospec=True) as persist,
    ):
        await on_notify_config(query, data, user, "ru", create_autospec(FSMContext, instance=True))
    persist.assert_awaited_once_with(1, "example.com", mute_ip_same_ns=True)
    keyboard = notify_config_keyboard(ud, lang="ru")
    assert any("прежних NS" in button.text for row in keyboard.inline_keyboard for button in row)
