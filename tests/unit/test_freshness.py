"""Actual ORM retained-result semantics and real localized formatter, no I/O."""

from datetime import UTC, datetime, timedelta

import pytest

from src.db.models import DNSCache, EmailIntelCache, SSLCache, UserDomain, WhoisCache
from src.services.freshness import freshness, observation
from src.services.freshness_format import format_freshness_block

NOW = datetime(2026, 12, 11, 12, tzinfo=UTC)
GOOD = NOW - timedelta(hours=2)
MODELS = {"whois": WhoisCache, "dns": DNSCache, "ssl": SSLCache, "email_intel": EmailIntelCache}


def row(kind, *, code=None, success=GOOD, attempt=GOOD, error=None, count=0):
    fields = {
        "domain": "example.com",
        "last_result_code": code,
        "next_check_at": NOW + timedelta(hours=1),
        "last_error": error,
        "fail_count": count,
    }
    if kind == "whois":
        fields.update(last_successful_fetch_at=success, fetched_at=attempt)
    elif kind == "email_intel":
        fields.update(
            last_successful_check_at=success,
            fetched_at=success,
            last_attempt_at=attempt if code else None,
            mx_records=[] if success is not None else None,
        )
    else:
        fields.update(last_successful_check_at=success, last_checked_at=attempt)
    return MODELS[kind](**fields)


@pytest.mark.parametrize("kind", MODELS)
@pytest.mark.parametrize("code", [None, "ok"])
def test_clean_legacy_and_v1_success_read_only_and_due(kind, code):
    cache = row(kind, code=code)
    result = observation(cache, kind, "example.com", now=NOW)
    assert result.state == "available" and result.last_attempt_at == GOOD
    assert cache.last_result_code == code  # Never backfill even read-only inference.
    cache.next_check_at = NOW
    assert observation(cache, kind, "example.com", now=NOW).state == "stale"


@pytest.mark.parametrize("kind", MODELS)
@pytest.mark.parametrize("code", [None, "ok"])
@pytest.mark.parametrize(
    "bad", ["failure", "different_attempt", "future", "naive", "success_without_attempt"]
)
def test_contradictions_are_never_healthy_and_keep_only_valid_recorded_dates(kind, code, bad):
    cache = row(kind, code=code)
    if bad == "failure":
        cache.last_error = "PRIVATE SQL/token/contact"
        cache.fail_count = 1
    success = {"future": NOW + timedelta(hours=1), "naive": GOOD.replace(tzinfo=None)}.get(
        bad, GOOD
    )
    attempt = {
        "success_without_attempt": None,
        "different_attempt": GOOD + timedelta(minutes=1),
    }.get(bad, GOOD)
    if kind == "whois":
        cache.last_successful_fetch_at = success
        cache.fetched_at = attempt
    else:
        cache.last_successful_check_at = success
        if kind == "email_intel":
            cache.last_attempt_at = attempt if code else None
            cache.fetched_at = attempt
        else:
            cache.last_checked_at = attempt
    result = observation(cache, kind, "example.com", now=NOW)
    assert result.state == "unknown"
    assert (result.error is not None) == (bad == "failure")
    assert "PRIVATE" not in result.model_dump_json()


@pytest.mark.parametrize("kind", MODELS)
def test_never_bootstrap_and_diagnostic_legacy_unknown(kind):
    cache = row(kind, success=None, attempt=None)
    result = observation(cache, kind, "example.com", now=NOW, pending=kind == "whois")
    assert result.state == "never" and result.next_check_at is not None
    assert result.last_success_at is None and result.last_attempt_at is None
    if kind == "whois":
        cache.name_servers = ["ns.example.com"]
    elif kind == "dns":
        cache.resolver_used = "synthetic resolver"
    elif kind == "ssl":
        cache.issuer_cn = "Sparse legacy issuer"
    else:
        cache.dmarc_subpolicy = "reject"
    sparse = observation(cache, kind, "example.com", now=NOW)
    assert sparse.state == "unknown" and sparse.error is None
    cache.last_error = "private provider error"
    cache.fail_count = 1
    result = observation(cache, kind, "example.com", now=NOW)
    assert result.state == "unknown" and result.error.code == "unknown_error"


