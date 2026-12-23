"""Real committed caches/queue, bot entries and DNS collectors; no external DNS/HTTP."""

import asyncio
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, create_autospec
from uuid import uuid4

import dns.asyncresolver
import dns.exception
import dns.rdata
import dns.resolver
import pytest
from aiogram import Bot
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.exceptions import TelegramNetworkError
from aiogram.filters import CommandObject
from aiogram.methods import SendMessage
from aiogram.types import CallbackQuery, Chat, Message
from arq import create_pool
from arq.connections import RedisSettings
from arq.jobs import Job
from sqlalchemy import DateTime, delete, func, literal, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker

from src.bot.handlers import whois
from src.config.limits import Limits
from src.config.settings import Settings
from src.db import session as database
from src.db.models import DNSCache, EmailDeepCache, EmailIntelCache, SSLCache, User, UserDomain
from src.db.repositories import EmailDeepCacheRepository, EmailIntelCacheRepository, UserRepository
from src.email_intel import client, deep_client
from src.locales import t
from src.services import email_mx
from src.services.domains import DomainService
from src.services.formatters import format_email_deep
from src.services.mx_source import current_mx_source, deep_report_is_fresh
from src.services.results import FacadeResult
from src.tasks import check_email_deep as deep_task
from src.tasks import check_email_intel as basic_task
from src.tasks import email_intel_scheduler as scheduler
from src.utils.mx_freshness import MX_SOURCE_KEY
from src.whois.types import WhoisData

pytestmark = pytest.mark.arq


@pytest.mark.parametrize("zone", ["UTC", "Europe/Berlin"])
@pytest.mark.parametrize(
    "age,fresh",
    [
        (timedelta(hours=24) - timedelta(microseconds=1), True),
        (timedelta(hours=24), False),
        (timedelta(hours=24, microseconds=1), False),
    ],
)
async def test_sql_due_uses_utc_elapsed_day_even_across_dst(
    real_db_session, monkeypatch, zone, age, fresh
):
    import src.db.repositories.email_intel_cache as repository_module

    anchor = datetime(2026, 10, 25, 1, 30, tzinfo=UTC)  # Berlin's 25-hour calendar day.
    # Control only the SQL clock boundary. All other functions/SQL run on PG.
    monkeypatch.setattr(
        repository_module,
        "func",
        SimpleNamespace(
            now=lambda: literal(anchor, type_=DateTime(timezone=True)),
            least=func.least,
            coalesce=func.coalesce,
            jsonb_typeof=func.jsonb_typeof,
            timezone=func.timezone,
        ),
    )
    domain = uuid4().hex + ".net"
    s = real_db_session
    user = await UserRepository(s).create(int(uuid4().hex[:12], 16))
    try:
        s.add(
            UserDomain(
                user_id=user.id,
                domain=domain,
                registrable_domain=domain,
                track_email=True,
                is_muted=False,
            )
        )
        s.add(
            EmailIntelCache(
                domain=domain,
                fetched_at=anchor - age,
                last_successful_check_at=anchor - age,
                next_check_at=anchor + timedelta(days=7),
                is_reachable=True,
                mx_records=[],
            )
        )
        await s.commit()
        maker = async_sessionmaker(s.bind, expire_on_commit=False)
        async with maker() as reader:
            await reader.execute(select(func.set_config("TimeZone", zone, True)))
            due = await EmailIntelCacheRepository(reader).get_due_for_check(limit=500)
            assert (domain in [row.domain for row in due]) is not fresh
    finally:
        await s.execute(delete(User).where(User.id == user.id))
        await s.execute(delete(EmailIntelCache).where(EmailIntelCache.domain == domain))
        await s.commit()


