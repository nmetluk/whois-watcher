"""A 10-minute report cannot extend the lifetime of its original MX observation."""

from datetime import UTC, datetime, timedelta

import pytest

from src.db.models import EmailDeepCache, EmailIntelCache
from src.email_intel.freshness import MX_SOURCE_KEY
from src.email_intel.mx_source import current_mx_source, deep_report_is_fresh

NOW = datetime(2026, 12, 20, 12, tzinfo=UTC)


def basic(observed):
    return EmailIntelCache(
        domain="example.net",
        is_reachable=True,
        fail_count=0,
        last_error=None,
        fetched_at=observed,
        last_successful_check_at=observed,
        mx_records=[{"host": "mx-a.example.net", "priority": 10}],
    )


def report(intel, built=NOW):
    origin = current_mx_source(intel, now=built)
    assert origin is not None
    return EmailDeepCache(
        domain=intel.domain,
        fetched_at=built,
        next_check_at=built + timedelta(minutes=10),
        fail_count=0,
        last_error=None,
        is_reachable=True,
        dane={
            "host_tlsa": {"mx-a.example.net": True},
            MX_SOURCE_KEY: origin.model_dump(mode="json"),
        },
    )


def test_original_mx_expires_inside_deep_ten_minute_window():
    cache = basic(NOW - timedelta(hours=23, minutes=58))
    deep = report(cache)
    assert deep_report_is_fresh(deep, cache, now=NOW)
    assert not deep_report_is_fresh(deep, cache, now=NOW + timedelta(minutes=3))


def test_new_basic_confirmation_of_same_set_does_not_extend_original_report_source():
    cache = basic(NOW - timedelta(hours=23, minutes=58))
    deep = report(cache)
    later = NOW + timedelta(minutes=3)
    cache.last_successful_check_at = cache.fetched_at = later
    assert current_mx_source(cache, now=later) is not None
    assert not deep_report_is_fresh(deep, cache, now=later)


def test_changed_mx_or_priority_invalidates_otherwise_fresh_report():
    cache = basic(NOW)
    deep = report(cache)
    assert deep_report_is_fresh(deep, cache, now=NOW)
    cache.mx_records = [{"host": "mx-b.example.net", "priority": 15}]
    assert not deep_report_is_fresh(deep, cache, now=NOW)
    cache.mx_records = [{"host": "mx-a.example.net", "priority": 15}]
    assert not deep_report_is_fresh(deep, cache, now=NOW)


def test_legacy_missing_provenance_and_own_ttl_do_not_fake_freshness():
    cache = basic(NOW)
    deep = report(cache)
    assert not deep_report_is_fresh(deep, cache, now=NOW + timedelta(minutes=10))
    deep.dane = {"host_tlsa": {"mx-old.example.net": True}}
    assert not deep_report_is_fresh(deep, cache, now=NOW)


def test_attempt_or_unrelated_success_time_does_not_refresh_used_records():
    cache = basic(NOW - timedelta(days=7))
    cache.last_attempt_at = NOW
    cache.next_check_at = NOW + timedelta(days=7)
    assert current_mx_source(cache, now=NOW) is None
    cache.last_successful_check_at = NOW
    assert current_mx_source(cache, now=NOW) is None


def test_successful_empty_records_are_distinct_from_unknown_records():
    cache = basic(NOW)
    cache.mx_records = []
    assert current_mx_source(cache, now=NOW).records == ()
    cache.mx_records = None
    assert current_mx_source(cache, now=NOW) is None


@pytest.mark.parametrize("bad", [None, {}, {"version": True}, {"version": 2}])
def test_invalid_origin_rebuilds_without_accepting_legacy_dane_as_current(bad):
    cache = basic(NOW)
    deep = report(cache)
    deep.dane = {MX_SOURCE_KEY: bad}
    assert not deep_report_is_fresh(deep, cache, now=NOW)


@pytest.mark.parametrize("lang", ["ru", "en"])
def test_metadata_without_dane_result_does_not_invent_negative_tlsa(lang):
    from src.locales import t
    from src.services.formatters import format_email_deep

    deep = report(basic(NOW))
    deep.dane = {MX_SOURCE_KEY: deep.dane[MX_SOURCE_KEY]}
    assert t("deep_email.section_dane", lang) not in format_email_deep(deep, lang=lang)


def test_read_only_freshness_does_not_trust_legacy_weekly_schedule():
    from src.services.freshness import observation

    cache = basic(NOW - timedelta(days=2))
    cache.last_result_code = "ok"
    cache.last_attempt_at = cache.last_successful_check_at
    cache.next_check_at = NOW + timedelta(days=5)
    cache.fail_count, cache.last_error = 0, None
    result = observation(cache, "email_intel", cache.domain, now=NOW, enabled=True)
    assert result.state == "stale"
    assert result.last_success_at == cache.last_successful_check_at
    assert result.next_check_at == cache.next_check_at


@pytest.mark.parametrize("problem", ["missing_mx", "unrelated_success", "latest_failure"])
def test_unknown_or_failed_snapshot_is_not_promoted_by_a_recent_success_timestamp(problem):
    from src.services.freshness import observation

    cache = basic(NOW)
    cache.last_result_code, cache.last_attempt_at = "ok", NOW
    cache.next_check_at = NOW + timedelta(days=7)
    cache.fail_count, cache.last_error = 0, None
    if problem == "missing_mx":
        cache.mx_records = None
    elif problem == "unrelated_success":
        cache.fetched_at = NOW - timedelta(days=2)
    else:
        cache.last_result_code = "timeout"
        cache.fail_count = 1
        cache.last_error = "synthetic private resolver diagnostic"
    assert current_mx_source(cache, now=NOW) is None
    state = observation(cache, "email_intel", cache.domain, now=NOW).state
    assert state == ("stale" if problem == "latest_failure" else "unknown")


def test_origin_requires_an_explicit_supported_version():
    cache = basic(NOW)
    deep = report(cache)
    del deep.dane[MX_SOURCE_KEY]["version"]
    assert not deep_report_is_fresh(deep, cache, now=NOW)
