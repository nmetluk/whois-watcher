"""Real bounded pipes/files, no container/DB/network allocation."""

from __future__ import annotations

import json
import os
import struct
import threading
import time
from pathlib import Path

import pytest

from scripts.release_lib.drill_transfer import FdReader, SourcePin, discard, emit, receive
from src.services.backup_store import BackupStore
from tests.unit.test_backup_store import archive


def wire(archive_bytes: bytes) -> bytes:
    return struct.pack("!I", 32) + b"k" * 32 + struct.pack("!Q", len(archive_bytes)) + archive_bytes


def read_pipe(data: bytes, deadline: float = 2):
    read, write = os.pipe()
    os.write(write, data)
    os.close(write)
    return read, FdReader(read, time.monotonic() + deadline)


def test_received_copy_is_sealed_but_source_and_key_remain_private(tmp_path: Path) -> None:
    source_store = BackupStore(tmp_path / "source")
    manifest = archive(source_store)
    original = source_store.root / manifest.name
    spool = tmp_path / "spool"
    spool.mkdir(mode=0o700)
    read, reader = read_pipe(wire(original.read_bytes()))
    try:
        pin = receive(reader, manifest, spool)
    finally:
        os.close(read)
    assert (spool / "input.dump").read_bytes() == original.read_bytes()
    assert original.stat().st_mode & 0o777 == 0o600
    assert (spool / "oracle.key").stat().st_mode & 0o777 == 0o600
    assert (spool / "input.dump").stat().st_mode & 0o777 == 0o444
    assert SourcePin.read(json.loads((spool / "source-pin.json").read_bytes())) == pin
    discard(spool, pin)
    assert not (spool / "input.dump").exists() and not (spool / "oracle.key").exists()
    assert original.exists()


@pytest.mark.parametrize(
    "fault,code",
    [
        ("short", "drill_archive_truncated"),
        ("extra", "drill_receive_trailing"),
        ("changed", "drill_archive_hash"),
        ("key", "drill_key_length"),
    ],
)
def test_malformed_stream_cannot_become_a_pinned_source(tmp_path, fault, code):
    source_store = BackupStore(tmp_path / "source")
    manifest = archive(source_store)
    data = wire((source_store.root / manifest.name).read_bytes())
    if fault == "short":
        data = data[:-1]
    elif fault == "extra":
        data += b"extra"
    elif fault == "changed":
        data = data[:-1] + bytes([data[-1] ^ 1])
    else:
        data = struct.pack("!I", 33) + data[4:]
    spool = tmp_path / "spool"
    spool.mkdir(mode=0o700)
    read, reader = read_pipe(data)
    try:
        with pytest.raises(ValueError, match=code):
            receive(reader, manifest, spool)
    finally:
        os.close(read)
    if fault == "key":
        assert not list(spool.iterdir())
    else:
        pin = SourcePin.read(json.loads((spool / "source-pin.json").read_bytes()))
        assert (spool / "input.dump").stat().st_mode & 0o777 == 0o600
        discard(spool, pin, completed=False)
        assert not (spool / "input.dump").exists() and not (spool / "oracle.key").exists()


def test_blocked_pipe_has_deadline_without_needing_any_output() -> None:
    read, write = os.pipe()
    try:
        reader = FdReader(read, time.monotonic() + 0.03)
        with pytest.raises(ValueError, match="drill_receive_deadline"):
            reader.read(1)
    finally:
        os.close(read)
        os.close(write)


def test_cancellation_wakes_blocked_owned_reader_and_thread_really_finishes() -> None:
    read, write = os.pipe()
    stop, done = threading.Event(), threading.Event()
    failures = []

    def work():
        try:
            FdReader(read, time.monotonic() + 5, stop).read(1)
        except ValueError as error:
            failures.append(str(error))
        finally:
            done.set()

    child = threading.Thread(target=work)
    child.start()
    try:
        stop.set()
        child.join(timeout=1)
        assert done.is_set() and not child.is_alive()
        assert failures == ["drill_receive_cancelled"]
    finally:
        os.close(read)
        os.close(write)
        child.join(timeout=1)


def test_output_blocked_deadline_restores_fd_mode_and_never_reports_late_success() -> None:
    read, write = os.pipe()
    was_blocking = os.get_blocking(write)
    # No reader drains the pipe; fill its actual bounded kernel capacity first.
    os.set_blocking(write, False)
    try:
        while True:
            try:
                os.write(write, b"x" * 65536)
            except BlockingIOError:
                break
        os.set_blocking(write, was_blocking)
        with pytest.raises(ValueError, match="drill_emit_deadline"):
            emit(write, b"response", time.monotonic() + 0.03)
        assert os.get_blocking(write) == was_blocking
    finally:
        os.close(read)
        os.close(write)


def test_cancelled_blocked_emit_joins_thread_restores_fd_and_emits_no_late_frame():
    read, write = os.pipe()
    previous = os.get_blocking(write)
    os.set_blocking(write, False)
    try:
        while True:
            os.write(write, b"x" * 4096)
    except BlockingIOError:
        pass
    os.set_blocking(write, previous)
    cancelled, done = threading.Event(), threading.Event()
    errors = []

    def send():
        try:
            emit(write, b"private frame", time.monotonic() + 2, cancelled)
        except ValueError as error:
            errors.append(str(error))
        finally:
            done.set()

    child = threading.Thread(target=send)
    child.start()
    try:
        cancelled.set()
        child.join(timeout=1)
        assert done.is_set() and not child.is_alive()
        assert errors == ["drill_emit_cancelled"]
        assert os.get_blocking(write) is previous
        os.close(write)
        write = None
        remaining = bytearray()
        while chunk := os.read(read, 65536):
            remaining.extend(chunk)
        assert b"private frame" not in remaining
    finally:
        cancelled.set()
        child.join(timeout=1)
        os.close(read)
        if write is not None:
            os.close(write)