@pytest.fixture
async def mx(real_db_session, integration_redis_url, monkeypatch):
    maker = async_sessionmaker(real_db_session.bind, expire_on_commit=False)
    domain = uuid4().hex + ".net"
    clock = SimpleNamespace(now=datetime.now(UTC))

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return clock.now

    @asynccontextmanager
    async def transaction():
        async with maker() as session:
            try:
                yield session
                await session.commit()
            except BaseException:
                await session.rollback()
                raise

    for module in (whois, email_mx, basic_task, deep_task, scheduler):
        monkeypatch.setattr(module, "get_session", transaction)
        if hasattr(module, "datetime"):
            monkeypatch.setattr(module, "datetime", Clock)
    queue = await create_pool(RedisSettings.from_dsn(integration_redis_url))
    queue.default_queue_name = "mx-test:" + uuid4().hex
    settings = Settings(dns_nameservers=["127.0.0.1"])
    ctx = {
        "redis": queue,
        "sync_redis": queue,
        "settings": settings,
        "bot": create_autospec(Bot, instance=True),
    }
    state = SimpleNamespace(
        records=[(10, "mx-a.example.net"), (15, "mx-b.example.net")], error=False, calls=[]
    )
    resolver = create_autospec(dns.asyncresolver.Resolver, instance=True)

    async def resolve(name, kind, **kwargs):
        state.calls.append((name, kind))
        if kind == "MX":
            if state.error:
                raise dns.exception.Timeout()
            return [
                dns.rdata.from_text("IN", "MX", f"{priority} {host}.")
                for priority, host in state.records
            ]
        if kind == "TLSA":
            return [dns.rdata.from_text("IN", "TLSA", "3 1 1 " + "ab" * 32)]
        if name == domain and kind == "TXT":
            return [dns.rdata.from_text("IN", "TXT", '"v=spf1 -all"')]
        if name == "_dmarc." + domain:
            return [dns.rdata.from_text("IN", "TXT", '"v=DMARC1; p=reject"')]
        raise dns.resolver.NoAnswer()

    resolver.resolve.side_effect = resolve
    builders = []
    for module in (client, deep_client):
        builder = create_autospec(module.build_resolver, return_value=resolver)
        monkeypatch.setattr(module, "build_resolver", builder)
        builders.append(builder)
    async with transaction() as session:
        user = await UserRepository(session).create(int(uuid4().hex[:12], 16))
    try:
        yield SimpleNamespace(
            domain=domain,
            clock=clock,
            tx=transaction,
            queue=queue,
            ctx=ctx,
            state=state,
            settings=settings,
            user=user,
            builders=builders,
        )
    finally:
        async with transaction() as session:
            await session.execute(delete(User).where(User.id == user.id))
            for model in (EmailDeepCache, EmailIntelCache, DNSCache, SSLCache):
                await session.execute(
                    delete(model).where(model.domain.in_([domain, "sub." + domain]))
                )
        jobs = await queue.zrange(queue.default_queue_name, 0, -1)
        for job in jobs:
            jid = job.decode() if isinstance(job, bytes) else job
            await queue.delete("arq:job:" + jid, "arq:result:" + jid)
        await queue.delete(
            queue.default_queue_name,
            "email_intel_check_in_progress:" + domain,
            "email_deep_in_progress:" + domain,
        )
        await queue.aclose()


async def seed(mx, *, age=timedelta(days=7), observed=True):
    stamp = mx.clock.now - age
    async with mx.tx() as session:
        await EmailIntelCacheRepository(session).upsert(
            mx.domain,
            fetched_at=stamp,
            last_successful_check_at=stamp if observed else None,
            last_attempt_at=stamp if observed else None,
            last_result_code="ok" if observed else None,
            is_reachable=True,
            mx_records=[{"host": "mx-old.example.net", "priority": 10}],
            spf_record="v=spf1 -all",
            spf_mode="fail",
            dmarc_policy="reject",
            next_check_at=mx.clock.now + timedelta(days=7),
            fail_count=0,
            last_error=None,
        )


@pytest.mark.parametrize("lang", ["ru", "en"])
@pytest.mark.parametrize(
    "age,observed",
    [
        (None, True),
        (timedelta(hours=24), True),
        (timedelta(days=7), True),
        (timedelta(hours=24) - timedelta(microseconds=1), True),
        (timedelta(hours=1), False),
        (timedelta(seconds=-1), True),
    ],
)
async def test_actual_whois_refreshes_before_render_even_without_subscription(
    mx, monkeypatch, lang, age, observed
):
    if age is not None:
        await seed(mx, age=age, observed=observed)
    service = create_autospec(DomainService, instance=True)
    service.lookup_for_user.return_value = FacadeResult(
        data=WhoisData(domain=mx.domain, is_registered=True), result_origin="cache"
    )
    monkeypatch.setattr(
        whois, "DomainService", create_autospec(DomainService, return_value=service)
    )
    message = create_autospec(Message, instance=True)
    message.answer = AsyncMock(spec=Message.answer)
    message.chat = Chat(id=123, type="private")
    await whois.cmd_whois(
        message,
        CommandObject(command="whois", args=mx.domain),
        mx.user,
        lang,
        mx.queue,
        Limits(),
        mx.settings,
    )
    text = "\n".join(call.args[0] for call in message.answer.await_args_list)
    refreshed = age is None or not observed or age < timedelta(0) or age >= timedelta(hours=24)
    assert ("mx-a.example.net" in text) is refreshed
    assert ("mx-b.example.net" in text) is refreshed
    assert ("mx-old.example.net" in text) is not refreshed
    if refreshed:
        assert "10 mx-a.example.net, 15 mx-b.example.net" in text
    assert sum(kind == "MX" for _, kind in mx.state.calls) == int(refreshed)
    async with mx.tx() as session:
        cache = await EmailIntelCacheRepository(session).get(mx.domain)
        assert cache.mx_records == (
            [{"host": h, "priority": p} for p, h in mx.state.records]
            if refreshed
            else [{"host": "mx-old.example.net", "priority": 10}]
        )
        assert (
            await session.scalar(select(UserDomain.id).where(UserDomain.domain == mx.domain))
            is None
        )
    for builder in mx.builders[:1]:
        if refreshed:
            builder.assert_called_once_with(mx.settings)


