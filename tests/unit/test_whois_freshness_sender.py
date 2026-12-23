"""Real card composition, with schema-shaped caches and spec'ed I/O boundaries."""

from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from html.parser import HTMLParser
from unittest.mock import AsyncMock, create_autospec

import pytest
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import CommandObject
from aiogram.methods import SendMessage
from aiogram.types import Chat, Message
from arq import ArqRedis
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.handlers import whois
from src.config.limits import Limits
from src.config.settings import Settings
from src.db.models import DNSCache, EmailIntelCache, SSLCache, User, UserDomain, WhoisCache
from src.locales import t
from src.services.domains import DomainService
from src.services.results import FacadeResult
from src.whois.types import WhoisContact, WhoisData

NOW = datetime(2026, 12, 11, 12, tzinfo=UTC)


class ParsedHTML(HTMLParser):
    def __init__(self, value):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.text = ""
        self.feed(value)
        self.close()
        assert not self.stack

    def handle_starttag(self, tag, attrs):
        assert tag in {"b", "i", "code", "a", "s", "u", "pre"}
        self.stack.append(tag)

    def handle_endtag(self, tag):
        assert self.stack.pop() == tag

    def handle_data(self, data):
        self.text += data


@pytest.fixture
def card(monkeypatch):
    ensure_fresh_mx = whois.ensure_fresh_mx
    classes = {
        name: getattr(whois, name)
        for name in (
            "WhoisCacheRepository",
            "DNSCacheRepository",
            "SSLCacheRepository",
            "EmailIntelCacheRepository",
            "DomainRepository",
            "WishlistRepository",
        )
    }

    async def send(
        *,
        ns=13,
        lang="en",
        domain="example.com",
        dns_enabled=True,
        track_dns=True,
        muted=False,
        fail_at=None,
        hostile=False,
    ):
        from src.services import freshness_format

        class FrozenDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return NOW

        monkeypatch.setattr(freshness_format, "datetime", FrozenDateTime)
        parent = whois.registrable_domain(domain)
        source = WhoisData(
            domain=parent,
            is_registered=True,
            expires_at=NOW + timedelta(days=365),
            created_at=NOW - timedelta(days=365),
            registrar="Synthetic Registrar " + "International " * 16,
            name_servers=[f"ns{i}.primary.regional.infrastructure.example.net" for i in range(ns)],
            status=[
                side + kind + "Prohibited"
                for side in ("client", "server")
                for kind in ("Transfer", "Update", "Delete")
            ],
            contacts=[
                WhoisContact(
                    role="registrant",
                    organization=(
                        "Synthetic Domain Holding "
                        + "Regional " * 12
                        + "Company Ltd."
                        + (' <b>& "unsafe"' if hostile else "")
                    ),
                    country="US",
                )
            ],
        )
        success = NOW - timedelta(hours=2)
        next_at = NOW + timedelta(days=1)
        common = {
            "last_result_code": "ok",
            "next_check_at": next_at,
            "fail_count": 0,
            "last_error": None,
        }
        caches = {
            "WhoisCacheRepository": WhoisCache(
                domain=parent,
                name_servers=source.name_servers,
                fetched_at=success,
                last_successful_fetch_at=success,
                **common,
            ),
            "DNSCacheRepository": DNSCache(
                domain=domain,
                last_checked_at=success,
                last_successful_check_at=success,
                resolution_state="resolved",
                a_records=["192.0.2.1", "192.0.2.2"],
                aaaa_records=["2001:db8::1", "2001:db8::2"],
                ns_records=[
                    f"ns{i}.secondary.regional.infrastructure.example.net" for i in range(ns)
                ],
                **common,
            ),
            "SSLCacheRepository": SSLCache(
                domain=domain,
                last_checked_at=success,
                last_successful_check_at=success,
                has_certificate=True,
                issuer_cn="Synthetic Certificate Authority " + "International " * 8,
                not_after=NOW + timedelta(days=60),
                **common,
            ),
            "EmailIntelCacheRepository": EmailIntelCache(
                domain=domain,
                fetched_at=success,
                last_attempt_at=success,
                last_successful_check_at=success,
                mx_records=[
                    {"host": f"mx{i}.mail.delivery.infrastructure.example.net", "priority": 10 + i}
                    for i in range(3)
                ],
                spf_record="v=spf1 -all",
                spf_mode="fail",
                dmarc_policy="reject",
                **common,
            ),
        }
        subscription = UserDomain(
            id=23,
            user_id=1,
            domain=domain,
            registrable_domain=parent,
            track_dns=track_dns,
            track_ssl=True,
            track_email=True,
            is_muted=muted,
        )
        for name in (*caches, "DomainRepository", "WishlistRepository"):
            cls = classes[name]
            repo = create_autospec(cls, instance=True)
            if name in caches:
                repo.get.return_value = caches[name]
            elif name == "DomainRepository":
                repo.exists.return_value = True
                repo.get_for_user.return_value = subscription
            else:
                repo.exists.return_value = False
            monkeypatch.setattr(whois, name, create_autospec(cls, return_value=repo))
        service = create_autospec(DomainService, instance=True)
        service.lookup_for_user.return_value = FacadeResult(data=source, result_origin="cache")
        monkeypatch.setattr(
            whois, "DomainService", create_autospec(DomainService, return_value=service)
        )

        @asynccontextmanager
        async def session():
            yield create_autospec(AsyncSession, instance=True)

        monkeypatch.setattr(whois, "get_session", session)
        # This suite isolates card composition, not the explicit MX refresh action.
        monkeypatch.setattr(
            whois,
            "ensure_fresh_mx",
            create_autospec(ensure_fresh_mx, return_value=caches["EmailIntelCacheRepository"]),
        )
        settings = Settings(dns_enabled=dns_enabled)
        message = create_autospec(Message, instance=True)
        message.chat = Chat(id=1, type="private")
        message.answer_document = AsyncMock(spec=Message.answer_document)
        sent = []
        send.message = message

        async def answer(text, **kwargs):
            sent.append((text, kwargs))
            if fail_at is not None and len(sent) == fail_at:
                raise TelegramBadRequest(
                    method=SendMessage(chat_id=1, text="synthetic"), message="controlled failure"
                )
            return create_autospec(Message, instance=True)

        message.answer = AsyncMock(spec=Message.answer, side_effect=answer)
        # Updated to explicit Settings DI together with the production signature.
        await whois.cmd_whois(
            message,
            CommandObject(command="whois", args=domain),
            User(id=1, telegram_id=1, timezone="Europe/Berlin"),
            lang,
            create_autospec(ArqRedis, instance=True),
            Limits(),
            settings,
        )
        return sent, message, settings

    yield send


