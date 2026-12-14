"""Wishlist parent identity, real translations and registered-to-free guards."""

from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, create_autospec

import pytest
from aiogram import Bot
from arq import ArqRedis
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from src.config.limits import Limits
from src.db.models import User, Wishlist
from src.db.repositories import (
    DomainRepository,
    NotificationRepository,
    UserRepository,
    WhoisCacheRepository,
    WishlistRepository,
)
from src.tasks import check_domain as cd
from src.tasks import notify_wishlist as nw
from src.whois.types import WhoisData, WhoisError


@pytest.fixture(autouse=True)
def observation_boundary(monkeypatch):
    from tests.observation_helpers import patch_observations

    patch_observations(monkeypatch, cd, "WhoisCacheRepository")


@asynccontextmanager
async def session():
    yield create_autospec(AsyncSession, instance=True)


async def test_parent_event_enqueues_original_subscription_identity(monkeypatch):
    queue = create_autospec(ArqRedis, instance=True)
    wishes = create_autospec(WishlistRepository, instance=True)
    wishes.get_subscribers_for_domain.return_value = [
        Wishlist(user_id=17, domain="example.com"),
        Wishlist(user_id=17, domain="sub.example.com"),
    ]
    monkeypatch.setattr(cd, "get_session", session)
    monkeypatch.setattr(
        "src.db.repositories.WishlistRepository",
        create_autospec(WishlistRepository, return_value=wishes),
    )
    await cd._enqueue_wishlist_notices("example.com", {"redis": queue}, [])
    assert [call.args for call in queue.enqueue_job.call_args_list] == [
        ("send_wishlist_available_notice", 17, "example.com"),
        ("send_wishlist_available_notice", 17, "sub.example.com"),
    ]


@pytest.mark.parametrize("lang", ["ru", "en"])
@pytest.mark.parametrize("outcome", ["success", "failed", "blocked"])
async def test_sender_exact_removal_only_after_send_and_real_parent_locale(
    monkeypatch, lang, outcome
):
    wishes = create_autospec(WishlistRepository, instance=True)
    users = create_autospec(UserRepository, instance=True)
    notices = create_autospec(NotificationRepository, instance=True)
    bot = create_autospec(Bot, instance=True)
    remaining = {"example.com", "sub.example.com"}
    wishes.exists.side_effect = lambda uid, name: name in remaining

    async def remove(uid, name, **kwargs):
        remaining.remove(name)

    wishes.mark_notified.side_effect = remove
    users.get_by_ids.return_value = [
        User(id=17, telegram_id=1700, language=lang, is_blocked=outcome == "blocked")
    ]
    if outcome == "failed":
        bot.send_message.side_effect = RuntimeError("test send failed")
    monkeypatch.setattr(nw, "get_session", session)
    for name, cls, value in [
        ("WishlistRepository", WishlistRepository, wishes),
        ("UserRepository", UserRepository, users),
        ("NotificationRepository", NotificationRepository, notices),
    ]:
        monkeypatch.setattr(nw, name, create_autospec(cls, return_value=value))
    await nw.send_wishlist_available_notice({"bot": bot}, 17, "sub.example.com")
    if outcome == "success":
        assert remaining == {"example.com"}
        notices.record_sent.assert_awaited_once_with(
            user_id=17, domain="sub.example.com", notification_type=nw.NOTIFICATION_TYPE
        )
        text = bot.send_message.call_args.kwargs["text"]
        assert "<b>example.com</b>" in text and "<b>sub.example.com</b>" in text
        assert ("родительского" if lang == "ru" else "parent") in text
        await nw.send_wishlist_available_notice({"bot": bot}, 17, "sub.example.com")
        assert bot.send_message.await_count == 1
    else:
        assert remaining == {"example.com", "sub.example.com"}
        wishes.mark_notified.assert_not_awaited()
        notices.record_sent.assert_not_awaited()


