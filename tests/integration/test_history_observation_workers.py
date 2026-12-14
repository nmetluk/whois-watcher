"""Actual SSL/email/WHOIS observations and privacy snapshots on committed PostgreSQL."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, create_autospec

import pytest
from aiogram import Bot
from redis.asyncio import Redis
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import DomainChangeEvent, EmailIntelCache, SSLCache, WhoisCache
from src.email_intel.types import DKIMInfo, EmailIntelResult, SPFRecord
from src.ssl.types import SSLCertificate, SSLError
from src.tasks import check_dns, check_domain, check_email_intel, check_ssl
from src.whois.types import WhoisContact, WhoisData
from tests.integration.test_history_dns_worker import worker_fixture as dns_database

worker_fixture = dns_database
pytestmark = pytest.mark.arq


@pytest.fixture
async def observations(worker_fixture, monkeypatch):
    engine, name, ctx, _, sub, queue = worker_fixture
    for module in (check_domain, check_email_intel, check_ssl):
        monkeypatch.setattr(module, "get_session", check_dns.get_session)
    redis = create_autospec(Redis, instance=True)
    redis.set = AsyncMock(spec=Redis.set, return_value=True)
    redis.eval = AsyncMock(spec=Redis.eval, return_value=1)
    redis.delete = AsyncMock(spec=Redis.delete, return_value=1)
    redis.smembers = AsyncMock(spec=Redis.smembers, return_value=set())
    ctx["sync_redis"] = redis
    ctx["bot"] = create_autospec(Bot, instance=True)
    try:
        yield engine, name, ctx, sub, queue
    finally:
        async with AsyncSession(engine) as session:
            for model in (WhoisCache, EmailIntelCache, SSLCache):
                await session.execute(delete(model).where(model.domain == name))
            await session.commit()


async def test_ssl_combines_issuer_and_expiry_retains_on_no_https(observations, monkeypatch):
    engine, name, ctx, _, queue = observations
    certificate = SSLCertificate(
        domain=name,
        is_reachable=True,
        has_certificate=True,
        not_after=datetime.now(UTC) + timedelta(days=30),
        issuer_cn="Old CA",
        issuer_o="Synthetic",
    )
    fetch = create_autospec(check_ssl.fetch_certificate, return_value=certificate)
    monkeypatch.setattr(check_ssl, "fetch_certificate", fetch)
    await check_ssl.check_ssl(ctx, name)
    assert queue.enqueue_job.await_count == 0
    next_cert = SSLCertificate(
        domain=name,
        is_reachable=True,
        has_certificate=True,
        not_after=certificate.not_after + timedelta(days=20),
        issuer_cn=" ",
        issuer_o="New CA",
    )
    fetch.return_value = next_cert
    await check_ssl.check_ssl(ctx, name)
    assert queue.enqueue_job.await_count == 1
    fetch.return_value = SSLError(
        domain=name, error_type="no_https", message="synthetic sensitive error"
    )
    await check_ssl.check_ssl(ctx, name)
    assert queue.enqueue_job.await_count == 1
    async with AsyncSession(engine) as session:
        events = list(await session.scalars(select(DomainChangeEvent)))
        assert len(events) == 1 and events[0].kind == "certificate_changed"
        assert events[0].payload["old"]["values"]["issuer_cn"] == "Old CA"
        assert events[0].payload["new"]["values"]["issuer_cn"] == " "
        row = await session.get(SSLCache, name)
        assert row.observation_accepted == 3 and row.issuer_cn == " "
        assert row.last_result_code == "no_https" and row.has_certificate
        assert row.is_reachable is True
        assert "sensitive" not in str(events[0].payload)


async def test_email_same_dkim_set_is_no_change_and_same_mode_spf_keeps_no_raw_txt(
    observations, monkeypatch
):
    engine, name, ctx, _, queue = observations
    initial = EmailIntelResult(
        domain=name,
        is_reachable=True,
        spf=SPFRecord(
            raw="v=spf1 include:private-a.example ~all", mode="softfail", is_multiple=False
        ),
        dkim=DKIMInfo(selectors=["b", "a"]),
    )
    fetch = create_autospec(check_email_intel.fetch_email_intel, return_value=initial)
    monkeypatch.setattr(check_email_intel, "fetch_email_intel", fetch)
    await check_email_intel.check_email_intel(ctx, name)
    initial.dkim = DKIMInfo(selectors=["a", "b", "b"])
    await check_email_intel.check_email_intel(ctx, name)
    assert queue.enqueue_job.await_count == 0
    initial.spf = SPFRecord(
        raw="v=spf1 include:private-b.example ~all", mode="softfail", is_multiple=False
    )
    await check_email_intel.check_email_intel(ctx, name)
    assert queue.enqueue_job.await_count == 1
    async with AsyncSession(engine) as session:
        events = list(await session.scalars(select(DomainChangeEvent)))
        assert len(events) == 1 and events[0].kind == "spf_changed"
        snapshot = events[0].payload
        assert (
            snapshot["old"]["values"]["spf_mode"]
            == snapshot["new"]["values"]["spf_mode"]
            == "softfail"
        )
        assert snapshot["old"]["values"]["spf_is_multiple"] is None
        assert snapshot["new"]["values"]["spf_is_multiple"] is False
        assert snapshot["context"]["values"]["content_changed"] is True
        assert snapshot["context"]["values"]["values_not_stored"] is True
        assert "private-a" not in str(snapshot) and "private-b" not in str(snapshot)
        row = await session.get(EmailIntelCache, name)
        assert row.spf_record == initial.spf.raw and row.observation_accepted == 3


async def test_whois_registrant_change_is_fact_without_identity_or_raw_response(
    observations, monkeypatch
):
    engine, name, ctx, _, queue = observations
    # Fixture domain is a subdomain. Match the actual registrable WHOIS target for this
    # observation without altering other API/worker routing.
    from sqlalchemy import update

    from src.db.models import UserDomain

    async with AsyncSession(engine) as session:
        await session.execute(
            update(UserDomain).where(UserDomain.domain == name).values(registrable_domain=name)
        )
        await session.commit()
    initial = WhoisData(
        domain=name,
        is_registered=True,
        registrar="Synthetic registrar",
        contacts=[WhoisContact(role="registrant", name="PRIVATE OLD", email="secret@example.com")],
        raw_data={"contacts": "PRIVATE RAW"},
    )
    fetch = create_autospec(check_domain.lookup_domain, return_value=initial)
    monkeypatch.setattr(check_domain, "lookup_domain", fetch)
    await check_domain.check_domain(ctx, name)
    assert queue.enqueue_job.await_count == 0
    initial.contacts = [
        WhoisContact(role="registrant", name="PRIVATE NEW", email="secret2@example.com")
    ]
    await check_domain.check_domain(ctx, name)
    assert queue.enqueue_job.await_count == 1
    async with AsyncSession(engine) as session:
        events = list(await session.scalars(select(DomainChangeEvent)))
        assert len(events) == 1 and events[0].kind == "registrant_changed"
        assert events[0].source_code == "whois"
        assert events[0].payload["old"]["values"] == {}
        assert events[0].payload["context"]["values"]["content_changed"] is True
        assert events[0].payload["new"]["unavailable"] == ["registrant_identity"]
        assert "PRIVATE" not in str(events[0].payload) and "secret" not in str(events[0].payload)
        row = await session.get(WhoisCache, name)
        assert row.registrant_name == "PRIVATE NEW" and row.observation_accepted == 2