@pytest.mark.parametrize("lang", ["ru", "en"])
@pytest.mark.parametrize("age", [timedelta(days=7), timedelta(hours=1)])
async def test_real_worker_dns_failure_keeps_good_snapshot_and_never_uses_old_dane(mx, lang, age):
    await seed(mx, age=age)
    previous_failure = int(age < timedelta(days=1))
    if previous_failure:
        async with mx.tx() as session:
            cache = await session.get(EmailIntelCache, mx.domain)
            cache.fail_count, cache.last_error, cache.last_result_code = 1, "synthetic", "timeout"
            cache.last_attempt_at = mx.clock.now
    mx.state.error = True
    result = await deep_task.check_email_deep(mx.ctx, mx.domain, 123, lang)
    assert result["status"] == "mx_unavailable"
    assert not any(kind == "TLSA" for _, kind in mx.state.calls)
    mx.ctx["bot"].send_message.assert_awaited_once_with(
        123, t("tasks.deliver.failed.email_mx", lang, domain=mx.domain)
    )
    async with mx.tx() as session:
        cache = await EmailIntelCacheRepository(session).get(mx.domain)
        assert cache.mx_records == [{"host": "mx-old.example.net", "priority": 10}]
        assert cache.last_successful_check_at == mx.clock.now - age
        assert cache.fail_count == 1 + previous_failure
        assert await session.get(EmailDeepCache, mx.domain) is None


async def test_whois_basic_refresh_keeps_original_subdomain_target(mx, monkeypatch):
    await seed(mx)
    original = "sub." + mx.domain
    service = create_autospec(DomainService, instance=True)
    service.lookup_for_user.return_value = FacadeResult(
        data=WhoisData(domain=mx.domain, is_registered=True), result_origin="cache"
    )
    monkeypatch.setattr(
        whois, "DomainService", create_autospec(DomainService, return_value=service)
    )
    message = create_autospec(Message, instance=True)
    message.answer = AsyncMock(spec=Message.answer)
    message.chat = Chat(id=123, type="private")
    await whois.cmd_whois(
        message,
        CommandObject(command="whois", args=original),
        mx.user,
        "en",
        mx.queue,
        Limits(),
        mx.settings,
    )
    assert (original, "MX") in mx.state.calls
    assert (mx.domain, "MX") not in mx.state.calls
    async with mx.tx() as session:
        parent = await session.get(EmailIntelCache, mx.domain)
        child = await session.get(EmailIntelCache, original)
        assert parent.mx_records == [{"host": "mx-old.example.net", "priority": 10}]
        assert child.mx_records == [{"host": h, "priority": p} for p, h in mx.state.records]


@pytest.mark.parametrize("empty", [False, True])
async def test_real_deep_worker_calls_real_dane_with_refreshed_mx_and_stores_provenance(mx, empty):
    await seed(mx)
    if empty:
        mx.state.records = []
    result = await deep_task.check_email_deep(mx.ctx, mx.domain)
    assert result["status"] == "success"
    assert {name for name, kind in mx.state.calls if kind == "TLSA"} == {
        "_25._tcp." + host for _, host in mx.state.records
    }
    async with mx.tx() as session:
        basic = await session.get(EmailIntelCache, mx.domain)
        deep = await session.get(EmailDeepCache, mx.domain)
        assert deep_report_is_fresh(deep, basic, now=mx.clock.now)
        assert deep.dane[MX_SOURCE_KEY]["records"] == [
            {"host": h, "priority": p} for p, h in mx.state.records
        ]
    mx.builders[1].assert_called_once_with(mx.settings)


@pytest.mark.parametrize("lang", ["ru", "en"])
@pytest.mark.parametrize(
    "mode", ["fresh", "expired_source", "renewed_same_mx", "changed_mx", "legacy"]
)
async def test_real_ready_callback_checks_original_source_not_only_own_ten_minutes(mx, mode, lang):
    await seed(mx, age=timedelta(hours=23, minutes=58))
    async with mx.tx() as session:
        basic = await session.get(EmailIntelCache, mx.domain)
        source = current_mx_source(basic, now=mx.clock.now)
        session.add(
            EmailDeepCache(
                domain=mx.domain,
                fetched_at=mx.clock.now,
                next_check_at=mx.clock.now + timedelta(minutes=10),
                is_reachable=True,
                fail_count=0,
                last_error=None,
                dane={
                    "host_tlsa": {"mx-old.example.net": True},
                    **({MX_SOURCE_KEY: source.model_dump(mode="json")} if mode != "legacy" else {}),
                },
            )
        )
        if mode == "changed_mx":
            basic.mx_records = [{"host": "mx-a.example.net", "priority": 15}]
    if mode in ("expired_source", "renewed_same_mx"):
        mx.clock.now += timedelta(minutes=3)
    if mode == "renewed_same_mx":
        async with mx.tx() as session:
            basic = await session.get(EmailIntelCache, mx.domain)
            basic.fetched_at = basic.last_successful_check_at = basic.last_attempt_at = mx.clock.now
    query = create_autospec(CallbackQuery, instance=True)
    query.answer = AsyncMock(spec=CallbackQuery.answer)
    query.message = create_autospec(Message, instance=True)
    query.message.reply = AsyncMock(spec=Message.reply)
    query.message.chat = Chat(id=123, type="private")
    await whois._show_deep_email_from_whois_card(
        query=query, user=mx.user, lang=lang, domain="sub." + mx.domain, arq_redis=mx.queue
    )
    # Existing deep-button parent routing remains intact for a subdomain.
    assert await mx.queue.zcard(mx.queue.default_queue_name) == int(mode != "fresh")
    body = query.message.reply.await_args.args[0]
    if mode == "fresh":
        assert "mx-old.example.net" in body
        assert not mx.state.calls
    else:
        assert "mx-old.example.net" not in body
        assert body == t("deep_email.searching", lang, domain=mx.domain)
        result = await deep_task.check_email_deep(mx.ctx, mx.domain)
        assert result["status"] == "success"
        if mode == "expired_source":
            assert (mx.domain, "MX") in mx.state.calls
            assert {name for name, kind in mx.state.calls if kind == "TLSA"} == {
                "_25._tcp.mx-a.example.net",
                "_25._tcp.mx-b.example.net",
            }
        elif mode == "renewed_same_mx":
            assert (mx.domain, "MX") not in mx.state.calls
            assert ("_25._tcp.mx-old.example.net", "TLSA") in mx.state.calls