@pytest.mark.parametrize(
    "kind,code,state,error",
    [
        ("whois", "timeout", "stale", "timeout"),
        ("dns", "partial", "partial", "partial"),
        ("email_intel", "partial", "partial", "partial"),
        ("ssl", "no_https", "negative", None),
        ("ssl", "connection_timeout", "stale", "timeout"),
    ],
)
def test_last_good_retained_and_negative_is_not_network_failure(kind, code, state, error):
    cache = row(kind, code=code, attempt=NOW, error="private", count=1)
    result = observation(cache, kind, "example.com", now=NOW)
    assert (
        result.state == state and result.last_success_at == GOOD and result.last_attempt_at == NOW
    )
    assert (result.error.code if result.error else None) == error


def test_legacy_email_failed_attempt_unknown_and_targets_flags_timezone():
    email = row("email_intel", error="failure", count=1)
    assert observation(email, "email_intel", "example.com", now=NOW).last_attempt_at is None
    ud = UserDomain(
        domain="child.example.com",
        registrable_domain="example.com",
        track_dns=True,
        track_ssl=False,
        track_email=True,
        is_muted=False,
    )
    value = freshness(
        ud, row("whois", code="ok"), None, None, email, now=NOW, timezone="bad/zone", pending=True
    )
    assert value.display_timezone == "UTC" and value.whois.target == "example.com"
    assert value.whois.work == "pending" and value.ssl.schedule == "disabled"
    assert value.email.target == value.dns.target == "child.example.com"
    assert value.email.error.code == "unknown_error"
    assert value.as_of == NOW
    assert value.model_dump(mode="json", by_alias=True)["asOf"] == NOW.isoformat().replace(
        "+00:00", "Z"
    )


@pytest.mark.parametrize(
    "lang,expected", [("ru", "Свежесть сохранённых данных"), ("en", "Stored data freshness")]
)
def test_real_formatter_privacy_parent_idn_partial_negative_and_dst(lang, expected):
    dns = row(
        "dns",
        code="partial",
        attempt=NOW,
        error="SQL secret personal@example.test 192.0.2.1",
        count=1,
    )
    ssl = row("ssl", code="no_https", attempt=NOW, error="PRIVATE", count=1)
    out = format_freshness_block(
        row("whois", code="ok"),
        dns,
        ssl,
        None,
        original="child.xn--e1afmkfd.xn--p1ai",
        parent="xn--e1afmkfd.xn--p1ai",
        lang=lang,
        timezone="Europe/Berlin",
        now=NOW,
        origin="live",
    )
    assert expected in out and "пример.рф" in out and "child.пример.рф" in out
    assert "+0100" in out and "Europe/Berlin" in out
    assert all(value not in out for value in ("PRIVATE", "SQL", "192.0.2.1", "personal@"))
    from src.utils.timezone import format_in_user_tz

    assert (
        format_in_user_tz(
            datetime(2026, 10, 25, 0, 30, tzinfo=UTC), "Europe/Berlin", fmt="%H:%M %z"
        )
        == "02:30 +0200"
    )
    assert (
        format_in_user_tz(
            datetime(2026, 10, 25, 1, 30, tzinfo=UTC), "Europe/Berlin", fmt="%H:%M %z"
        )
        == "02:30 +0100"
    )


@pytest.mark.parametrize("branch", ["cache", "live", "stale_cache"])
async def test_actual_facade_origin_does_not_stamp_cache(branch):
    from unittest.mock import create_autospec

    from arq import ArqRedis
    from pytest import MonkeyPatch

    from src.config.limits import Limits
    from src.db.repositories import WhoisCacheRepository
    from src.services import whois_facade
    from src.whois.types import WhoisData, WhoisError

    repo = create_autospec(WhoisCacheRepository, instance=True)
    cached = WhoisCache(
        domain="example.com",
        expires_at=NOW + timedelta(days=30),
        fetched_at=datetime.now(UTC) - timedelta(minutes=1),
    )
    repo.get.return_value = None if branch == "live" else cached
    outcome = (
        WhoisError(domain="example.com", error_type="timeout", message="private")
        if branch == "stale_cache"
        else WhoisData(domain="example.com", is_registered=True, source="whois")
    )
    with MonkeyPatch.context() as patch:
        lookup = create_autospec(whois_facade.lookup_domain, return_value=outcome)
        patch.setattr(whois_facade, "lookup_domain", lookup)
        value = await whois_facade.WhoisFacade(
            repo, create_autospec(ArqRedis, instance=True), Limits()
        ).get_or_fetch("example.com", force_refresh=branch == "stale_cache")
    assert value.result_origin == branch
    repo.upsert.assert_not_awaited()
    if branch == "cache":
        lookup.assert_not_awaited()
    else:
        lookup.assert_awaited_once()
