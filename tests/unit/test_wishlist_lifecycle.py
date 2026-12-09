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
    old = (
        None
        if old_registered is None
        else WhoisData(domain="example.com", is_registered=old_registered)
    )
    new = WhoisData(
        domain="example.com", is_registered=new_registered
    )  # no expiry alone is not a free event
    await cd._handle_success(
        "example.com", new, old, {"limits": Limits()}, create_autospec(Bot, instance=True)
    )
    assert enqueue.await_count == int(old_registered is True and not new_registered)


async def test_failed_lookup_cannot_enqueue_available_notice(monkeypatch):
    redis = create_autospec(Redis, instance=True)
    redis.set = AsyncMock(spec=Redis.set, return_value=True)
    redis.delete = AsyncMock(spec=Redis.delete)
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