async def enqueue_deep_from_card(mx, lang):
    query = create_autospec(CallbackQuery, instance=True)
    query.answer = AsyncMock(spec=CallbackQuery.answer)
    query.message = create_autospec(Message, instance=True)
    query.message.reply = AsyncMock(spec=Message.reply)
    query.message.chat = Chat(id=123, type="private")
    await whois.on_whois_action(
        query=query,
        callback_data=whois.WhoisAction(action="deep_email", domain=mx.domain),
        user=mx.user,
        lang=lang,
        arq_redis=mx.queue,
        redis=mx.queue,
        limits=Limits(),
        settings=mx.settings,
    )
    query.message.reply.assert_awaited_once()
    assert query.message.reply.await_args.args == (
        t("deep_email.searching", lang, domain=mx.domain),
    )
    (job_id,) = await mx.queue.zrange(mx.queue.default_queue_name, 0, -1)
    job = await Job(job_id.decode(), mx.queue, _queue_name=mx.queue.default_queue_name).info()
    assert job is not None
    assert job.function == "check_email_deep"
    assert job.args == (mx.domain,)
    assert job.kwargs == {"deliver_chat_id": 123, "deliver_lang": lang}
    return job


@pytest.mark.parametrize("lang", ["ru", "en"])
async def test_real_deep_collection_then_button_at_exact_mx_expiry(mx, lang):
    await seed(mx, age=timedelta(hours=23, minutes=59, seconds=59))
    first = await deep_task.check_email_deep(mx.ctx, mx.domain)
    assert first["status"] == "success"
    assert ("_25._tcp.mx-old.example.net", "TLSA") in mx.state.calls
    assert (mx.domain, "MX") not in mx.state.calls

    mx.clock.now += timedelta(seconds=1)
    mx.state.calls.clear()
    job = await enqueue_deep_from_card(mx, lang)

    second = await deep_task.check_email_deep(mx.ctx, *job.args, **job.kwargs)
    assert second["status"] == "success"
    assert (mx.domain, "MX") in mx.state.calls
    assert {name for name, kind in mx.state.calls if kind == "TLSA"} == {
        "_25._tcp.mx-a.example.net",
        "_25._tcp.mx-b.example.net",
    }
    async with mx.tx() as session:
        cache = await session.get(EmailDeepCache, mx.domain)
        basic = await session.get(EmailIntelCache, mx.domain)
        assert cache.fetched_at == mx.clock.now
        assert deep_report_is_fresh(cache, basic, now=mx.clock.now)
        assert cache.dane[MX_SOURCE_KEY]["records"] == [
            {"host": "mx-a.example.net", "priority": 10},
            {"host": "mx-b.example.net", "priority": 15},
        ]
    assert await mx.queue.get("email_deep_in_progress:" + mx.domain) is None


@pytest.fixture
async def deep_delivery(mx, real_db_session, monkeypatch):
    maker = async_sessionmaker(real_db_session.bind, expire_on_commit=False, autoflush=False)
    monkeypatch.setattr(database, "_get_sessionmaker", lambda: maker)
    monkeypatch.setattr(deep_task, "get_session", database.get_session)
    transport = AiohttpSession()
    request = create_autospec(transport.make_request, return_value=True)
    monkeypatch.setattr(transport, "make_request", request)
    bot = Bot(token="123:TEST", session=transport)
    mx.ctx["bot"] = bot
    async with bot.context():
        yield request


