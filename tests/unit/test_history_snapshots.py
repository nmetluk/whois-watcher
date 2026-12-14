"""Historical v1 schema, safe bounded projection and explicit missing-detail semantics."""

import json
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from src.config.limits import Limits
from src.domain_history.snapshots import Context, Values, encoded, iso, project, read_payload


def test_unicode_projection_is_bounded_explicit_and_never_mutates_input():
    value = "Я" * 800 + ".example.net"
    old = Values(ns_records=[value] * 260)
    new = Values(ns_records=[])
    result = project("dns", "ns_changed", old, new, Context(ns_unchanged=False), Limits())
    assert len(encoded(result)) <= 65536
    assert not result.old.complete and result.new.complete
    assert "ns_records" in result.old.unavailable or "ns_records" in result.old.truncated
    assert old.ns_records == [value] * 260 and new.ns_records == []
    assert result.context.values.ns_unchanged is False
    assert read_payload(json.loads(encoded(result)), "dns", "ns_changed") == result


def test_new_smaller_writer_limits_do_not_break_or_retruncate_old_v1_snapshot():
    old = Values(issuer_cn="Я" * 500, issuer_o="Issuer")
    full = project("ssl", "certificate_changed", old, Values(issuer_cn="New"), Context(), Limits())
    raw = json.loads(encoded(full))
    smaller = Limits(history_snapshot_string_bytes=8, history_snapshot_max_bytes=1024)
    clipped = project(
        "ssl", "certificate_changed", old, Values(issuer_cn="New"), Context(), smaller
    )
    assert clipped.old.values.issuer_cn == "Я" * 4
    assert not clipped.old.complete
    restored = read_payload(raw, "ssl", "certificate_changed")
    assert restored.old.values.issuer_cn == "Я" * 500 and restored.old.complete
    assert encoded(restored) == encoded(full)


def test_none_false_empty_and_whitespace_are_preserved():
    result = project(
        "ssl",
        "certificate_changed",
        Values(issuer_cn=" ", not_after=None),
        Values(issuer_cn="", is_reachable=False),
        Context(),
        Limits(),
    )
    assert result.old.values.issuer_cn == " " and result.old.values.not_after is None
    assert result.new.values.issuer_cn == "" and result.new.values.is_reachable is False
    assert result.old.complete and result.new.complete
    assert iso(datetime(2026, 12, 14, tzinfo=UTC)) == "2026-12-14T00:00:00+00:00"


def test_privacy_summaries_and_unavailable_old_spf_are_explicit():
    result = project(
        "email",
        "spf_changed",
        Values(spf_mode="fail", spf_is_multiple=None),
        Values(spf_mode="fail", spf_is_multiple=False),
        Context(content_changed=True, values_not_stored=True),
        Limits(),
        hidden=("spf_content",),
    )
    assert not result.old.complete and not result.new.complete
    assert result.context.values.content_changed is True
    assert result.old.values.spf_is_multiple is None
    assert result.new.values.spf_is_multiple is False
    with pytest.raises(ValidationError):
        Values.model_validate({"registrant_email": "synthetic-private@example.net"})
    bad = json.loads(encoded(result))
    bad["old"]["values"]["raw_data"] = {"secret": "synthetic-never-stored"}
    with pytest.raises(ValidationError):
        read_payload(bad, "email", "spf_changed")


def test_stored_versions_and_scope_are_strict_and_tiny_budget_is_not_fake_success():
    result = project(
        "dns",
        "a_changed",
        Values(a_records=[]),
        Values(a_records=["192.0.2.1"]),
        Context(),
        Limits(),
    )
    raw = json.loads(encoded(result))
    raw["schemaVersion"] = True
    with pytest.raises(ValidationError):
        read_payload(raw, "dns", "a_changed")
    with pytest.raises(ValueError, match="scope"):
        read_payload(json.loads(encoded(result)), "whois", "ns")
    with pytest.raises(ValueError, match="budget"):
        project(
            "dns",
            "a_changed",
            Values(a_records=[]),
            Values(a_records=[]),
            Context(),
            # Defensive direct call with an intentionally unvalidated config;
            # normal configuration now rejects this before workers start.
            Limits().model_copy(update={"history_snapshot_max_bytes": 1}),
        )
    with pytest.raises(ValueError, match="naive"):
        iso(datetime(2026, 12, 14))


