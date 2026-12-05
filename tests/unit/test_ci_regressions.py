"""Behavior preserved while resolving the lint/type gates for PR #61."""

from __future__ import annotations

import asyncio
from unittest.mock import patch

import dns.asyncresolver
import dns.nameserver
import pytest

from src.config.limits import Limits
from src.dns_report.client import fetch_dns_report
from src.dns_report.types import DnsReportResult
from src.email_intel.client import fetch_email_intel
from src.whois.client import lookup_direct
from src.whois.proxy_client import _parse_proxy_response
from src.whois.types import WhoisError


async def test_dns_report_accepts_nameserver_objects() -> None:
    resolver = dns.asyncresolver.Resolver(configure=False)
    resolver.nameservers = [dns.nameserver.Do53Nameserver("192.0.2.53")]
    with (
        patch("src.dns_report.client.build_resolver", autospec=True, return_value=resolver),
        patch("src.dns_report.client._resolve_type", autospec=True),
        patch("src.dns_report.client._resolve_ptr", autospec=True),
    ):
        result = await fetch_dns_report("example.com", with_axfr=False)
    assert isinstance(result, DnsReportResult)
    assert result.resolver_used == "Do53:192.0.2.53@53"


async def test_email_txt_cancellation_propagates() -> None:
    resolver = dns.asyncresolver.Resolver(configure=False)
    with (
        patch("src.email_intel.client.build_resolver", autospec=True, return_value=resolver),
        patch("src.email_intel.client._resolve_mx", autospec=True, return_value=[]),
        patch(
            "src.email_intel.client._resolve_txt", autospec=True, side_effect=asyncio.CancelledError
        ),
        patch("src.email_intel.client._resolve_dmarc", autospec=True, return_value=None),
        patch("src.email_intel.client._resolve_dkim", autospec=True, return_value={}),
        pytest.raises(asyncio.CancelledError),
    ):
        await fetch_email_intel("example.com")


@pytest.mark.parametrize("source", ["whois", "whois_ru_upstream"])
def test_proxy_upstream_failure_is_unavailable(source: str) -> None:
    result = _parse_proxy_response(
        {"source": source, "ok": True, "data": "Service unavailable, quota exceeded"},
        "example.com",
    )
    assert isinstance(result, WhoisError)
    assert result.error_type == "unavailable"


async def test_direct_upstream_failure_is_unavailable() -> None:
    with (
        patch("src.whois.client.query_rdap", autospec=True, return_value=("unsupported", None)),
        patch(
            "src.whois.client.query_whois",
            autospec=True,
            return_value="Service unavailable, quota exceeded",
        ),
    ):
        result = await lookup_direct("example.com", limits=Limits())
    assert isinstance(result, WhoisError)
    assert result.error_type == "unavailable"