@pytest.mark.parametrize("lang", ["ru", "en"])
@pytest.mark.parametrize("previous", [False, True])
async def test_one_click_delivers_exact_committed_deep_report(mx, deep_delivery, lang, previous):
    await seed(mx, age=timedelta(hours=23, minutes=59, seconds=59))
    if previous:
        initial = await deep_task.check_email_deep(mx.ctx, mx.domain)
        assert initial["status"] == "success"
        async with mx.tx() as session:
            old = await session.get(EmailDeepCache, mx.domain)
            assert set(old.dane["host_tlsa"]) == {"mx-old.example.net"}
    mx.clock.now += timedelta(seconds=1)
    deep_delivery.assert_not_awaited()
    job = await enqueue_deep_from_card(mx, lang)
    at_send = []

    async def send(bot, method, timeout=None):
        async with mx.tx() as reader:
            saved = await reader.get(EmailDeepCache, mx.domain)
            at_send.append(saved)
        return True

    deep_delivery.side_effect = send
    result = await deep_task.check_email_deep(mx.ctx, *job.args, **job.kwargs)
    assert result["status"] == "success"
    deep_delivery.assert_awaited_once()
    method = deep_delivery.await_args.args[1]
    assert isinstance(method, SendMessage)
    assert method.chat_id == 123
    assert t("deep_email.header", lang, domain=mx.domain) in method.text
    assert "mx-old.example.net" not in method.text
    for _, host in mx.state.records:
        assert host in method.text
    (saved,) = at_send
    assert saved is not None
    assert saved.fetched_at == mx.clock.now
    assert method.text == format_email_deep(saved, lang=lang)
    assert saved.dane[MX_SOURCE_KEY]["records"] == [
        {"host": host, "priority": priority} for priority, host in mx.state.records
    ]


async def test_deep_delivery_does_not_send_expired_source_after_commit(
    mx, deep_delivery, monkeypatch
):
    await seed(mx, age=timedelta(hours=23, minutes=59, seconds=59))
    job = await enqueue_deep_from_card(mx, "ru")

    @asynccontextmanager
    async def commit_at_expiry():
        async with database.get_session() as session:
            yield session
        mx.clock.now += timedelta(seconds=1)

    monkeypatch.setattr(deep_task, "get_session", commit_at_expiry)
    result = await deep_task.check_email_deep(mx.ctx, *job.args, **job.kwargs)
    assert result["status"] == "success"  # collection committed
    deep_delivery.assert_awaited_once()
    method = deep_delivery.await_args.args[1]
    assert isinstance(method, SendMessage)
    assert method.text == t("tasks.deliver.failed.email_deep", "ru", domain=mx.domain)
    async with mx.tx() as reader:
        cache = await reader.get(EmailDeepCache, mx.domain)
        basic = await reader.get(EmailIntelCache, mx.domain)
        assert cache is not None
        assert not deep_report_is_fresh(cache, basic, now=mx.clock.now)


async def test_deep_delivery_uses_own_snapshot_after_competing_commit(
    mx, deep_delivery, monkeypatch
):
    await seed(mx)
    job = await enqueue_deep_from_card(mx, "en")
    writes = []

    @asynccontextmanager
    async def commit_then_replace():
        async with database.get_session() as session:
            yield session
        # A separate transaction wins between this worker's commit and its send.
        async with mx.tx() as writer:
            repo = EmailDeepCacheRepository(writer)
            own = await repo.get(mx.domain)
            if own is not None and not writes:
                writes.append(own.dane["host_tlsa"])
                await repo.upsert(
                    mx.domain,
                    dane={
                        **own.dane,
                        "host_tlsa": {"mx-other-run.example.net": True},
                    },
                )

    monkeypatch.setattr(deep_task, "get_session", commit_then_replace)
    observed = []

    async def send(bot, method, timeout=None):
        async with mx.tx() as reader:
            current = await reader.get(EmailDeepCache, mx.domain)
            observed.append(current.dane["host_tlsa"] if current is not None else None)
        return True

    deep_delivery.side_effect = send
    result = await deep_task.check_email_deep(mx.ctx, *job.args, **job.kwargs)
    assert result["status"] == "success"
    assert writes == [{host: True for _, host in mx.state.records}]
    deep_delivery.assert_awaited_once()
    assert observed == [{"mx-other-run.example.net": True}]
    method = deep_delivery.await_args.args[1]
    assert isinstance(method, SendMessage)
    assert "mx-other-run.example.net" not in method.text
    assert all(host in method.text for _, host in mx.state.records)