@pytest.mark.parametrize("lang", ["ru", "en"])
@pytest.mark.parametrize("domain", ["example.com", "xn--e1afmkfd.xn--p1ai"])
async def test_real_sender_keeps_every_message_bounded_and_all_sections(card, lang, domain):
    sent, _, _ = await card(lang=lang, domain=domain)
    texts = [ParsedHTML(text).text for text, _ in sent]
    assert all(0 < len(text) <= 4096 for text in texts), list(map(len, texts))
    assert t("freshness.title", lang) in "".join(texts)
    assert "ns12.primary." in "".join(texts) and "ns12.secondary." in "".join(texts)
    buttons = sent[-1][1]["reply_markup"]
    assert any(
        "raw" in (button.callback_data or "") for row in buttons.inline_keyboard for button in row
    )


async def test_raw_html_over_budget_is_not_a_false_reject(card):
    sent, _, _ = await card(ns=12)
    assert len(sent) == 1
    assert len(sent[0][0]) > 4096
    assert len(ParsedHTML(sent[0][0]).text) <= 4096


@pytest.mark.parametrize("lang", ["ru", "en"])
@pytest.mark.parametrize(
    "enabled,tracking,muted",
    [(False, True, False), (True, True, False), (True, False, False), (True, True, True)],
)
async def test_bot_entry_dns_context_and_whois_independence(card, lang, enabled, tracking, muted):
    sent, _, _ = await card(ns=1, lang=lang, dns_enabled=enabled, track_dns=tracking, muted=muted)
    body = "\n".join(text for text, _ in sent)
    dns_line = body.split("DNS ·", 1)[1].split("SSL ·", 1)[0]
    whois_line = body.split("WHOIS ·", 1)[1].split("DNS ·", 1)[0]
    expected = "scheduled" if enabled and tracking and not muted else "disabled"
    assert t("freshness.schedule." + expected, lang) in dns_line
    assert t("freshness.schedule.scheduled", lang) in whois_line


