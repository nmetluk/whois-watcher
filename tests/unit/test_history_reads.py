"""Closed read/part cursor types, absolute server windows, bound query and privacy contracts."""

import base64
import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from multidict import MultiDict

from src.config.limits import Limits
from src.db.repositories.domain_history import HistoryWindow
from src.domain_history.reads import Cursor, HistoryQuery, PartCursor, decode, encode, part_window

NOW = datetime(2026, 12, 14, 9, tzinfo=UTC)


def key(stamp=NOW):
    return Cursor(version=1, recorded_at=stamp.isoformat(), recipient_id=str(uuid4()))


def test_cursor_positive_and_strict_types_dates_identity_duplicate_keys():
    cursor = key()
    assert Cursor.model_validate(decode(encode(cursor))) == cursor
    assert cursor.key().recorded_at == NOW
    raw = cursor.model_dump(by_alias=True)
    for update in (
        {"version": True},
        {"version": "1"},
        {"extra": 1},
        {"recordedAt": "2026-12-14"},
        {"recordedAt": "2026-12-14T09:00:00"},
        {"recipientId": "1"},
        {"recipientId": str(uuid4()).upper()},
    ):
        with pytest.raises(ValueError):
            Cursor.model_validate({**raw, **update})
    for value in ("", "_" * 513, "=", "+/"):
        with pytest.raises(ValueError):
            decode(value)
    duplicated = '{"version":1,"version":1}'
    token = base64.urlsafe_b64encode(duplicated.encode()).decode().rstrip("=")
    with pytest.raises(ValueError, match="duplicate"):
        decode(token)


@pytest.mark.parametrize(
    "query",
    [
        {"limit": "0"},
        {"limit": "101"},
        {"limit": "1.0"},
        {"limit": "+1"},
        {"limit": "01"},
        {"limit": "true"},
        {"limit": "１"},
        {"offset": "0"},
        {"subsystem": "all"},
        {"cursor": ""},
        MultiDict([("limit", "1"), ("limit", "2")]),
    ],
)
def test_query_rejects_malformed_input(query):
    with pytest.raises(ValueError):
        HistoryQuery(query, Limits())


def test_active_page_cap_and_valid_filter():
    query = HistoryQuery({}, Limits(history_page_max=3))
    assert query.limit == 3
    assert HistoryQuery({"subsystem": "email", "limit": "1"}, Limits()).subsystem == "email"
    with pytest.raises(ValueError):
        HistoryQuery({"limit": "4"}, Limits(history_page_max=3))


def test_part_binding_closed_window_server_cutoff_and_cursor_bound():
    upper = key()
    older = key(NOW - timedelta(seconds=1))
    part = PartCursor(
        version=1,
        domain_id=9223372036854775807,
        subsystem="whois",
        as_of=NOW.isoformat(),
        retained_from=(NOW - timedelta(days=90)).isoformat(),
        upper=upper,
        last=older,
    )
    token = encode(part)
    assert len(token) <= 512
    parsed = PartCursor.model_validate(decode(token))
    current = HistoryWindow(NOW + timedelta(days=1), NOW - timedelta(days=89))
    assert (
        part_window(parsed, current, part.domain_id, "whois").retained_from == current.retained_from
    )
    for domain, subsystem in ((part.domain_id - 1, "whois"), (part.domain_id, "dns")):
        with pytest.raises(ValueError):
            part_window(parsed, current, domain, subsystem)
    with pytest.raises(ValueError):
        part_window(
            parsed,
            HistoryWindow(NOW - timedelta(seconds=1), NOW - timedelta(days=90)),
            part.domain_id,
            "whois",
        )
    raw = part.model_dump(by_alias=True)
    raw["asOf"] = "bad"
    with pytest.raises(ValueError):
        PartCursor.model_validate(raw)
    # No phone clock participates in any read cursor contract.
    assert json.loads(base64.urlsafe_b64decode(token + "=" * ((-len(token)) % 4)))["version"] == 1