@pytest.mark.parametrize("outcome", ["commit_failure", "transport_failure", "no_chat"])
async def test_deep_commit_and_delivery_failures_are_independent(
    mx, deep_delivery, monkeypatch, outcome
):
    await seed(mx)
    if outcome == "commit_failure":
        audit = create_autospec(deep_task.audit)
        monkeypatch.setattr(deep_task, "audit", audit)

        next_is_writer = True

        @asynccontextmanager
        async def fail_at_commit():
            nonlocal next_is_writer
            writer, next_is_writer = next_is_writer, False
            async with database.get_session() as session:
                yield session
                if not writer:
                    return
                # The statements succeed here; PostgreSQL rejects the deferred
                # constraint only when the production session manager commits.
                await session.execute(
                    text(
                        "CREATE TEMP TABLE deep_commit_guard ("
                        "id integer UNIQUE DEFERRABLE INITIALLY DEFERRED) ON COMMIT DROP"
                    )
                )
                await session.execute(text("INSERT INTO deep_commit_guard VALUES (1), (1)"))

        monkeypatch.setattr(deep_task, "get_session", fail_at_commit)
    if outcome == "transport_failure":

        async def fail_delivery(bot, method, timeout=None):
            raise TelegramNetworkError(method=method, message="synthetic delivery failure")

        deep_delivery.side_effect = fail_delivery

    if outcome == "no_chat":
        result = await deep_task.check_email_deep(mx.ctx, mx.domain)
    else:
        job = await enqueue_deep_from_card(mx, "en")
        result = await deep_task.check_email_deep(mx.ctx, *job.args, **job.kwargs)
    async with mx.tx() as reader:
        saved = await reader.get(EmailDeepCache, mx.domain)
    if outcome == "commit_failure":
        assert result["status"] == "internal_error"
        assert saved is None
        audit.assert_awaited_once()
        deep_delivery.assert_awaited_once()
        method = deep_delivery.await_args.args[1]
        assert isinstance(method, SendMessage)
        assert method.text == t("tasks.deliver.failed.email_deep", "en", domain=mx.domain)
    else:
        assert result["status"] == "success"
        assert saved is not None and saved.fetched_at == mx.clock.now
        if outcome == "transport_failure":
            deep_delivery.assert_awaited_once()
            method = deep_delivery.await_args.args[1]
            assert isinstance(method, SendMessage)
            assert t("deep_email.header", "en", domain=mx.domain) in method.text
        else:
            deep_delivery.assert_not_awaited()
    assert await mx.queue.get("email_deep_in_progress:" + mx.domain) is None


@pytest.mark.parametrize("replace_owner", [False, True])
async def test_deep_lock_only_released_by_owning_worker(mx, monkeypatch, replace_owner):
    await seed(mx, age=timedelta(hours=1))
    original = deep_client.fetch_deep_email
    entered = [asyncio.Event(), asyncio.Event()]
    finish = [asyncio.Event(), asyncio.Event()]
    calls = 0

    async def delayed(domain, *, mx_hosts=None, settings=None):
        nonlocal calls
        index = calls
        calls += 1
        entered[index].set()
        await finish[index].wait()
        return await original(domain, mx_hosts=mx_hosts, settings=settings)

    monkeypatch.setattr(
        deep_task, "fetch_deep_email", create_autospec(original, side_effect=delayed)
    )
    key = "email_deep_in_progress:" + mx.domain
    first = asyncio.create_task(deep_task.check_email_deep(mx.ctx, mx.domain))
    workers = [first]
    try:
        await asyncio.wait_for(entered[0].wait(), timeout=5)
        owner = await mx.queue.get(key)
        assert owner is not None
        assert await mx.queue.ttl(key) > 0
        duplicate = await deep_task.check_email_deep(mx.ctx, mx.domain)
        assert duplicate["status"] == "already_in_progress"
        assert calls == 1
        assert await mx.queue.get(key) == owner

        if not replace_owner:
            first.cancel()
            with pytest.raises(asyncio.CancelledError):
                await first
            assert await mx.queue.get(key) is None
            return

        # Expire the original Redis lease immediately without waiting 90 seconds.
        assert await mx.queue.pexpire(key, 0)
        second = asyncio.create_task(deep_task.check_email_deep(mx.ctx, mx.domain))
        workers.append(second)
        await asyncio.wait_for(entered[1].wait(), timeout=5)
        replacement = await mx.queue.get(key)
        assert replacement is not None and replacement != owner
        finish[0].set()
        assert (await asyncio.wait_for(first, timeout=5))["status"] == "success"
        assert await mx.queue.get(key) == replacement
        assert (await deep_task.check_email_deep(mx.ctx, mx.domain))[
            "status"
        ] == "already_in_progress"
        assert calls == 2
        finish[1].set()
        assert (await asyncio.wait_for(second, timeout=5))["status"] == "success"
        assert await mx.queue.get(key) is None
    finally:
        for worker in workers:
            if not worker.done():
                worker.cancel()
        await asyncio.gather(*workers, return_exceptions=True)