@pytest.mark.parametrize(
    "old_registered,new_registered", [(None, False), (False, False), (True, True), (True, False)]
)
async def test_real_success_branch_only_explicit_registered_to_free(
    monkeypatch, old_registered, new_registered
):
    cache = create_autospec(WhoisCacheRepository, instance=True)
    domains = create_autospec(DomainRepository, instance=True)
    wishes = create_autospec(WishlistRepository, instance=True)
    domains.get_subscribers_for_domain.return_value = []
    wishes.get_subscribers_for_domain.return_value = [
        Wishlist(user_id=17, domain="sub.example.com")
    ]
    monkeypatch.setattr(cd, "get_session", session)
    monkeypatch.setattr(
        cd, "WhoisCacheRepository", create_autospec(WhoisCacheRepository, return_value=cache)
    )
    monkeypatch.setattr(
        cd, "DomainRepository", create_autospec(DomainRepository, return_value=domains)
    )
    monkeypatch.setattr(
        "src.db.repositories.WishlistRepository",
        create_autospec(WishlistRepository, return_value=wishes),
    )
    enqueue = create_autospec(cd._enqueue_wishlist_notices)
    monkeypatch.setattr(cd, "_enqueue_wishlist_notices", enqueue)
    monkeypatch.setattr(cd, "_enqueue_change_notices", create_autospec(cd._enqueue_change_notices))
    monkeypatch.setattr(
        cd, "_flush_pending_followups", create_autospec(cd._flush_pending_followups)
    )
    from src.db.models import WhoisCache

    cache.get.return_value = (
        None
        if old_registered is None
        else WhoisCache(
            domain="example.com",
            registrar="Known" if old_registered else None,
            fail_count=0,
        )
    )
    token = await cd.ObservationRepository(None).reserve("whois", "example.com")
    new = WhoisData(
        domain="example.com", is_registered=new_registered
    )  # no expiry alone is not a free event
    await cd._handle_success(
        "example.com", new, {"limits": Limits()}, create_autospec(Bot, instance=True), token=token
    )
    assert enqueue.await_count == int(old_registered is True and not new_registered)


async def test_failed_lookup_cannot_enqueue_available_notice(monkeypatch):
    redis = create_autospec(Redis, instance=True)
    redis.set = AsyncMock(spec=Redis.set, return_value=True)
    redis.delete = AsyncMock(spec=Redis.delete)
    redis.eval = AsyncMock(spec=Redis.eval)
    cache = create_autospec(WhoisCacheRepository, instance=True)
    cache.get.return_value = None
    monkeypatch.setattr(cd, "get_session", session)
    monkeypatch.setattr(
        cd, "WhoisCacheRepository", create_autospec(WhoisCacheRepository, return_value=cache)
    )
    monkeypatch.setattr(
        cd,
        "lookup_domain",
        create_autospec(
            cd.lookup_domain,
            return_value=WhoisError(domain="example.com", error_type="timeout", message="test"),
        ),
    )
    monkeypatch.setattr(cd, "_handle_failure", create_autospec(cd._handle_failure))
    enqueue = create_autospec(cd._enqueue_wishlist_notices)
    monkeypatch.setattr(cd, "_enqueue_wishlist_notices", enqueue)
    await cd.check_domain(
        {"sync_redis": redis, "bot": create_autospec(Bot, instance=True)}, "example.com"
    )
    enqueue.assert_not_awaited()


