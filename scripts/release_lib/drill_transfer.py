"""Private Linux fd transport, with one absolute receive/emit deadline.

The received spool is a copy of the source archive, not the original backup.
Only that copy is sealed0444; the original and the private key remain0600.
"""

from __future__ import annotations

import hashlib
import os
import select
import stat
import struct
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from scripts.release_lib.contracts import Record, hash_value, require
from scripts.release_lib.state import atomic
from src.services.restore_contracts import CompletedArchive


class FdReader:
    def __init__(self, fd: int, deadline: float, cancelled: threading.Event | None = None) -> None:
        require(fd >= 0 and deadline > time.monotonic(), "drill_receive_deadline")
        self.fd, self.deadline, self.cancelled = fd, deadline, cancelled

    def read(self, size: int) -> bytes:
        require(0 <= size <= 65536, "drill_receive_chunk")
        if size == 0:
            return b""
        while True:
            require(
                self.cancelled is None or not self.cancelled.is_set(), "drill_receive_cancelled"
            )
            remaining = self.deadline - time.monotonic()
            require(remaining > 0, "drill_receive_deadline")
            ready, _, _ = select.select(
                [self.fd], [], [], min(0.1, remaining) if self.cancelled else remaining
            )
            if ready:
                require(
                    self.cancelled is None or not self.cancelled.is_set(), "drill_receive_cancelled"
                )
                require(time.monotonic() < self.deadline, "drill_receive_deadline")
                return os.read(self.fd, size)
            require(self.cancelled is not None, "drill_receive_deadline")

    def exact(self, size: int) -> bytes:
        require(0 <= size <= 65536, "drill_receive_chunk")
        data = bytearray()
        while len(data) < size:
            piece = self.read(size - len(data))
            require(bool(piece), "drill_receive_truncated")
            data.extend(piece)
        return bytes(data)

    def eof(self) -> None:
        require(not self.read(1), "drill_receive_trailing")


def emit(fd: int, data: bytes, deadline: float, cancelled: threading.Event | None = None) -> None:
    require(0 < len(data) <= 65540, "drill_emit_limit")
    previous = os.get_blocking(fd)
    os.set_blocking(fd, False)
    try:
        offset = 0
        while offset < len(data):
            require(cancelled is None or not cancelled.is_set(), "drill_emit_cancelled")
            remaining = deadline - time.monotonic()
            require(remaining > 0, "drill_emit_deadline")
            _, writable, _ = select.select(
                [], [fd], [], min(0.1, remaining) if cancelled is not None else remaining
            )
            if not writable:
                continue
            require(cancelled is None or not cancelled.is_set(), "drill_emit_cancelled")
            require(time.monotonic() < deadline, "drill_emit_deadline")
            try:
                count = os.write(fd, data[offset : offset + 65536])
            except BlockingIOError:
                continue
            require(count > 0, "drill_emit_closed")
            offset += count
    finally:
        os.set_blocking(fd, previous)


@dataclass(frozen=True)
class SourcePin(Record):
    archive_device: int
    archive_inode: int
    archive_size: int
    archive_sha256: str
    key_device: int
    key_inode: int

    def validate(self) -> None:
        require(
            self.archive_device >= 0
            and self.archive_inode > 0
            and self.key_device >= 0
            and self.key_inode > 0
            and 0 < self.archive_size <= 67108864,
            "drill_pin",
        )
        hash_value(self.archive_sha256)


def receive(reader: FdReader, archive: CompletedArchive, root: Path) -> SourcePin:
    """Private frames: u32 key length32 + key, u64 archive length + bytes + EOF."""
    archive.validate()
    require(struct.unpack("!I", reader.exact(4))[0] == 32, "drill_key_length")
    key = reader.exact(32)
    require(struct.unpack("!Q", reader.exact(8))[0] == archive.size, "drill_archive_length")
    info = root.lstat()
    require(
        stat.S_ISDIR(info.st_mode)
        and not root.is_symlink()
        and info.st_uid == os.getuid()
        and info.st_mode & 0o077 == 0,
        "drill_spool_permissions",
    )
    space = os.statvfs(root)
    require(space.f_bavail * space.f_frsize >= 256 * 1024**2, "drill_spool_unavailable")
    key_fd = os.open(
        root / "oracle.key", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600
    )
    data_fd = None
    try:
        require(os.write(key_fd, key) == 32, "drill_key_write")
        os.fsync(key_fd)
        key_stat = os.fstat(key_fd)
        data_fd = os.open(
            root / "input.dump", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600
        )
        key_stat, planned = os.fstat(key_fd), os.fstat(data_fd)
        pin = SourcePin(
            planned.st_dev,
            planned.st_ino,
            archive.size,
            archive.sha256,
            key_stat.st_dev,
            key_stat.st_ino,
        )
        pin.validate()
        # Intent is not SOURCE_PINNED/data proof. It binds exact inodes so known
        # truncated/failed transfers can clean only their own incomplete copy.
        atomic(root / "source-pin.json", pin.data())
        remaining = archive.size
        value = hashlib.sha256()
        while remaining:
            chunk = reader.read(min(remaining, 65536))
            require(bool(chunk), "drill_archive_truncated")
            value.update(chunk)
            offset = 0
            while offset < len(chunk):
                count = os.write(data_fd, chunk[offset:])
                require(count > 0, "drill_spool_write")
                offset += count
            remaining -= len(chunk)
        reader.eof()  # No target effects until complete framing and transport EOF.
        require("sha256:" + value.hexdigest() == archive.sha256, "drill_archive_hash")
        os.fsync(data_fd)
        os.fchmod(data_fd, 0o444)  # Only the received spool copy, never source/key.
        os.fsync(data_fd)
        data_stat = os.fstat(data_fd)
        require(
            data_stat.st_size == archive.size and data_stat.st_nlink == 1, "drill_spool_changed"
        )
        directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        pin = SourcePin(
            data_stat.st_dev,
            data_stat.st_ino,
            data_stat.st_size,
            archive.sha256,
            key_stat.st_dev,
            key_stat.st_ino,
        )
        pin.validate()
        require(
            reader.cancelled is None or not reader.cancelled.is_set(), "drill_receive_cancelled"
        )
        require(time.monotonic() < reader.deadline, "drill_receive_deadline")
        return pin
    finally:
        os.close(key_fd)
        if data_fd is not None:
            os.close(data_fd)
        # Failure retains exact evidence for owner cleanup; never generic unlink.


def discard(root: Path, pin: SourcePin, *, completed: bool = True) -> None:
    """After actual container/child cleanup only; no name-only orphan sweep."""
    pin.validate()
    files = []
    for name, device, inode, mode, size in (
        ("input.dump", pin.archive_device, pin.archive_inode, 0o444, pin.archive_size),
        ("oracle.key", pin.key_device, pin.key_inode, 0o600, 32),
    ):
        path = root / name
        before = path.lstat()
        require(
            stat.S_ISREG(before.st_mode)
            and before.st_uid == os.getuid()
            and before.st_nlink == 1
            and (before.st_dev, before.st_ino) == (device, inode)
            and (
                stat.S_IMODE(before.st_mode) == mode
                or (
                    not completed and name == "input.dump" and stat.S_IMODE(before.st_mode) == 0o600
                )
            )
            and (
                before.st_size == size
                or (not completed and name == "input.dump" and before.st_size < size)
            ),
            "drill_spool_changed",
        )
        files.append(path)
    for path in files:
        path.unlink()
    directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