async def test_weekly_active_row_selected_bounded_and_scheduler_deduplicates_before_daily_refresh(
    mx,
):
    await seed(mx)
    async with mx.tx() as session:
        session.add(
            UserDomain(
                user_id=mx.user.id,
                domain=mx.domain,
                registrable_domain=mx.domain,
                track_email=True,
                is_muted=False,
            )
        )
    async with mx.tx() as session:
        repo = EmailIntelCacheRepository(session)
        due = await repo.get_due_for_check(limit=scheduler.BATCH_LIMIT)
        assert mx.domain in [row.domain for row in due]
        assert len(await repo.get_due_for_check(limit=1)) <= 1
    await scheduler.email_intel_scheduler_tick(mx.ctx)
    await scheduler.email_intel_scheduler_tick(mx.ctx)
    queued = await mx.queue.zrange(mx.queue.default_queue_name, 0, -1)
    infos = [
        await Job(jid.decode(), mx.queue, _queue_name=mx.queue.default_queue_name).info()
        for jid in queued
    ]
    assert sum(info is not None and info.args == (mx.domain,) for info in infos) == 1
    assert all(
        info.function == "check_email_intel"
        for info in infos
        if info is not None and info.args == (mx.domain,)
    )
    await basic_task.check_email_intel(mx.ctx, mx.domain)
    async with mx.tx() as session:
        cache = await session.get(EmailIntelCache, mx.domain)
        assert cache.next_check_at == mx.clock.now + timedelta(days=1)
        assert current_mx_source(cache, now=mx.clock.now) is not None
        due = await EmailIntelCacheRepository(session).get_due_for_check(
            limit=scheduler.BATCH_LIMIT
        )
        assert mx.domain not in [row.domain for row in due]


@pytest.mark.parametrize(
    "mode,selected",
    [
        ("muted", False),
        ("off", False),
        ("failed", False),
        ("fresh", False),
        ("old", True),
        ("no_success", True),
        ("future", True),
    ],
)
async def test_due_query_preserves_subscription_and_failure_backoff(mx, mode, selected):
    await seed(mx, age=timedelta(hours=1) if mode == "fresh" else timedelta(days=7))
    async with mx.tx() as session:
        session.add(
            UserDomain(
                user_id=mx.user.id,
                domain=mx.domain,
                registrable_domain=mx.domain,
                track_email=mode != "off",
                is_muted=mode == "muted",
            )
        )
        cache = await session.get(EmailIntelCache, mx.domain)
        if mode == "failed":
            cache.fail_count, cache.last_error, cache.last_result_code = 1, "synthetic", "timeout"
            cache.last_attempt_at = mx.clock.now
        elif mode == "no_success":
            cache.last_successful_check_at = None
            cache.last_result_code = None
            cache.last_attempt_at = None
        elif mode == "future":
            cache.last_successful_check_at = mx.clock.now + timedelta(seconds=30)
    async with mx.tx() as session:
        due = await EmailIntelCacheRepository(session).get_due_for_check(
            limit=scheduler.BATCH_LIMIT
        )
        assert (mx.domain in [row.domain for row in due]) is selected


@pytest.mark.parametrize("lang", ["ru", "en"])
@pytest.mark.parametrize("outcome", ["error", "empty"])
async def test_actual_whois_distinguishes_unavailable_mx_from_successful_absence(
    mx, monkeypatch, lang, outcome
):
    await seed(mx)
    mx.state.error = outcome == "error"
    mx.state.records = []
    service = create_autospec(DomainService, instance=True)
    service.lookup_for_user.return_value = FacadeResult(
        data=WhoisData(domain=mx.domain, is_registered=True), result_origin="cache"
    )
    monkeypatch.setattr(
        whois, "DomainService", create_autospec(DomainService, return_value=service)
    )
    message = create_autospec(Message, instance=True)
    message.answer = AsyncMock(spec=Message.answer)
    message.chat = Chat(id=123, type="private")
    await whois.cmd_whois(
        message,
        CommandObject(command="whois", args=mx.domain),
        mx.user,
        lang,
        mx.queue,
        Limits(),
        mx.settings,
    )
    text = "\n".join(call.args[0] for call in message.answer.await_args_list)
    failure = t("tasks.deliver.failed.email_mx", lang, domain=mx.domain)
    assert (failure in text) is (outcome == "error")
    assert (t("commands.whois.email_no_mx", lang) in text) is (outcome == "empty")
    assert "mx-old.example.net" not in text


async def test_expired_worker_cannot_overwrite_new_snapshot_or_release_new_lease(mx, monkeypatch):
    await seed(mx)
    async with mx.tx() as session:
        session.add(
            UserDomain(
                user_id=mx.user.id,
                domain=mx.domain,
                registrable_domain=mx.domain,
                track_email=True,
                notify_email_change=True,
                is_muted=False,
            )
        )
    original = client.fetch_email_intel
    entered, finish = asyncio.Event(), asyncio.Event()

    async def delayed(domain, *, settings=None):
        result = await original(domain, settings=settings)
        entered.set()
        await finish.wait()
        return result

    monkeypatch.setattr(
        basic_task, "fetch_email_intel", create_autospec(original, side_effect=delayed)
    )
    old = asyncio.create_task(basic_task.check_email_intel(mx.ctx, mx.domain))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        key = "email_intel_check_in_progress:" + mx.domain
        await mx.queue.set(key, "replacement-token", ex=60)
        async with mx.tx() as session:
            await EmailIntelCacheRepository(session).upsert(
                mx.domain,
                mx_records=[{"host": "mx-newest.example.net", "priority": 20}],
                fetched_at=mx.clock.now,
                last_successful_check_at=mx.clock.now,
                last_attempt_at=mx.clock.now,
                last_result_code="ok",
                next_check_at=mx.clock.now + timedelta(days=1),
            )
        finish.set()
        await asyncio.wait_for(old, 5)
        assert await mx.queue.get(key) == b"replacement-token"
        async with mx.tx() as session:
            cache = await session.get(EmailIntelCache, mx.domain)
            assert cache.mx_records == [{"host": "mx-newest.example.net", "priority": 20}]
            assert cache.last_successful_check_at == mx.clock.now
        assert await mx.queue.zcard(mx.queue.default_queue_name) == 0
    finally:
        finish.set()
        if not old.done():
            old.cancel()
            with pytest.raises(asyncio.CancelledError):
                await old