@pytest.mark.parametrize("stored", [None, []])
def test_actual_cache_projection_preserves_null_arrays_separately_from_observed_empty(stored):
    from src.db.models import DNSCache, EmailIntelCache, WhoisCache
    from src.dns_monitor import DNSRecords, compute_dns_diff
    from src.domain_history.dns import drafts as dns_drafts
    from src.domain_history.email import drafts as email_drafts
    from src.domain_history.whois import drafts as whois_drafts
    from src.email_intel.diff import EmailIntelDiff
    from src.email_intel.types import DKIMInfo, EmailIntelResult, MXRecord
    from src.whois.diff import WhoisDiff
    from src.whois.types import WhoisData

    now = datetime(2026, 12, 14, tzinfo=UTC)
    name = "example.com"
    dns = DNSCache(
        domain=name,
        last_checked_at=now,
        last_successful_check_at=now,
        a_records=stored,
        aaaa_records=stored,
        ns_records=stored,
        asn_set=stored,
    )
    new_dns = DNSRecords(
        domain=name,
        is_reachable=True,
        a_records=["192.0.2.1"],
        aaaa_records=["2001:db8::1"],
        ns_records=["ns.example.com"],
    )
    changes = dns_drafts(dns, new_dns, [], compute_dns_diff(dns, new_dns, []), [], [], Limits())
    by_kind = {item.kind: item.payload for item in changes}
    for kind, field in (
        ("a_changed", "a_records"),
        ("aaaa_changed", "aaaa_records"),
        ("ns_changed", "ns_records"),
    ):
        assert getattr(by_kind[kind].old.values, field) == stored
        assert getattr(by_kind[kind].new.values, field)
        assert by_kind[kind].context.values.old_ns == stored
    assert by_kind["a_changed"].old.values.asn_set == stored

    whois = WhoisCache(
        domain=name, last_successful_fetch_at=now, name_servers=stored, status=stored
    )
    changes = whois_drafts(
        whois,
        WhoisData(domain=name, is_registered=True, name_servers=["ns.example.com"], status=["ok"]),
        WhoisDiff(name_servers_changed=True, status_changed=True),
        Limits(),
    )
    assert changes[0].payload.old.values.name_servers == stored
    assert changes[1].payload.old.values.status == stored

    email = EmailIntelCache(
        domain=name, last_successful_check_at=now, mx_records=stored, dkim_selectors=stored
    )
    changes = email_drafts(
        email,
        EmailIntelResult(
            domain=name,
            is_reachable=True,
            mx_records=[MXRecord(host="mail.example.com", priority=10)],
            dkim=DKIMInfo(selectors=["mail"]),
        ),
        EmailIntelDiff(mx_changed=True, dkim_changed=True),
        Limits(),
    )
    assert changes[0].payload.old.values.mx_records == stored
    assert changes[1].payload.old.values.dkim_selectors == stored


@pytest.mark.parametrize(
    "subsystem,kind,field,value",
    [
        ("dns", "a_changed", "resolution_state", "resolved"),
        ("email", "spf_changed", "spf_mode", "temperror"),
        ("email", "dmarc_changed", "dmarc_policy", "quarantine"),
        ("email", "dmarc_changed", "dmarc_subpolicy", "reject"),
    ],
)
def test_closed_values_are_omitted_atomically_not_clipped_into_invalid_enums(
    subsystem, kind, field, value
):
    result = project(
        subsystem,
        kind,
        Values(),
        Values.model_validate({field: value}),
        Context(),
        Limits(history_snapshot_string_bytes=1),
    )
    assert field not in result.new.values.model_fields_set
    assert field in result.new.unavailable and not result.new.complete
    assert not result.new.truncated
    assert read_payload(json.loads(encoded(result)), subsystem, kind) == result


def test_fixed_ssl_change_identity_is_not_display_text_or_an_observed_array():
    result = project(
        "ssl",
        "certificate_changed",
        Values(issuer_cn="Issuer A"),
        Values(issuer_cn="Issuer B"),
        Context(changed_keys=["issuer", "not_after"]),
        Limits(history_snapshot_string_bytes=1, history_snapshot_array_items=1),
    )
    assert result.context.values.changed_keys == ["issuer", "not_after"]
    assert (
        result.context.complete
        and result.old.values.issuer_cn == result.new.values.issuer_cn == "I"
    )
    for value in ([], ["issuer", "issuer"], ["other"]):
        with pytest.raises(ValidationError):
            Context.model_validate({"changed_keys": value})


@pytest.mark.parametrize("size", [1, 287, 395, 511])
def test_configuration_rejects_budgets_below_supported_v1_structure(size):
    with pytest.raises(ValidationError):
        Limits(history_snapshot_max_bytes=size)


def test_minimum_configured_budget_represents_spf_privacy_and_ssl_control_envelopes():
    limits = Limits(
        history_snapshot_max_bytes=512,
        history_snapshot_string_bytes=1,
        history_snapshot_array_items=1,
    )
    spf = project(
        "email",
        "spf_changed",
        Values(spf_mode="softfail", spf_is_multiple=None),
        Values(spf_mode="softfail", spf_is_multiple=False),
        Context(content_changed=True, values_not_stored=True),
        limits,
        hidden=("spf_content",),
    )
    assert len(encoded(spf)) <= 512 and spf.context.values.content_changed is True
    assert spf.context.values.values_not_stored is True and not spf.old.complete
    assert read_payload(json.loads(encoded(spf)), "email", "spf_changed") == spf