@pytest.mark.parametrize("fail_at", [1, 2])
async def test_sender_escaping_and_send_failure_stops_without_false_success(card, fail_at):
    sent, _, _ = await card(hostile=True)
    body = "".join(ParsedHTML(text).text for text, _ in sent)
    assert '<b>& "unsafe"' in body
    with pytest.raises(TelegramBadRequest, match="controlled failure"):
        await card(fail_at=fail_at)
    assert card.message.answer.await_count == fail_at
    card.message.answer_document.assert_not_awaited()


@pytest.mark.parametrize("entry", ["whois", "check", "text", "refresh", "awaiting"])
async def test_every_card_entry_forwards_actual_settings(monkeypatch, entry):
    from aiogram.fsm.context import FSMContext
    from aiogram.types import CallbackQuery
    from redis.asyncio import Redis

    from src.bot.handlers import awaiting_arg, check, text

    settings = Settings(dns_enabled=False)
    user = User(id=1, telegram_id=1)
    message = create_autospec(Message, instance=True)
    message.text = "example.com"
    state = create_autospec(FSMContext, instance=True)
    state.get_state.return_value = None
    redis = create_autospec(Redis, instance=True)
    redis.set = AsyncMock(spec=Redis.set, return_value=True)
    arq = create_autospec(ArqRedis, instance=True)
    shared = {
        "user": user,
        "lang": "en",
        "arq_redis": arq,
        "limits": Limits(),
        "settings": settings,
    }
    card_mock = create_autospec(whois._send_whois_card)
    for module in (whois, check, text):
        monkeypatch.setattr(module, "_send_whois_card", card_mock)
    if entry == "whois":
        await whois.cmd_whois(message, CommandObject(command="whois", args="example.com"), **shared)
    elif entry == "check":
        await check.cmd_check(
            message,
            CommandObject(command="check", args="example.com"),
            redis=redis,
            state=state,
            **shared,
        )
    elif entry == "text":
        await text.handle_plain_text(message, state, **shared)
    elif entry == "refresh":
        query = create_autospec(CallbackQuery, instance=True)
        query.message = message
        query.answer = AsyncMock(spec=CallbackQuery.answer)
        await whois.on_whois_action(
            query, whois.WhoisAction(action="refresh", domain="example.com"), redis=redis, **shared
        )
    else:
        await awaiting_arg._dispatch(
            cmd="check", domain="example.com", message=message, redis=redis, state=state, **shared
        )
    card_mock.assert_awaited_once()
    assert card_mock.await_args.kwargs["settings"] is settings


@pytest.mark.parametrize("lang", ["ru", "en"])
async def test_oversized_atomic_block_has_complete_document_and_actions(card, lang):
    sent, message, _ = await card(ns=40, lang=lang)
    assert not sent
    message.answer_document.assert_awaited_once()
    file = message.answer_document.await_args.args[0]
    text = ParsedHTML(file.data.decode()).text
    assert "ns39.primary." in text and "ns39.secondary." in text
    assert t("freshness.title", lang) in text
    kwargs = message.answer_document.await_args.kwargs
    assert len(kwargs["caption"]) <= 1024 and kwargs["reply_markup"]


def test_composer_counts_decoded_characters_at_exact_boundary():
    from src.services.whois_card import compose_card

    at_limit = "<b>" + "&amp;" * 4096 + "</b>"
    assert compose_card([at_limit]) == [at_limit]
    assert compose_card([at_limit, "next"]) == [at_limit, "next"]
    assert compose_card(["x" * 4097]) is None
