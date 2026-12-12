"""Strict streaming outer TAR framing. No extraction and no unbounded metadata reads."""

from __future__ import annotations

import hashlib
import tarfile
from collections.abc import Callable
from dataclasses import dataclass
from typing import BinaryIO

from scripts.release_lib.contracts import MAX_JSON, relative, require

CAP = 16 * 1024**3


class Stream:
    def __init__(self, source: BinaryIO, cap: int = CAP) -> None:
        self.source, self.cap = source, cap
        self.total = 0
        self.hash = hashlib.sha256()

    def read(self, size: int) -> bytes:
        require(size >= 0, "archive_unbounded_read")
        value = self.source.read(min(size, max(0, self.cap - self.total) + 1))
        self.total += len(value)
        require(self.total <= self.cap, "archive_cap")
        self.hash.update(value)
        return value

    def exact(self, size: int) -> bytes:
        require(0 <= size <= MAX_JSON, "archive_metadata_cap")
        chunks = bytearray()
        while len(chunks) < size:
            part = self.read(min(1024 * 1024, size - len(chunks)))
            require(bool(part), "archive_truncated")
            chunks.extend(part)
        return bytes(chunks)


@dataclass(frozen=True)
class Entry:
    name: str
    size: int
    offset: int
    sha256: str


def scan(
    source: BinaryIO, *, cap: int = CAP, visitor: Callable[[str, int], bool] | None = None
) -> tuple[dict[str, Entry], dict[str, bytes], str, int]:
    stream = Stream(source, cap)
    files: dict[str, Entry] = {}
    captured: dict[str, bytes] = {}
    seen: set[str] = set()
    for _ in range(8192):
        raw = stream.exact(512)
        if raw == bytes(512):
            require(stream.exact(512) == bytes(512), "archive_eof")
            padding = 0
            while chunk := stream.read(1024):
                padding += len(chunk)
                require(padding <= 10240 and not any(chunk), "archive_trailing")
            require(stream.total % 512 == 0, "archive_padding")
            return files, captured, "sha256:" + stream.hash.hexdigest(), stream.total
        try:
            header = tarfile.TarInfo.frombuf(raw, "utf-8", "strict")
        except (tarfile.HeaderError, UnicodeError) as exc:
            raise ValueError("archive_header") from exc
        name = relative(header.name.rstrip("/"))
        require(name.casefold() not in seen, "archive_duplicate")
        seen.add(name.casefold())
        require(header.type in (tarfile.REGTYPE, tarfile.AREGTYPE, tarfile.DIRTYPE), "archive_type")
        require(
            0 <= header.size <= cap and (not header.isdir() or header.size == 0), "archive_member"
        )
        if header.isdir():
            continue
        keep = visitor(name, header.size) if visitor else False
        require(not keep or header.size <= MAX_JSON, "archive_metadata_cap")
        value = hashlib.sha256()
        output = bytearray()
        remaining = header.size
        offset = stream.total
        while remaining:
            data = stream.read(min(remaining, 1024 * 1024))
            require(bool(data), "archive_truncated")
            value.update(data)
            if keep:
                output.extend(data)
            remaining -= len(data)
        padding = stream.exact((-header.size) % 512)
        require(not any(padding), "archive_member_padding")
        files[name] = Entry(name, header.size, offset, "sha256:" + value.hexdigest())
        if keep:
            captured[name] = bytes(output)
    raise ValueError("archive_member_cap")
