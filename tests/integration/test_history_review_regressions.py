"""R111-03/05/06: real workers, committed SQL and actual Bot/journal transport."""

from datetime import UTC, datetime, timedelta
from unittest.mock import create_autospec

import pytest
from aiogram import Bot
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.config.limits import Limits
from src.db.models import (
    DomainChangeEvent,
    DomainChangeRecipient,
    EmailIntelCache,
    SentNotification,
    SSLCache,
    User,
    UserDomain,
)
from src.email_intel.types import DMARCRecord, EmailIntelResult
from src.ssl.types import SSLCertificate
from src.tasks import check_dns, check_email_intel, check_ssl, domain_history
from tests.integration.test_history_dns_worker import worker_fixture as dns_database
from tests.integration.test_history_observation_workers import observations as observation_database
from tests.integration.test_history_sender import Transport

worker_fixture = dns_database
observations = observation_database
pytestmark = pytest.mark.arq


async def deliver(engine, name, ctx, monkeypatch):
    monkeypatch.setattr(domain_history, "get_session", check_dns.get_session)
    transport = Transport()
    bot = Bot(token="123456:synthetic", session=transport)
    async with AsyncSession(engine) as session:
        identities = list(
            await session.scalars(
                select(DomainChangeRecipient.id)
                .join(DomainChangeEvent)
                .where(DomainChangeEvent.target_domain == name)
            )
        )
    try:
        for identity in identities:
            await domain_history.send_domain_history_notice_v1(
                {**ctx, "bot": bot, "job_id": "history:v1:" + str(identity)}, str(identity)
            )
    finally:
        await bot.session.close()
    return transport


@pytest.mark.parametrize("budget", [512, 65536])
@pytest.mark.parametrize("family", ["a", "aaaa"])
@pytest.mark.parametrize("ns_state", ["same", "changed", "unknown"])
@pytest.mark.parametrize("muted", [False, True])
@pytest.mark.parametrize("lang", ["ru", "en"])
async def test_same_ns_suppression_survives_small_snapshot_budget(
    observations, monkeypatch, budget, family, ns_state, muted, lang
):
    from src.dns_monitor import DNSRecords

    engine, name, ctx, sub, _ = observations
    ctx["limits"] = Limits(history_snapshot_max_bytes=budget)
    async with AsyncSession(engine) as session:
        await session.execute(
            update(UserDomain)
            .where(UserDomain.id == sub.id)
            .values(mute_ip_same_ns=muted, notify_dns_ns_change=False)
        )
        await session.execute(update(User).where(User.id == sub.user_id).values(language=lang))
        await session.commit()
    old_ips = (
        ["192.0.2.1"]
        if family == "a"
        else [f"2001:db8:abcd:1234:5678:1234:1234:{100+i}" for i in range(3)]
    )
    new_ips = ["192.0.2.2"] if family == "a" else ["2001:db8:dcba:1234:5678:1234:1234:100"]
    old_ns = [] if ns_state == "unknown" else ["ns1.example.com"]
    new_ns = (
        []
        if ns_state == "unknown"
        else ["ns2.example.com" if ns_state == "changed" else "ns1.example.com"]
    )
    resolver = check_dns.resolve_records  # existing autospec boundary from fixture
    resolver.return_value = DNSRecords(
        domain=name, is_reachable=True, ns_records=old_ns, **{family + "_records": old_ips}
    )
    await check_dns._check_dns_locked(name, ctx)
    resolver.return_value = DNSRecords(
        domain=name, is_reachable=True, ns_records=new_ns, **{family + "_records": new_ips}
    )
    await check_dns._check_dns_locked(name, ctx)
    transport = await deliver(engine, name, ctx, monkeypatch)
    suppressed = muted and ns_state == "same"
    assert len(transport.calls) == (0 if suppressed else 1)
    if ns_state == "same" and not muted:
        assert (
            "NS не изменились" if lang == "ru" else "Name servers are unchanged"
        ) in transport.calls[0].text
        assert "ns1.example.com" in transport.calls[0].text
    async with AsyncSession(engine) as session:
        recipient = await session.scalar(
            select(DomainChangeRecipient)
            .join(DomainChangeEvent)
            .where(
                DomainChangeRecipient.user_domain_id == sub.id,
                DomainChangeEvent.kind == family + "_changed",
            )
        )
        assert recipient.delivery_state == ("suppressed" if suppressed else "telegram_accepted")
        assert recipient.reason == ("same_ns" if suppressed else None)
        notices = list(
            await session.scalars(
                select(SentNotification).where(SentNotification.user_id == sub.user_id)
            )
        )
        assert len(notices) == (0 if suppressed else 1)