@pytest.mark.parametrize("raw_domain", ["a" * 50 + ".example.com", "я" * 40 + ".example.com"])
@pytest.mark.parametrize("lang", ["ru", "en"])
@pytest.mark.parametrize("outcome", ["success", "failed", "forbidden", "blocked"])
async def test_long_fqdn_sender_real_keyboard_delivery_and_exact_removal(
    monkeypatch, raw_domain, lang, outcome
):
    from aiogram.exceptions import TelegramForbiddenError
    from aiogram.methods import SendMessage

    from src.bot.keyboards import WishlistAction
    from src.services.webapp_wishlist import wishlist_domain

    domain = wishlist_domain(raw_domain)
    assert len(domain.encode()) > 51
    wishes = create_autospec(WishlistRepository, instance=True)
    users = create_autospec(UserRepository, instance=True)
    notices = create_autospec(NotificationRepository, instance=True)
    bot = create_autospec(Bot, instance=True)
    remaining = {domain, "example.com"}
    wishes.exists.side_effect = lambda uid, name: uid == 17 and name in remaining

    async def remove(uid, name, **kwargs):
        assert uid == 17
        remaining.remove(name)

    wishes.mark_notified.side_effect = remove
    users.get_by_ids.return_value = [
        User(id=17, telegram_id=1700, language=lang, is_blocked=outcome == "blocked")
    ]
    if outcome == "failed":
        bot.send_message.side_effect = RuntimeError("test send failed")
    elif outcome == "forbidden":
        bot.send_message.side_effect = TelegramForbiddenError(
            method=SendMessage(chat_id=1700, text="test"), message="test blocked"
        )
    monkeypatch.setattr(nw, "get_session", session)
    for name, cls, value in [
        ("WishlistRepository", WishlistRepository, wishes),
        ("UserRepository", UserRepository, users),
        ("NotificationRepository", NotificationRepository, notices),
    ]:
        monkeypatch.setattr(nw, name, create_autospec(cls, return_value=value))
    # Deliberately use the real _build_keyboard, factory, CallbackData and locales.
    await nw.send_wishlist_available_notice({"bot": bot}, 17, domain)
    wishes.exists.assert_awaited_once_with(17, domain)
    if outcome == "blocked":
        bot.send_message.assert_not_awaited()
    else:
        bot.send_message.assert_awaited_once()
        message = bot.send_message.call_args.kwargs
        assert f"<code>/add {domain}</code>" in message["text"]
        assert ("отправьте боту" if lang == "ru" else "send the bot") in message["text"]
        buttons = [button for row in message["reply_markup"].inline_keyboard for button in row]
        assert buttons
        for button in buttons:
            assert button.callback_data is not None
            assert 0 < len(button.callback_data.encode("utf-8")) <= 64
            action = WishlistAction.unpack(button.callback_data)
            assert action.action == "dismiss" and action.domain == ""
    if outcome == "success":
        assert remaining == {"example.com"}
        wishes.mark_notified.assert_awaited_once_with(17, domain)
        notices.record_sent.assert_awaited_once_with(
            user_id=17, domain=domain, notification_type=nw.NOTIFICATION_TYPE
        )
    else:
        assert remaining == {domain, "example.com"}
        wishes.mark_notified.assert_not_awaited()
        notices.record_sent.assert_not_awaited()
    if outcome == "forbidden":
        users.update_settings.assert_awaited_once_with(17, is_blocked=True)


@pytest.mark.parametrize("domain_length", [51, 52])
@pytest.mark.parametrize("lang", ["ru", "en"])
async def test_sender_callback_boundary_preserves_short_legacy_actions(
    monkeypatch, domain_length, lang
):
    from src.bot.keyboards import WishlistAction

    domain = "a" * (domain_length - len(".example.com")) + ".example.com"
    wishes = create_autospec(WishlistRepository, instance=True)
    wishes.exists.return_value = True
    users = create_autospec(UserRepository, instance=True)
    users.get_by_ids.return_value = [User(id=17, telegram_id=1700, language=lang, is_blocked=False)]
    notices = create_autospec(NotificationRepository, instance=True)
    bot = create_autospec(Bot, instance=True)
    monkeypatch.setattr(nw, "get_session", session)
    for name, cls, value in [
        ("WishlistRepository", WishlistRepository, wishes),
        ("UserRepository", UserRepository, users),
        ("NotificationRepository", NotificationRepository, notices),
    ]:
        monkeypatch.setattr(nw, name, create_autospec(cls, return_value=value))
    await nw.send_wishlist_available_notice({"bot": bot}, 17, domain)
    message = bot.send_message.call_args.kwargs
    callbacks = [b.callback_data for row in message["reply_markup"].inline_keyboard for b in row]
    assert all(0 < len(c.encode()) <= 64 for c in callbacks)
    if domain_length == 51:
        assert callbacks == [
            WishlistAction(action="track", domain=domain).pack(),
            WishlistAction(action="dismiss", domain=domain).pack(),
        ]
        assert f"/add {domain}" not in message["text"]
    else:
        assert callbacks == [WishlistAction(action="dismiss", domain="").pack()]
        assert f"/add {domain}" in message["text"]
    wishes.mark_notified.assert_awaited_once_with(17, domain)
