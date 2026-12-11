"""Closed private codec and actual-lock ownership, with independent positives."""

import copy
import os
import struct
import time

import pytest

from src import release_ipc as ipc
from src.services.release_diagnostics import Marker


def identity(role="worker"):
    nonce, release = "b" * 32, "sha256:" + "d" * 64
    marker = Marker(
        role=role,
        pid=os.getpid(),
        start="boot:7",
        nonce=nonce,
        source="a" * 40,
        payload="sha256:" + "c" * 64,
        release=release,
        health_key=None if role == "bot" else f"ww:release:{release}:{role}:{nonce}",
    )
    return ipc.Identity.read(marker.model_dump())


def snapshot(who):
    return {
        "ready": True,
        **who.data(),
        "schema": "20261211_freshness",
        "profile": "ww-intents1-freshness1",
        "ttl": None if who.role == "bot" else 5000,
    }


def request(who=None):
    return ipc.Request(
        "e" * 32, time.monotonic_ns() + 5_000_000_000, 5000, who if who is not None else identity()
    )


@pytest.mark.parametrize("role", ["bot", "worker", "scheduler"])
def test_real_marker_codec_snapshot_and_original_wire_roundtrip(role):
    who = identity(role)
    query = request(who)
    assert ipc.Request.read(ipc.decode(ipc.frame(query.data())[4:]), time.monotonic_ns()) == query
    for status, packet in (
        (0, snapshot(who)),
        (1, {"ready": False, "stage": "busy"}),
        (1, {"ready": False, "stage": "managed_probe"}),
        (2, {"ready": False, "stage": "managed_probe"}),
    ):
        value = ipc.reply(query, status, packet)
        wire = ipc.frame(value)
        assert ipc.length(wire[:4]) == len(wire) - 4
        assert ipc.read_reply(ipc.decode(wire[4:]), query) == (status, packet)


@pytest.mark.parametrize(
    "field,value",
    [
        ("version", True),
        ("version", 2),
        ("method", "dump"),
        ("requestId", "E" * 32),
        ("deadline_ns", True),
        ("deadline_ns", 0),
        ("budget_ms", True),
        ("budget_ms", 10001),
        ("budget_ms", 0),
        ("extra", 1),
    ],
)
def test_request_strict_fields_have_independent_valid_control(field, value):
    query = request()
    assert ipc.Request.read(query.data(), time.monotonic_ns()) == query
    bad = query.data()
    bad[field] = value
    with pytest.raises((ValueError, TimeoutError)):
        ipc.Request.read(bad, time.monotonic_ns())


def test_expired_future_and_incoherent_budget_rejected_without_phase_reset():
    now = time.monotonic_ns()
    for deadline, budget in (
        (now - 1, 1000),
        (now + ipc.WINDOW_NS + 1, 10000),
        (now + 5_000_000_000, 1),
    ):
        bad = request().data()
        bad.update(deadline_ns=deadline, budget_ms=budget)
        with pytest.raises((ValueError, TimeoutError)):
            ipc.Request.read(bad, now)


@pytest.mark.parametrize(
    "change",
    ["id", "status", "extra", "version", "nonce", "ready", "starting", "fatal_busy", "pid_bool"],
)
def test_reply_identity_status_and_original_body_guards(change):
    query = request()
    good = ipc.reply(query, 0, snapshot(query.identity))
    assert ipc.read_reply(good, query)[0] == 0
    bad = copy.deepcopy(good)
    if change == "id":
        bad["requestId"] = "f" * 32
    elif change == "status":
        bad["status"] = True
    elif change == "extra":
        bad["extra"] = 1
    elif change == "version":
        bad["version"] = True
    elif change in ("nonce", "pid_bool", "ready"):
        bad["body"][{"nonce": "nonce", "pid_bool": "pid", "ready": "ready"}[change]] = {
            "nonce": "f" * 32,
            "pid_bool": True,
            "ready": False,
        }[change]
        if change == "nonce":
            bad["body"]["health_key"] = (
                f"ww:release:{query.identity.release}:worker:" + "f" * 32
            )  # Still a coherent snapshot; specifically the captured identity differs.
    else:
        bad["status"] = 1 if change == "starting" else 2
        bad["body"] = {"ready": False, "stage": "starting" if change == "starting" else "busy"}
    with pytest.raises(ValueError):
        ipc.read_reply(bad, query)


@pytest.mark.parametrize(
    "raw",
    [
        b"{}{}",
        b'{"version":1,"version":1}',
        b'{"x":NaN}',
        b'{"x":1.0}',
        b"[1]",
        b"x" * 4097,
        ('{"x":' * 13 + "null" + "}" * 13).encode(),
    ],
)
def test_bounded_json_duplicates_depth_types_and_trailing(raw):
    assert ipc.decode(b'{"version":1}') == {"version": 1}
    with pytest.raises((ValueError, RecursionError)):
        ipc.decode(raw)


@pytest.mark.parametrize("size", [0, 4097, 2**32 - 1])
def test_invalid_prefix_does_not_allocate_unbounded_payload(size):
    assert ipc.length(struct.pack("!I", 4096)) == 4096
    with pytest.raises(ValueError):
        ipc.length(struct.pack("!I", size))


def test_context_real_lock_handoff_and_replaced_inode_are_fail_closed(tmp_path):
    tmp_path.chmod(0o700)
    first, second = ipc.Context(tmp_path), ipc.Context(tmp_path)
    try:
        assert first.acquire()
        assert not second.acquire()
        assert not os.get_inheritable(first.lock)
        first.release()
        third = ipc.Context(tmp_path)
        try:
            assert third.acquire()
            lock = tmp_path / ".probe.lock"
            lock.rename(tmp_path / "retired")
            lock.write_text("replacement")
            lock.chmod(0o600)
            with pytest.raises(ValueError):
                third.check()
        finally:
            third.close()
    finally:
        first.close()
        second.close()


@pytest.mark.parametrize("broken", ["symlink", "hardlink", "public", "parent"])
def test_no_adopt_chmod_or_follow_for_unsafe_context(tmp_path, broken):
    root = tmp_path / "own"
    root.mkdir(mode=0o700)
    foreign = tmp_path / "foreign"
    foreign.write_text("unchanged")
    foreign.chmod(0o600)
    path = root / ".probe.lock"
    if broken == "symlink":
        path.symlink_to(foreign)
    elif broken == "hardlink":
        os.link(foreign, path)
    elif broken == "public":
        path.write_text("bad")
        path.chmod(0o644)
    else:
        root.chmod(0o755)
    context = None
    try:
        with pytest.raises((ValueError, OSError)):
            context = ipc.Context(root)
            context.acquire()
    finally:
        if context is not None:
            context.close()
    assert foreign.read_text() == "unchanged"
    assert foreign.stat().st_mode & 0o777 == 0o600
