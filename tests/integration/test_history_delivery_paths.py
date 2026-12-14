"""Four actual writers → selected legacy/v1 handler → SQL and real Bot transport."""

from datetime import UTC, datetime, timedelta
from unittest.mock import create_autospec

import pytest
from aiogram import Bot
from sqlalchemy import delete, select

from src.config.settings import Settings
from src.db.models import DNSCache, DomainChangeEvent, EmailIntelCache, SSLCache
from src.dns_monitor import DNSRecords
from src.email_intel.types import EmailIntelResult, SPFRecord
from src.ssl.types import SSLCertificate
from src.tasks import (
    check_dns,
    check_domain,
    check_email_intel,
    check_ssl,
    domain_history,
    notify_changes,
    notify_dns_changes,
    notify_email_changes,
    notify_ssl_changes,
)
from src.whois.types import WhoisData
from tests.integration.test_history_receipts import history_fixture as history_database
from tests.integration.test_history_receipts import receipt_case as receipt_database
from tests.integration.test_history_sender import Transport

history_fixture = history_database
receipt_case = receipt_database
pytestmark = pytest.mark.arq


@pytest.mark.parametrize("subsystem", ["whois", "dns", "ssl", "email"])
@pytest.mark.parametrize("enabled", [False, True])
@pytest.mark.parametrize("language", ["ru", "en"])
async def test_flag_preserves_ordinary_delivery_without_dual_send(
    receipt_case, monkeypatch, subsystem, enabled, language
):
    from sqlalchemy import update

    from src.db.models import User, UserDomain

    tx, name, _, ctx = receipt_case
    async with tx() as session:
        owner = await session.scalar(select(UserDomain.user_id).where(UserDomain.domain == name))
        await session.execute(update(User).where(User.id == owner).values(language=language))
    for module in (
        check_domain,
        check_dns,
        check_ssl,
        check_email_intel,
        domain_history,
        notify_changes,
        notify_dns_changes,
        notify_email_changes,
        notify_ssl_changes,
    ):
        monkeypatch.setattr(module, "get_session", tx)
    transport = Transport()
    bot = Bot(token="123456:synthetic", session=transport)
    ctx.update(settings=Settings(domain_history_enabled=enabled), bot=bot)
    queue = ctx["redis"]
    expires = datetime.now(UTC) + timedelta(days=30)
    cases = {
        "whois": (
            check_domain,
            check_domain.check_domain,
            "lookup_domain",
            WhoisData(domain=name, is_registered=True, registrar="A"),
            WhoisData(domain=name, is_registered=True, registrar="B"),
            notify_changes.send_change_notice,
        ),
        "dns": (
            check_dns,
            check_dns.check_dns,
            "resolve_records",
            DNSRecords(
                domain=name,
                is_reachable=True,
                a_records=["192.0.2.1"],
                ns_records=["ns.example.com"],
            ),
            DNSRecords(
                domain=name,
                is_reachable=True,
                a_records=["192.0.2.2"],
                ns_records=["ns.example.com"],
            ),
            notify_dns_changes.send_dns_change_notice,
        ),
        "ssl": (
            check_ssl,
            check_ssl.check_ssl,
            "fetch_certificate",
            SSLCertificate(
                domain=name,
                is_reachable=True,
                has_certificate=True,
                issuer_cn="A",
                not_after=expires,
            ),
            SSLCertificate(
                domain=name,
                is_reachable=True,
                has_certificate=True,
                issuer_cn="B",
                not_after=expires,
            ),
            notify_ssl_changes.send_ssl_change_notice,
        ),
        "email": (
            check_email_intel,
            check_email_intel.check_email_intel,
            "fetch_email_intel",
            EmailIntelResult(
                domain=name,
                is_reachable=True,
                spf=SPFRecord(raw="v=spf1 ~all", mode="softfail", is_multiple=False),
            ),
            EmailIntelResult(
                domain=name,
                is_reachable=True,
                spf=SPFRecord(raw="v=spf1 -all", mode="fail", is_multiple=False),
            ),
            notify_email_changes.send_email_change_notice,
        ),
    }
    module, invoke, method, first, second, legacy = cases[subsystem]
    fetch = create_autospec(getattr(module, method), return_value=first)
    monkeypatch.setattr(module, method, fetch)
    try:
        await invoke(ctx, name)
        queue.enqueue_job.assert_not_awaited()
        fetch.return_value = second
        await invoke(ctx, name)
        assert queue.enqueue_job.await_count == 1
        call = queue.enqueue_job.await_args
        assert call.args[0] == ("send_domain_history_notice_v1" if enabled else legacy.__name__)
        if enabled:
            ctx["job_id"] = call.kwargs["_job_id"]
            await domain_history.send_domain_history_notice_v1(ctx, *call.args[1:])
            await domain_history.send_domain_history_notice_v1(ctx, *call.args[1:])
        else:
            await legacy(ctx, *call.args[1:], **call.kwargs)
        assert len(transport.calls) == 1
        from src.locales import t

        assert transport.calls[0].reply_markup.inline_keyboard[0][0].text == t(
            "notifications.change.button_open", language
        )
        async with tx() as session:
            events = list(
                await session.scalars(
                    select(DomainChangeEvent).where(DomainChangeEvent.target_domain == name)
                )
            )
            assert len(events) == int(enabled)
        await invoke(ctx, name)
        assert queue.enqueue_job.await_count == 1
    finally:
        async with tx() as session:
            for model in (DNSCache, SSLCache, EmailIntelCache):
                await session.execute(delete(model).where(model.domain == name))
        await bot.session.close()