@pytest.mark.parametrize("width", [4, 1024])
async def test_dmarc_enum_is_atomic_and_small_limit_cannot_rollback_observation(
    observations, monkeypatch, width
):
    engine, name, ctx, _, queue = observations
    ctx["limits"] = Limits(history_snapshot_string_bytes=width)
    result = EmailIntelResult(domain=name, is_reachable=True, dmarc=DMARCRecord(policy="none"))
    fetch = create_autospec(check_email_intel.fetch_email_intel, return_value=result)
    monkeypatch.setattr(check_email_intel, "fetch_email_intel", fetch)
    await check_email_intel.check_email_intel(ctx, name)
    result.dmarc = DMARCRecord(policy="quarantine")
    await check_email_intel.check_email_intel(ctx, name)
    async with AsyncSession(engine) as session:
        cache = await session.get(EmailIntelCache, name)
        assert (
            cache.dmarc_policy == "quarantine"
            and cache.observation_accepted == cache.observation_issued == 2
        )
        event = await session.scalar(
            select(DomainChangeEvent).where(DomainChangeEvent.target_domain == name)
        )
        values = event.payload["new"]["values"]
        if width == 4:
            assert (
                "dmarc_policy" not in values
                and "dmarc_policy" in event.payload["new"]["unavailable"]
            )
        else:
            assert values["dmarc_policy"] == "quarantine"
    assert queue.enqueue_job.await_count == 1
    assert len((await deliver(engine, name, ctx, monkeypatch)).calls) == 1


@pytest.mark.parametrize("lang", ["ru", "en"])
@pytest.mark.parametrize("width", [4, 1024])
@pytest.mark.parametrize(
    "change,notification",
    [
        ("issuer", "ssl_issuer_change"),
        ("expiry", "ssl_not_after_change"),
        ("both", "ssl_issuer_change"),
    ],
)
async def test_ssl_journal_uses_original_diff_not_clipped_display_values(
    observations, monkeypatch, width, change, notification, lang
):
    engine, name, ctx, sub, queue = observations
    ctx["limits"] = Limits(history_snapshot_string_bytes=width)
    async with AsyncSession(engine) as session:
        await session.execute(update(User).where(User.id == sub.user_id).values(language=lang))
        await session.commit()
    expiry = datetime.now(UTC) + timedelta(days=30)
    initial = SSLCertificate(
        domain=name,
        is_reachable=True,
        has_certificate=True,
        issuer_cn="Issuer A",
        issuer_o="Issuer A",
        not_after=expiry,
    )
    fetch = create_autospec(check_ssl.fetch_certificate, return_value=initial)
    monkeypatch.setattr(check_ssl, "fetch_certificate", fetch)
    await check_ssl.check_ssl(ctx, name)
    fetch.return_value = SSLCertificate(
        domain=name,
        is_reachable=True,
        has_certificate=True,
        issuer_cn="Issuer B" if change != "expiry" else "Issuer A",
        issuer_o="Issuer B" if change != "expiry" else "Issuer A",
        not_after=expiry + timedelta(days=1) if change != "issuer" else expiry,
    )
    await check_ssl.check_ssl(ctx, name)
    assert queue.enqueue_job.await_count == 1
    transport = await deliver(engine, name, ctx, monkeypatch)
    assert len(transport.calls) == 1 and "history.field." not in transport.calls[0].text
    assert (
        "Изменённые поля сертификата" if lang == "ru" else "Changed certificate fields"
    ) in transport.calls[0].text
    async with AsyncSession(engine) as session:
        journal = list(
            await session.scalars(
                select(SentNotification).where(SentNotification.user_id == sub.user_id)
            )
        )
        assert len(journal) == 1 and journal[0].notification_type == notification
        cache = await session.get(SSLCache, name)
        assert cache.observation_accepted == cache.observation_issued == 2
        event = await session.scalar(
            select(DomainChangeEvent).where(DomainChangeEvent.target_domain == name)
        )
        assert event.kind == "certificate_changed"
        assert event.payload["context"]["values"]["changed_keys"] == (
            ["issuer", "not_after"]
            if change == "both"
            else ["issuer" if change == "issuer" else "not_after"]
        )
