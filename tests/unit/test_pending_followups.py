"""Actual bot registration→flush→real RU/EN formatting, spec/autospec boundaries."""

from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, create_autospec

import pytest
from aiogram import Bot
from aiogram.filters import CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from arq import ArqRedis
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.handlers import add_remove, whois
from src.config.limits import Limits
from src.db.models import User, UserDomain
from src.db.repositories import DomainRepository, UserRepository, WhoisCacheRepository
from src.locales import t
from src.services.domains import DomainService
from src.services.formatters import format_whois_response
from src.services.pending_followups import followup_key, parse_hint
from src.services.results import AddDomainResult
from src.tasks import check_domain as check
from src.utils.domains import registrable_domain
from src.utils.idn import from_punycode, normalize_domain
from src.whois.types import WhoisData


@pytest.fixture
def flow(monkeypatch):
    redis = create_autospec(Redis, instance=True)
    store = {}

    async def sadd(key, *members):
        store.setdefault(key, set()).update(members)

    async def smembers(key):
        return set(store.get(key, set()))

    async def srem(key, *members):
        store.setdefault(key, set()).difference_update(members)

    for name, effect in [("sadd", sadd), ("smembers", smembers), ("srem", srem)]:
        setattr(
            redis,
            name,
            AsyncMock(spec=getattr(Redis, name).__get__(redis, Redis), side_effect=effect),
        )
    redis.expire = AsyncMock(spec=Redis.expire.__get__(redis, Redis))
    user = User(id=1, telegram_id=101, language="ru", notify_days=[30, 7, 1])
    other = User(id=2, telegram_id=202, language="en")
    users = create_autospec(UserRepository, instance=True)
    users.get_by_ids.side_effect = lambda ids: [u for u in [user, other] if u.id in ids]
    domains = create_autospec(DomainRepository, instance=True)
    owned = {}
    domains.get_for_user.side_effect = lambda uid, name: owned.get((uid, name))
    session = create_autospec(AsyncSession, instance=True)

    @asynccontextmanager
    async def tx():
        yield session
        await session.commit()

    service = create_autospec(DomainService, instance=True)
    for module in [add_remove, whois]:
        monkeypatch.setattr(module, "get_whois_mutation_session", tx)
        monkeypatch.setattr(
            module, "DomainService", create_autospec(DomainService, return_value=service)
        )
    monkeypatch.setattr(check, "get_session", tx)
    monkeypatch.setattr(
        check, "UserRepository", create_autospec(UserRepository, return_value=users)
    )
    monkeypatch.setattr(
        check, "DomainRepository", create_autospec(DomainRepository, return_value=domains)
    )
    for module in [add_remove, whois]:
        monkeypatch.setattr(
            module, "DomainRepository", create_autospec(DomainRepository, return_value=domains)
        )
        monkeypatch.setattr(module, "WhoisCacheRepository", create_autospec(WhoisCacheRepository))
    message = create_autospec(Message, instance=True)
    message.answer = AsyncMock(spec=Message.answer.__get__(message, Message))
    bot = create_autospec(Bot, instance=True)
    queue = create_autospec(ArqRedis, instance=True)

    async def register(domain, entry="add"):
        normalized = normalize_domain(domain)
        service.add_for_user.return_value = AddDomainResult(
            status="added_pending", normalized_domain=normalized
        )
        if entry == "add":
            await add_remove.cmd_add(
                message,
                CommandObject(command="add", args=domain),
                user,
                user.language,
                queue,
                redis,
                Limits(),
                create_autospec(FSMContext, instance=True),
            )
        else:
            await whois._track(
                message,
                user=user,
                lang=user.language,
                domain=domain,
                arq_redis=queue,
                redis=redis,
                limits=Limits(),
            )

    return redis, store, user, other, domains, owned, session, message, bot, register


