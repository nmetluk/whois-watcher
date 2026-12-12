"""Bounded pg16-rowjson-copy-v1 stream verifier (no application imports).

Hash COPY bytes, never Python-reencoded JSON or transport chunk boundaries.
Shared by the asynchronous snapshot repository and stdlib private agent.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import struct
from dataclasses import dataclass

from scripts.release_lib.contracts import Record, require

COPY_HEADER = b"PGCOPY\n\xff\r\n\x00" + bytes(8)
DOMAIN = b"ww-restore-oracle/pg16-rowjson-copy-v1\x00"
MAX_CHUNK = 65536


class OracleError(ValueError):
    """Closed stage code: never include query, row or credential bytes."""


@dataclass
class OracleBudget:
    max_bytes: int = 128 * 1024**2
    max_rows: int = 1_000_000
    max_row_bytes: int = 1024**2
    used_bytes: int = 0
    used_rows: int = 0

    def bytes(self, count: int) -> None:
        self.used_bytes += count
        if self.used_bytes > self.max_bytes:
            raise OracleError("oracle_byte_limit")

    def row(self) -> None:
        self.used_rows += 1
        if self.used_rows > self.max_rows:
            raise OracleError("oracle_row_limit")


@dataclass(frozen=True)
class TableOracle(Record):
    table: str
    rows: int
    copy_bytes: int
    hmac_sha256: str

    def validate(self) -> None:
        require(bool(re.fullmatch(r"public\.[a-z_]+", self.table)), "oracle_table")
        require(
            0 <= self.rows <= 1_000_000 and 21 <= self.copy_bytes <= 128 * 1024**2, "oracle_limits"
        )
        require(bool(re.fullmatch(r"[0-9a-f]{64}", self.hmac_sha256)), "oracle_digest")


class CopyOracle:
    def __init__(self, table: str, profile: str, key: bytes, budget: OracleBudget) -> None:
        if not re.fullmatch(r"public\.[a-z_]+", table):
            raise OracleError("oracle_table")
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", profile) or len(key) != 32:
            raise OracleError("oracle_identity")
        name = table.encode("ascii")
        self._hash = hmac.new(
            key,
            DOMAIN + struct.pack("!I", len(name)) + name + bytes.fromhex(profile[7:]),
            hashlib.sha256,
        )
        self.table, self.budget = table, budget
        self._buffer = bytearray()
        self._header = False
        self._length: int | None = None
        self._ended = False
        self._rows = self._bytes = 0

    def feed(self, raw: bytes) -> None:
        if not raw:
            return
        if len(raw) > MAX_CHUNK or self._ended:
            raise OracleError("oracle_framing")
        self.budget.bytes(len(raw))
        self._bytes += len(raw)
        self._hash.update(raw)
        self._buffer.extend(raw)
        if not self._header:
            if len(self._buffer) < len(COPY_HEADER):
                return
            if self._buffer[: len(COPY_HEADER)] != COPY_HEADER:
                raise OracleError("oracle_header")
            del self._buffer[: len(COPY_HEADER)]
            self._header = True
        while True:
            if self._length is None:
                if len(self._buffer) < 2:
                    return
                count = struct.unpack_from("!h", self._buffer)[0]
                if count == -1:
                    del self._buffer[:2]
                    if self._buffer:
                        raise OracleError("oracle_trailing")
                    self._ended = True
                    return
                if count != 1:
                    raise OracleError("oracle_fields")
                if len(self._buffer) < 6:
                    return
                length = struct.unpack_from("!i", self._buffer, 2)[0]
                if length < 0 or length > self.budget.max_row_bytes:
                    raise OracleError("oracle_field_length")
                del self._buffer[:6]
                self._length = length
            if len(self._buffer) < self._length:
                return
            try:
                self._buffer[: self._length].decode("utf-8", errors="strict")
            except UnicodeError as exc:
                raise OracleError("oracle_utf8") from exc
            del self._buffer[: self._length]
            self._length = None
            self.budget.row()
            self._rows += 1

    def finish(self) -> TableOracle:
        if not self._ended or self._buffer or self._length is not None:
            raise OracleError("oracle_incomplete")
        return TableOracle(self.table, self._rows, self._bytes, self._hash.hexdigest())