async def test_concurrent_explicit_and_scheduled_checks_send_one_real_change_notice(
    mx, monkeypatch
):
    await seed(mx)
    async with mx.tx() as session:
        session.add(
            UserDomain(
                user_id=mx.user.id,
                domain=mx.domain,
                registrable_domain=mx.domain,
                track_email=True,
                notify_email_change=True,
                is_muted=False,
            )
        )
    actual = client.fetch_email_intel
    entered, finish = asyncio.Event(), asyncio.Event()

    async def delayed(domain, *, settings=None):
        result = await actual(domain, settings=settings)
        entered.set()
        await finish.wait()
        return result

    fetch = create_autospec(actual, side_effect=delayed)
    monkeypatch.setattr(basic_task, "fetch_email_intel", fetch)
    running = asyncio.create_task(basic_task.check_email_intel(mx.ctx, mx.domain))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        await basic_task.check_email_intel(mx.ctx, mx.domain)
        fetch.assert_awaited_once()
        finish.set()
        await asyncio.wait_for(running, 5)
        # A later explicit identical observation must not notify again either.
        await basic_task.check_email_intel(mx.ctx, mx.domain)
        queued = await mx.queue.zrange(mx.queue.default_queue_name, 0, -1)
        infos = [await Job(jid.decode(), mx.queue).info() for jid in queued]
        notices = [info for info in infos if info and info.function == "send_email_change_notice"]
        assert [info.args for info in notices] == [(mx.user.id, mx.domain, "mx_changed")]
        async with mx.tx() as session:
            cache = await session.get(EmailIntelCache, mx.domain)
            assert current_mx_source(cache, now=mx.clock.now) is not None
    finally:
        finish.set()
        if not running.done():
            running.cancel()
            with pytest.raises(asyncio.CancelledError):
                await running


@pytest.mark.parametrize("during_collection", ["expiry", "changed_mx"])
async def test_deep_collection_cannot_publish_obsolete_mx_source(
    mx, monkeypatch, during_collection
):
    await seed(mx, age=timedelta(hours=23, minutes=58))
    actual = deep_client.fetch_deep_email

    async def collect(domain, *, mx_hosts=None, settings=None):
        result = await actual(domain, mx_hosts=mx_hosts, settings=settings)
        if during_collection == "expiry":
            mx.clock.now += timedelta(minutes=3)
        else:
            async with mx.tx() as session:
                await EmailIntelCacheRepository(session).upsert(
                    domain, mx_records=[{"host": "mx-newest.example.net", "priority": 20}]
                )
        return result

    monkeypatch.setattr(deep_task, "fetch_deep_email", create_autospec(actual, side_effect=collect))
    result = await deep_task.check_email_deep(mx.ctx, mx.domain)
    assert result["status"] == "mx_unavailable"
    async with mx.tx() as session:
        assert await session.get(EmailDeepCache, mx.domain) is None


async def test_concurrent_manual_scheduler_and_cancellation_keep_owned_lease_and_snapshot(
    mx, monkeypatch
):
    await seed(mx)
    original = client.fetch_email_intel
    entered, finish = asyncio.Event(), asyncio.Event()

    async def delayed(domain, *, settings=None):
        entered.set()
        await finish.wait()
        return await original(domain, settings=settings)

    fetch = create_autospec(original, side_effect=delayed)
    monkeypatch.setattr(basic_task, "fetch_email_intel", fetch)
    running = asyncio.create_task(basic_task.check_email_intel(mx.ctx, mx.domain))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        # A concurrent explicit request cannot return the expired snapshot.
        assert await email_mx.ensure_fresh_mx(mx.ctx, mx.domain) is None
        fetch.assert_awaited_once()
        running.cancel()
        with pytest.raises(asyncio.CancelledError):
            await running
        assert await mx.queue.get("email_intel_check_in_progress:" + mx.domain) is None
        async with mx.tx() as session:
            cache = await session.get(EmailIntelCache, mx.domain)
            assert cache.mx_records == [{"host": "mx-old.example.net", "priority": 10}]
            assert cache.last_successful_check_at == mx.clock.now - timedelta(days=7)
    finally:
        finish.set()
        if not running.done():
            running.cancel()
            with pytest.raises(asyncio.CancelledError):
                await running
