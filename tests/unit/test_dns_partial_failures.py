"""Partial failures must not become confirmed empty records."""

from unittest.mock import AsyncMock, create_autospec, patch

import dns.asyncresolver
import dns.exception
import dns.resolver
import pytest

from src.dns_monitor import DNSError, DNSRecords, resolve_records
from src.email_intel.client import fetch_email_intel
from src.email_intel.types import EmailIntelError, EmailIntelResult


@pytest.mark.parametrize("record_type", ["A", "AAAA", "NS", "MX"])
@pytest.mark.parametrize(
    "failure", [dns.exception.Timeout, dns.resolver.NoNameservers, dns.exception.DNSException]
)
async def test_partial_dns_snapshot_is_rejected(monkeypatch, record_type, failure):
    monkeypatch.setenv("DNS_RESOLVERS", '["1.1.1.1"]')
    from src.config.settings import get_settings

    get_settings.cache_clear()
    resolver = create_autospec(dns.asyncresolver.Resolver, instance=True)
    answer = create_autospec(dns.resolver.Answer, instance=True)
    answer.rrset = ["192.0.2.1"]
    answer.__iter__.return_value = iter(["192.0.2.1"])

    async def resolve(domain, kind, **kwargs):
        if kind == record_type:
            raise failure()
        return answer

    resolver.resolve = AsyncMock(spec=dns.asyncresolver.Resolver.resolve, side_effect=resolve)
    try:
        with patch(
            "src.dns_monitor.client.dns.asyncresolver.Resolver",
            autospec=True,
            return_value=resolver,
        ):
            result = await resolve_records("example.com")
        assert isinstance(result, DNSError)
    finally:
        get_settings.cache_clear()


async def test_partial_first_resolver_falls_back_to_complete_snapshot(monkeypatch):
    from src.config.settings import get_settings

    monkeypatch.setenv("DNS_RESOLVERS", '["1.1.1.1", "8.8.8.8"]')
    get_settings.cache_clear()
    first = create_autospec(dns.asyncresolver.Resolver, instance=True)
    second = create_autospec(dns.asyncresolver.Resolver, instance=True)
    first.resolve.side_effect = dns.exception.Timeout()
    second.resolve.side_effect = dns.resolver.NoAnswer()
    try:
        with patch(
            "src.dns_monitor.client.dns.asyncresolver.Resolver",
            autospec=True,
            side_effect=[first, second],
        ):
            result = await resolve_records("example.com")
        assert isinstance(result, DNSRecords)
        assert result.resolver_used == "8.8.8.8"
    finally:
        get_settings.cache_clear()


@pytest.mark.parametrize("kind", ["TXT", "DMARC", "DKIM"])
@pytest.mark.parametrize("failure", [dns.exception.Timeout, dns.resolver.NoNameservers])
async def test_email_partial_failure_is_not_a_successful_empty_snapshot(kind, failure):
    resolver = create_autospec(dns.asyncresolver.Resolver, instance=True)

    async def resolve(domain, record_type, **kwargs):
        matches = (
            (kind == "TXT" and domain == "example.com" and record_type == "TXT")
            or (kind == "DMARC" and domain.startswith("_dmarc."))
            or (kind == "DKIM" and "._domainkey." in domain)
        )
        if matches:
            raise failure()
        raise dns.resolver.NoAnswer()

    resolver.resolve = AsyncMock(spec=dns.asyncresolver.Resolver.resolve, side_effect=resolve)
    with patch("src.email_intel.client.build_resolver", autospec=True, return_value=resolver):
        result = await fetch_email_intel("example.com")
    assert isinstance(result, EmailIntelError)
    assert result.error_type == "dns_unreachable"


async def test_confirmed_absence_still_produces_valid_email_snapshot():
    resolver = create_autospec(dns.asyncresolver.Resolver, instance=True)
    resolver.resolve.side_effect = dns.resolver.NoAnswer()
    with patch("src.email_intel.client.build_resolver", autospec=True, return_value=resolver):
        result = await fetch_email_intel("example.com")
    assert isinstance(result, EmailIntelResult)
    assert result.spf is None
    assert result.dmarc is None
    assert result.dkim is not None
    assert result.dkim.selectors == []


async def test_one_failed_dkim_selector_invalidates_other_successful_selectors():
    from src.email_intel.client import _resolve_dkim
    from src.email_intel.parser import DKIM_SELECTORS

    resolver = create_autospec(dns.asyncresolver.Resolver, instance=True)
    with patch(
        "src.email_intel.client._resolve_dkim_selector",
        autospec=True,
        side_effect=[dns.exception.Timeout()] + ["v=DKIM1; p=abc"] * (len(DKIM_SELECTORS) - 1),
    ):
        result = await _resolve_dkim(resolver, "example.com")
    assert isinstance(result, dns.exception.Timeout)


async def test_repeated_email_failure_does_not_repeat_unreachable_notice(monkeypatch):
    from contextlib import asynccontextmanager

    from sqlalchemy.ext.asyncio import AsyncSession

    from src.db.models import EmailIntelCache
    from src.db.repositories import EmailIntelCacheRepository
    from src.tasks import check_email_intel as module
    from src.tasks.check_email_intel import _handle_failure
    from tests.observation_helpers import patch_observations

    patch_observations(monkeypatch, module, "EmailIntelCacheRepository")
    token = await module.ObservationRepository(None).reserve("email", "example.com")
    repo = create_autospec(EmailIntelCacheRepository, instance=True)
    repo.get.return_value = EmailIntelCache(
        domain="example.com",
        is_reachable=True,
        fail_count=1,
        mx_records=[],
        spf_record=None,
        dmarc_policy=None,
        dkim_selectors=[],
    )

    @asynccontextmanager
    async def session():
        yield AsyncMock(spec=AsyncSession)

    with (
        patch("src.tasks.check_email_intel.get_session", session),
        patch(
            "src.tasks.check_email_intel.EmailIntelCacheRepository",
            autospec=True,
            return_value=repo,
        ),
        patch("src.tasks.check_email_intel._enqueue_change_notices", autospec=True) as enqueue,
    ):
        await _handle_failure(
            "example.com",
            EmailIntelError(domain="example.com", error_type="dns_unreachable", message="timeout"),
            {},
            token=token,
        )
    repo.update_fail.assert_awaited_once()
    repo.upsert.assert_not_awaited()
    enqueue.assert_not_awaited()