@pytest.mark.parametrize("entry", ["add", "track"])
@pytest.mark.parametrize("lang", ["ru", "en"])
@pytest.mark.parametrize(
    "names", [["sub.example.com", "other.example.com"], ["под.пример.рф", "другой.пример.рф"]]
)
async def test_multiple_originals_same_user_parent_actual_registration_flush(
    flow, entry, lang, names
):
    redis, store, user, _, domains, owned, session, message, bot, register = flow
    user.language = lang
    originals = [normalize_domain(n) for n in names]
    parent = registrable_domain(originals[0])
    for original in originals:
        owned[user.id, original] = UserDomain(
            id=len(owned) + 1, user_id=user.id, domain=original, registrable_domain=parent
        )
        await register(original, entry)
    await register(originals[0], entry)  # Same pair dedups, different originals never collapse.
    assert len(store[followup_key(parent)]) == 2
    data = WhoisData(
        domain=parent,
        is_registered=True,
        registrar="Offline Registry",
        expires_at=datetime(2030, 1, 1, tzinfo=UTC),
    )
    await check._flush_pending_followups(parent, data, {"sync_redis": redis}, bot)
    assert bot.send_message.await_count == 2
    bodies = {call.kwargs["text"] for call in bot.send_message.await_args_list}
    for original in originals:
        expected = (
            t(
                "commands.whois.subdomain_banner",
                lang,
                subdomain=from_punycode(original),
                parent=from_punycode(parent),
            )
            + "\n\n"
            + format_whois_response(data, lang=lang, show_source=False)
        )
        assert expected in bodies
        assert any(
            call.args == (user.id, original) for call in domains.get_for_user.await_args_list
        )
    assert not store[followup_key(parent)]
    await check._flush_pending_followups(parent, data, {"sync_redis": redis}, bot)
    assert bot.send_message.await_count == 2
    assert message.answer.await_count == 3 and session.commit.await_count >= 3


@pytest.mark.parametrize(
    "mode", ["unsubscribe", "foreign", "parent", "legacy_parent", "legacy_original"]
)
@pytest.mark.parametrize("lang", ["ru", "en"])
async def test_current_ownership_parent_and_legacy_members(flow, mode, lang):
    redis, store, user, other, domains, owned, _, _, bot, register = flow
    user.language = lang
    original = "example.com" if mode in ["parent", "legacy_parent"] else "sub.example.com"
    row = UserDomain(id=1, user_id=user.id, domain=original, registrable_domain="example.com")
    owned[user.id, original] = row
    await register(original)
    key = followup_key("example.com")
    flushed = "example.com"
    if mode == "unsubscribe":
        owned.clear()
    elif mode == "foreign":
        owned.clear()
        owned[other.id, original] = UserDomain(
            id=2, user_id=other.id, domain=original, registrable_domain="example.com"
        )
    elif mode == "legacy_parent":
        store[key] = {"1", b"1", "malformed", "v1:2:foreign.com"}
    elif mode == "legacy_original":
        store[key] = set()
        flushed = original
        store[followup_key(original)] = {"1"}
    data = WhoisData(domain="example.com", is_registered=True, registrar="Offline Registry")
    await check._flush_pending_followups(flushed, data, {"sync_redis": redis}, bot)
    if mode in ["unsubscribe", "foreign"]:
        bot.send_message.assert_not_awaited()
    else:
        assert bot.send_message.await_count == 1
        text = bot.send_message.await_args.kwargs["text"]
        assert original in text
        assert format_whois_response(data, lang=lang, show_source=False) in text


@pytest.mark.parametrize("entry", ["add", "track"])
@pytest.mark.parametrize("broken", ["sadd", "expire"])
async def test_hint_failure_after_commit_is_still_saved_pending(flow, entry, broken):
    redis, _, user, _, _, _, session, message, bot, register = flow
    getattr(redis, broken).side_effect = ConnectionError("private Redis detail")
    await register("sub.example.com", entry)
    session.commit.assert_awaited_once()
    assert message.answer.await_args.args == (
        t("commands.add.success_no_data", user.language, domain="sub.example.com"),
    )
    bot.send_message.assert_not_awaited()


@pytest.mark.parametrize(
    "raw",
    [
        "v1:0:example.com",
        "v1:1:foreign.com",
        "v1:True:example.com",
        b"\xff",
        "v2:1:example.com",
        "v1:1:EXAMPLE.COM",
        True,
        "9" * 40,
    ],
)
async def test_unrelated_or_invalid_hint_rejected(raw):
    assert parse_hint(raw, "example.com") is None


@pytest.mark.parametrize("lang", ["ru", "en"])
async def test_followup_uses_actual_acquisition_clock_not_send_time(flow, lang):
    redis, store, user, _, domains, owned, session, message, bot, register = flow
    user.language = lang
    original = "example.com"
    owned[user.id, original] = UserDomain(
        id=23, user_id=user.id, domain=original, registrable_domain=original
    )
    await register(original)
    data = WhoisData(domain=original, is_registered=True, registrar="Offline Registry")
    acquired = datetime.now(UTC) - timedelta(days=2)
    await check._flush_pending_followups(
        original, data, {"sync_redis": redis}, bot, fetched_at=acquired
    )
    body = bot.send_message.await_args.kwargs["text"]
    assert t("commands.whois.source_just_now", lang) not in body
    assert format_whois_response(data, lang=lang, fetched_at=acquired) == body
