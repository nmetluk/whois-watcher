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
            Limits(history_snapshot_max_bytes=1),
        )
    with pytest.raises(ValueError, match="naive"):
        iso(datetime(2026, 12, 14))
