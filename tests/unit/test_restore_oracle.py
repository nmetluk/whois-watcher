"""Actual binary framing/HMAC controls, independent of production SQL/DB."""

from __future__ import annotations

import hashlib
import hmac
import struct

import pytest

from src.services.restore_oracle import (
    COPY_HEADER,
    DOMAIN,
    CopyOracle,
    OracleBudget,
    OracleError,
)

PROFILE = "sha256:" + "a" * 64
KEY = b"k" * 32


def stream(*rows: bytes) -> bytes:
    return COPY_HEADER + b"".join(struct.pack("!hi", 1, len(r)) + r for r in rows) + b"\xff\xff"


@pytest.mark.parametrize("chunk", [1, 2, 5, 19, 65536])
def test_copy_oracle_hashes_exact_bytes_not_chunks(chunk: int) -> None:
    raw = stream(b'{"a":null,"b":""}', '{"a":"пример\\n\\u0000","b":[null,1]}'.encode())
    oracle = CopyOracle("public.users", PROFILE, KEY, OracleBudget())
    for i in range(0, len(raw), chunk):
        oracle.feed(raw[i : i + chunk])
    result = oracle.finish()
    table = b"public.users"
    expected = hmac.new(
        KEY,
        DOMAIN + struct.pack("!I", len(table)) + table + bytes.fromhex(PROFILE[7:]) + raw,
        hashlib.sha256,
    ).hexdigest()
    assert (result.rows, result.copy_bytes, result.hmac_sha256) == (2, len(raw), expected)


def test_empty_table_is_explicit_and_domain_separated() -> None:
    values = []
    for table in ("public.users", "public.wishlist"):
        oracle = CopyOracle(table, PROFILE, KEY, OracleBudget())
        oracle.feed(stream())
        result = oracle.finish()
        assert result.rows == 0 and result.copy_bytes == 21
        values.append(result.hmac_sha256)
    assert values[0] != values[1]


@pytest.mark.parametrize(
    "raw,code",
    [
        (b"X" + stream()[1:], "oracle_header"),
        (COPY_HEADER + struct.pack("!hi", 2, 0), "oracle_fields"),
        (COPY_HEADER + struct.pack("!hi", 1, -1), "oracle_field_length"),
        (stream(b"\xff"), "oracle_utf8"),
        (stream() + b"x", "oracle_trailing"),
        (stream(b"a")[:-1], "oracle_incomplete"),
    ],
)
def test_malformed_copy_fails_with_closed_code(raw: bytes, code: str) -> None:
    oracle = CopyOracle("public.users", PROFILE, KEY, OracleBudget())
    with pytest.raises(OracleError, match="^" + code + "$"):
        oracle.feed(raw)
        oracle.finish()


def test_caps_are_shared_between_tables_and_include_framing() -> None:
    budget = OracleBudget(max_bytes=43)
    a = CopyOracle("public.users", PROFILE, KEY, budget)
    a.feed(stream())
    a.finish()
    b = CopyOracle("public.wishlist", PROFILE, KEY, budget)
    with pytest.raises(OracleError, match="oracle_byte_limit"):
        b.feed(stream(b"x"))
    with pytest.raises(OracleError, match="oracle_field_length"):
        CopyOracle("public.users", PROFILE, KEY, OracleBudget(max_row_bytes=1)).feed(stream(b"xx"))
    with pytest.raises(OracleError, match="oracle_row_limit"):
        CopyOracle("public.users", PROFILE, KEY, OracleBudget(max_rows=1)).feed(stream(b"x", b"y"))
