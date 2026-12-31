"""Shipping listener/client, fresh producer body, real sockets/locks and actual joins."""

import asyncio
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from unittest.mock import create_autospec

import pytest

from scripts.release_lib.probe_observation import PREFIX, Boundary, emit, read
from src import release_ipc as ipc
from src import release_probe
from src.config.settings import Settings
from src.services import release_probe as probe
from src.services import release_probe_server as resident
from src.services.release_diagnostics import Marker
from src.services.release_probe_work import to_thread
from tests.release_helpers import bundle


async def until(predicate):
    async with asyncio.timeout(5):
        while not predicate():
            await asyncio.sleep(0.01)


@asynccontextmanager
async def live_listener(tmp_path, monkeypatch):
    artifact = bundle(tmp_path)
    with tempfile.TemporaryDirectory(prefix="wwipc-", dir="/tmp") as name:
        root = Path(name)
        root.chmod(0o700)
        nonce = "b" * 32
        role = "worker"
        release = artifact.manifest.release
        marker = Marker(
            role=role,
            pid=os.getpid(),
            start=ipc.process_start(os.getpid()) if sys.platform == "linux" else "boot:7",
            nonce=nonce,
            source=artifact.manifest.payload.source,
            payload=artifact.manifest.payload.identity,
            release=release,
            health_key=f"ww:release:{release}:{role}:{nonce}",
        )
        (root / "ready.json").write_text(marker.model_dump_json())
        (root / "ready.json").chmod(0o600)
        who = ipc.Identity.read(marker.model_dump())
        settings = Settings(
            _env_file=None,
            ww_release_manifest=artifact.root / "manifest.json",
            ww_release_dir=root,
            ww_release_role=role,
            ww_release_id=release,
        )
        packet = {
            "ready": True,
            **who.data(),
            "schema": artifact.manifest.payload.schema_head,
            "profile": "ww-intents1-freshness1",
            "ttl": 5000,
        }
        observer = create_autospec(probe._inspect, return_value=packet)
        monkeypatch.setattr(probe, "_inspect", observer)
        if sys.platform != "linux":
            # Linux credential/POLLHUP boundaries are doubled locally: macOS
            # reports HUP even on the required write-half-close. Linux CI uses
            # actual checks; this is not Linux peer/death proof on Mac.
            check = create_autospec(ipc.peer, return_value=None)
            monkeypatch.setattr(ipc, "peer", check)
            monkeypatch.setattr(resident, "peer", check)
            monkeypatch.setattr(
                resident.Handler,
                "disconnected",
                create_autospec(resident.Handler.disconnected, return_value=False),
            )
        server = resident.ProbeServer(root, who, settings)
        await server.bind()
        info = (root / "ready.json").stat()
        server.expect_publication((info.st_dev, info.st_ino))
        try:
            yield server, settings, packet, observer
        finally:
            await server.stop()


@pytest.fixture
async def listener(tmp_path, monkeypatch):
    async with live_listener(tmp_path, monkeypatch) as running:
        yield running


async def client(server, seconds=4):
    def invoke():
        context = ipc.Context(server.path)
        try:
            return ipc.inspect_client(
                context, server.identity, time.monotonic_ns() + int(seconds * 1_000_000_000)
            )
        finally:
            context.close()

    return await asyncio.to_thread(invoke)


async def exchange(server, data, *, trailing=b""):
    reader, writer = await asyncio.open_unix_connection(str(server.path / ipc.SOCKET_NAME))
    try:
        writer.write(data + trailing)
        await writer.drain()
        writer.write_eof()
        header = await asyncio.wait_for(reader.read(4), 3)
        if not header:
            return None
        assert len(header) == 4
        packet = ipc.decode(await reader.readexactly(ipc.length(header)))
        assert await reader.read(1) == b""
        return packet
    finally:
        writer.close()
        with suppress(ConnectionResetError, BrokenPipeError):
            await writer.wait_closed()


async def test_real_listener_client_uses_fresh_producer_and_closed_echo(listener):
    server, settings, packet, observer = listener
    assert await client(server) == (0, packet)
    observer.assert_awaited_once_with(settings)
    second = {**packet, "ttl": 1234}
    observer.return_value = second
    assert await client(server) == (0, second)
    assert observer.await_count == 2  # No healthy/schema/heartbeat result cache.
    await until(lambda: not server.handlers)


@pytest.mark.parametrize("fatal", [True, False])
async def test_resident_negative_observation_does_not_change_reply_or_classification(
    listener, capsys, fatal
):
    from scripts.release_lib.probe_observation import read

    server, settings, _, observer = listener
    observer.side_effect = (
        ValueError("schema") if fatal else ConnectionRefusedError("private-sentinel")
    )
    assert await client(server) == (2 if fatal else 1, {"ready": False, "stage": "managed_probe"})
    observer.assert_awaited_once_with(settings)
    await until(lambda: not server.handlers)
    stderr = capsys.readouterr().err
    records = read(stderr.encode())
    assert records[0]["origin"] == "resident" and records[0]["boundary"] == "work"
    assert records[0]["status"] == (2 if fatal else 1)
    assert records[0]["reason"] == ("schema" if fatal else "unclassified")
    assert "private-sentinel" not in stderr


@pytest.mark.parametrize("entry", ["inspect.sock", "ready.json"])
async def test_replaced_path_is_not_adopted_even_with_valid_matching_identity(listener, entry):
    server, _, packet, observer = listener
    assert await client(server) == (0, packet)
    await until(lambda: not server.handlers)
    observer.reset_mock()
    path = server.path / entry
    saved = server.path / (entry + ".saved")
    path.rename(saved)
    replacement = None
    try:
        if entry == "ready.json":
            path.write_bytes(saved.read_bytes())  # Valid SAME body, different captured inode.
            path.chmod(0o600)
        else:
            import socket

            replacement = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            replacement.bind(str(path))
            path.chmod(0o600)
            replacement.listen(1)
        with pytest.raises((ValueError, TimeoutError, ConnectionError)):
            await client(server, seconds=0.1)
        observer.assert_not_awaited()
    finally:
        if replacement is not None:
            replacement.close()
        path.unlink()
        saved.rename(path)  # Only this test's exact entries; not shipping recovery/adoption.
    await until(lambda: not server.handlers)
    assert await client(server) == (0, packet)


async def test_cancelled_stop_await_retains_authoritative_fd_until_actual_thread_join(listener):
    server, _, packet, observer = listener
    entered, release = threading.Event(), threading.Event()

    def thread():
        entered.set()
        release.wait(5)

    async def delayed(settings=None):
        await to_thread(thread)
        return packet

    observer.side_effect = delayed
    caller = asyncio.create_task(client(server))
    stop = None
    try:
        await until(entered.is_set)
        stop = asyncio.create_task(server.stop())
        await until(lambda: server.cleanup is not None)
        stop.cancel()
        with pytest.raises(asyncio.CancelledError):
            await stop
        assert server.handlers and not server.cleanup.done()
        context = ipc.Context(server.path)
        try:
            assert not context.acquire()
        finally:
            context.close()
        release.set()
        await server.stop()  # Join the SAME owned cleanup; never force unlock/recreate.
        assert not server.handlers
        assert not (server.path / ipc.SOCKET_NAME).exists()
    finally:
        release.set()
        with suppress(Exception):
            await caller


async def test_cancelled_thread_future_is_not_actual_thread_completion(listener):
    server, _, packet, observer = listener
    entered, release, finished = threading.Event(), threading.Event(), threading.Event()

    def thread():
        entered.set()
        try:
            release.wait(5)
        finally:
            finished.set()

    async def delayed(settings=None):
        await to_thread(thread)
        return packet

    observer.side_effect = delayed
    caller = asyncio.create_task(client(server, seconds=0.2))
    try:
        await until(entered.is_set)
        handler = next(h for h in server.handlers if h.work is not None)
        ticket = handler.work.threads[0]
        ticket.task.cancel()  # A cancelled asyncio future says NOTHING about its running thread.
        await until(ticket.task.done)
        with pytest.raises((TimeoutError, ValueError)):
            await caller
        await asyncio.sleep(0.05)  # Let finalizer attempt its actual join.
        assert not finished.is_set()
        context = ipc.Context(server.path)
        try:
            assert not context.acquire()
        finally:
            context.close()
        assert handler in server.handlers
        release.set()
        await until(lambda: not server.handlers)
        assert finished.is_set()
        observer.side_effect = None
        assert await client(server) == (0, packet)
    finally:
        release.set()
        with suppress(Exception):
            await caller


async def test_live_full_lock_replacement_cannot_admit_a_second_inode_full(listener):
    server, _, packet, observer = listener
    entered, release = asyncio.Event(), asyncio.Event()

    async def delayed(settings=None):
        entered.set()
        await release.wait()
        return packet

    observer.side_effect = delayed
    first = asyncio.create_task(client(server))
    path = server.path / ".probe.lock"
    saved = server.path / ".probe.lock.saved"
    replaced = False
    try:
        await asyncio.wait_for(entered.wait(), 2)
        path.rename(saved)
        replaced = True
        path.write_bytes(b"")
        path.chmod(0o600)  # Valid private regular file, but NOT the captured lock inode.
        with pytest.raises((ValueError, TimeoutError, ConnectionError)):
            await client(server, seconds=1)
        assert observer.await_count == 1  # Cannot start a second FULL on the replacement.
    finally:
        if replaced:
            path.unlink()
            saved.rename(path)  # Explicitly restore this test's exact original file.
        release.set()
        with suppress(Exception):
            await first
    await until(lambda: not server.handlers)
    observer.side_effect = None
    assert await client(server) == (0, packet)


@pytest.mark.parametrize(
    "bad",
    [
        "extra",
        "requestId",
        "bool",
        "expired",
        "future",
        "identity",
        "trailing",
        "length",
        "method",
        "duplicate",
        "no_marker",
    ],
)
async def test_malformed_or_unpublished_request_never_starts_full(listener, bad):
    server, _, _, observer = listener
    query = ipc.Request("c" * 32, time.monotonic_ns() + 2_000_000_000, 2000, server.identity).data()
    trailing = b""
    if bad == "extra":
        query["extra"] = 1
    elif bad == "requestId":
        query["requestId"] = "bad"
    elif bad == "bool":
        query["deadline_ns"] = True
    elif bad == "expired":
        query["deadline_ns"] = 1
    elif bad == "future":
        query["deadline_ns"] = time.monotonic_ns() + 11_000_000_000
    elif bad == "identity":
        query["identity"] = {
            **server.identity.data(),
            "nonce": "e" * 32,
            "health_key": f"ww:release:{server.identity.release}:worker:" + "e" * 32,
        }
    elif bad == "method":
        query["method"] = "invalidate-freshness"
    elif bad == "trailing":
        trailing = b"extra"
    elif bad == "no_marker":
        (server.path / "ready.json").unlink()
    if bad == "length":
        raw = b"\x00\x00\x10\x01"
    elif bad == "duplicate":
        data = b'{"version":1,"version":1}'
        raw = len(data).to_bytes(4, "big") + data
    else:
        raw = ipc.frame(query)
    result = await exchange(server, raw, trailing=trailing)
    assert result is None or result["status"] == 2
    observer.assert_not_awaited()
    await until(lambda: not server.handlers)


async def test_slot_admission_precedes_task_creation_and_overflow_is_not_busy(listener):
    server, _, _, observer = listener
    connections = []
    try:
        for _ in range(2):
            reader, writer = await asyncio.open_unix_connection(str(server.path / ipc.SOCKET_NAME))
            connections.append((reader, writer))
            writer.write(b"\0")  # Keep admitted slot in incomplete framing.
            await writer.drain()
        await until(lambda: len(server.handlers) == 2)
        owned_tasks = {h.task for h in server.handlers} | {h.cleanup for h in server.handlers}
        assert len(owned_tasks) == 4
        reader, writer = await asyncio.open_unix_connection(str(server.path / ipc.SOCKET_NAME))
        connections.append((reader, writer))
        assert await asyncio.wait_for(reader.read(1), 2) == b""
        assert len(server.handlers) == 2
        assert owned_tasks == {h.task for h in server.handlers} | {
            h.cleanup for h in server.handlers
        }
        observer.assert_not_awaited()
    finally:
        for _, writer in connections:
            writer.close()
        for _, writer in connections:
            with suppress(ConnectionResetError, BrokenPipeError):
                await writer.wait_closed()
    await until(lambda: not server.handlers)


async def test_actual_thread_and_async_cleanup_keep_fd_after_client_deadline(listener):
    server, _, packet, observer = listener
    entered, release, finished = threading.Event(), threading.Event(), threading.Event()
    cleanup_started, cleanup_release = asyncio.Event(), asyncio.Event()

    def thread():
        entered.set()
        try:
            release.wait(5)
        finally:
            finished.set()

    async def delayed(settings=None):
        try:
            await to_thread(thread)
        finally:
            cleanup_started.set()
            await cleanup_release.wait()
        return packet

    observer.side_effect = delayed
    attempt = asyncio.create_task(client(server, seconds=0.5))
    try:
        await until(entered.is_set)
        with pytest.raises((TimeoutError, ValueError)):
            await attempt
        await asyncio.wait_for(cleanup_started.wait(), 2)
        context = ipc.Context(server.path)
        try:
            assert not context.acquire()
        finally:
            context.close()
        assert server.handlers and not finished.is_set()
        release.set()
        await until(finished.is_set)
        context = ipc.Context(server.path)
        try:
            assert not context.acquire()  # Coroutine cleanup still live.
        finally:
            context.close()
        cleanup_release.set()
        await until(lambda: not server.handlers)
        observer.side_effect = None
        assert await client(server) == (0, packet)
    finally:
        release.set()
        cleanup_release.set()
        with suppress(Exception):
            await attempt


async def test_stopping_owner_waits_actual_cleanup_and_does_not_dispose_borrowed_engine(listener):
    server, _, packet, observer = listener
    entered, release, finished = threading.Event(), threading.Event(), threading.Event()

    def thread():
        entered.set()
        try:
            release.wait(5)
        finally:
            finished.set()

    async def operation(settings=None):
        await to_thread(thread)
        return packet

    observer.side_effect = operation
    caller = asyncio.create_task(client(server))
    stopping = None
    try:
        await until(entered.is_set)
        stopping = asyncio.create_task(server.stop())
        await asyncio.sleep(0.05)
        assert not stopping.done() and not finished.is_set()
        context = ipc.Context(server.path)
        try:
            assert not context.acquire()
        finally:
            context.close()
        release.set()
        await stopping
        assert finished.is_set() and not server.handlers
        assert not (server.path / ipc.SOCKET_NAME).exists()
    finally:
        release.set()
        if stopping is not None:
            await stopping
        with suppress(Exception):
            await caller


async def test_request_eof_is_required_before_any_full_observation(listener):
    server, _, packet, observer = listener
    reader, writer = await asyncio.open_unix_connection(str(server.path / ipc.SOCKET_NAME))
    query = ipc.Request("e" * 32, time.monotonic_ns() + 3_000_000_000, 3000, server.identity)
    writer.write(ipc.frame(query.data()))
    await writer.drain()
    await until(lambda: len(server.handlers) == 1)
    observer.assert_not_awaited()
    writer.write_eof()
    result = ipc.decode(await reader.readexactly(ipc.length(await reader.readexactly(4))))
    assert ipc.read_reply(result, query) == (0, packet)
    assert await reader.read(1) == b""
    writer.close()
    await writer.wait_closed()


CLIENT_PROGRAM = """
import importlib.abc,runpy,sys
from pathlib import Path
flag=Path(sys.argv[1])
class Block(importlib.abc.MetaPathFinder):
    def find_spec(self,name,path=None,target=None):
        if name.split('.')[0] in {'asyncio','ssl','_ssl','aiohttp','redis','sqlalchemy','pydantic','pydantic_settings'} or name=='src.services.release_probe':
            flag.write_text(name)
            raise AssertionError('cold runtime import in resident client: '+name)
sys.meta_path.insert(0,Block())
sys.argv=['release_probe']
runpy.run_module('src.release_probe',run_name='__main__')
"""


def client_environment(server, settings):
    env = {
        k: v
        for k, v in os.environ.items()
        if k in ("PATH", "HOME", "SYSTEMROOT", "LANG", "LC_ALL", "RUNNER_TRACKING_ID")
    }
    env.update(
        WW_RELEASE_DIR=str(server.path),
        WW_RELEASE_MANIFEST=str(settings.ww_release_manifest),
        WW_RELEASE_ROLE=server.identity.role,
        WW_RELEASE_ID=server.identity.release,
    )
    return env


async def cli(server, settings, flag):
    return await asyncio.to_thread(
        subprocess.run,
        [sys.executable, "-c", CLIENT_PROGRAM, str(flag)],
        env=client_environment(server, settings),
        capture_output=True,
        text=True,
        timeout=12,
    )


@pytest.mark.skipif(sys.platform != "linux", reason="actual SO_PEERCRED/proc/CLI proof on Linux")
async def test_first_fresh_full_cli_is_stdlib_only_with_real_kernel_peer(listener, tmp_path):
    server, settings, packet, observer = listener
    flag = tmp_path / "forbidden"
    result = await cli(server, settings, flag)
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert json.loads(result.stdout) == packet
    assert not flag.exists()
    observer.assert_awaited_once_with(settings)


@pytest.mark.skipif(sys.platform != "linux", reason="real Linux client death/peer/fd ownership")
async def test_dead_cli_does_not_release_server_fd_or_start_another_full(listener, tmp_path):
    server, settings, packet, observer = listener
    entered, release, finished = threading.Event(), threading.Event(), threading.Event()

    def thread():
        entered.set()
        try:
            release.wait(5)
        finally:
            finished.set()

    async def delayed(active=None):
        await to_thread(thread)
        return packet

    observer.side_effect = delayed
    flag = tmp_path / "forbidden"
    process = await asyncio.to_thread(
        subprocess.Popen,
        [sys.executable, "-c", CLIENT_PROGRAM, str(flag)],
        env=client_environment(server, settings),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        await until(entered.is_set)
        process.terminate()  # Exact owned un-reaped child, never a guessed/reused PID.
        await asyncio.to_thread(process.wait, 5)
        await until(lambda: any(h.work is not None and h.work.task.done() for h in server.handlers))
        assert not finished.is_set()
        context = ipc.Context(server.path)
        try:
            assert not context.acquire()
        finally:
            context.close()
        busy = await cli(server, settings, flag)
        assert busy.returncode == 1 and json.loads(busy.stdout) == {"ready": False, "stage": "busy"}
        assert observer.await_count == 1
        release.set()
        await until(lambda: not server.handlers)
        observer.side_effect = None
        positive = await cli(server, settings, flag)
        assert positive.returncode == 0 and json.loads(positive.stdout) == packet
        assert not flag.exists()
        assert process.stdout.read() == ""  # No late positive to the dead client.
    finally:
        release.set()
        if process.poll() is None:
            process.kill()
            await asyncio.to_thread(process.wait, 5)
        process.stdout.close()
        process.stderr.close()


def cli_observation(boundary: Boundary) -> dict[str, object]:
    return {
        "version": 1,
        "origin": "cli",
        "boundary": boundary,
        "status": 2,
        "kind": "FileNotFoundError",
        "reason": "unclassified",
    }


ADMISSION_EOF = {
    "version": 1,
    "origin": "resident",
    "boundary": "admission",
    "status": 2,
    "kind": "other",
    "reason": "unclassified",
}


def assert_disappearance_output(capsys, private_paths, expected):
    capture = capsys.readouterr()
    # Use fixed failures so neither pytest assertion rewriting nor --showlocals
    # can publish untrusted output or the private path.
    if any(path in capture.err or path in capture.out for path in private_paths):
        pytest.fail("private IPC path appeared in probe output", pytrace=False)
    if capture.out != '{"ready": false, "stage": "managed_probe"}\n':
        pytest.fail("unexpected managed probe response", pytrace=False)
    raw = capture.err.encode()
    records = read(raw)
    if len(raw.splitlines()) != len(records):
        pytest.fail("stderr contains an unread observation line", pytrace=False)
    if records != expected:
        # read() has already validated each value against the closed sets.
        pytest.fail(
            f"unexpected probe observations: {records!r}, expected {expected!r}", pytrace=False
        )


@pytest.mark.parametrize(
    "operation,expected",
    [
        ("before_connect", [cli_observation("ipc_connect")]),
        ("rejected_at_admission", [cli_observation("ipc_socket_after_connect")]),
        ("cli_first", [cli_observation("ipc_socket_after_connect"), ADMISSION_EOF]),
        ("resident_first", [ADMISSION_EOF, cli_observation("ipc_socket_after_connect")]),
        ("marker", [cli_observation("ipc_marker")]),
    ],
    ids=[
        "before_connect",
        "after_connect_rejected",
        "after_connect_cli_first",
        "after_connect_resident_first",
        "marker",
    ],
)
async def test_real_probe_disappearing_entry_keeps_fatal_boundary(
    tmp_path, monkeypatch, capsys, operation, expected
):
    client_reported = asyncio.Event()
    entered_handler = threading.Event()
    joined_handler = threading.Event()
    handler_finished = asyncio.Event()
    accept_tasks: list[asyncio.Task[None]] = []
    observed_eof: list[bool] = []
    admit, run, finish = resident.ProbeServer.admit, resident.Handler.run, resident.Handler.finish
    socket_inode, marker = ipc.Context.socket_inode, ipc.Context.marker
    cli_emit, resident_emit = release_probe.emit, resident.emit

    async def reject_after_rename(server, reader, writer):
        await client_reported.wait()
        admit(server, reader, writer)
        await writer.wait_closed()
        handler_finished.set()

    def schedule_admission(server, reader, writer):
        if operation == "rejected_at_admission":
            accept_tasks.append(asyncio.create_task(reject_after_rename(server, reader, writer)))
        else:
            admit(server, reader, writer)

    async def run_handler(handler):
        entered_handler.set()
        if operation == "cli_first":
            await client_reported.wait()
        await run(handler)

    async def finish_handler(handler):
        await finish(handler)
        joined_handler.set()
        handler_finished.set()

    # bind() captures admit as a bound callback, so install the spy before bind.
    accepted = create_autospec(admit, side_effect=schedule_admission)
    started = create_autospec(run, side_effect=run_handler)
    finished = create_autospec(finish, side_effect=finish_handler)
    monkeypatch.setattr(resident.ProbeServer, "admit", accepted)
    monkeypatch.setattr(resident.Handler, "run", started)
    monkeypatch.setattr(resident.Handler, "finish", finished)

    async with live_listener(tmp_path, monkeypatch) as (server, settings, _, observer):
        for key, value in {
            "WW_RELEASE_DIR": server.path,
            "WW_RELEASE_MANIFEST": settings.ww_release_manifest,
            "WW_RELEASE_ROLE": server.identity.role,
            "WW_RELEASE_ID": server.identity.release,
        }.items():
            monkeypatch.setenv(key, str(value))
        monkeypatch.setattr(sys, "argv", ["release_probe"])
        path = server.path / ("ready.json" if operation == "marker" else ipc.SOCKET_NAME)
        held = server.path / "held-for-test"
        original_inode = path.stat().st_ino

        def stat_socket(context, *, private=True):
            if (
                operation in ("rejected_at_admission", "cli_first", "resident_first")
                and context.probe_step == "ipc_socket_after_connect"
            ):
                if operation in ("cli_first", "resident_first") and not entered_handler.wait(5):
                    pytest.fail("IPC handler did not start before rename", pytrace=False)
                path.rename(held)
            result = socket_inode(context, private=private)
            if operation == "before_connect" and context.probe_step == "ipc_socket_before":
                path.rename(held)
            return result

        def read_marker(context):
            if operation == "marker" and context.probe_step == "ipc_marker":
                path.rename(held)
            return marker(context)

        def emit_cli(origin, boundary, status, error=None):
            if operation == "resident_first" and not joined_handler.wait(5):
                pytest.fail("IPC handler did not finish before CLI diagnostic", pytrace=False)
            cli_emit(origin, boundary, status, error)

        def emit_resident(origin, boundary, status, error=None):
            observed_eof.append(
                isinstance(error, asyncio.IncompleteReadError)
                and error.expected == 4
                and error.partial == b""
            )
            resident_emit(origin, boundary, status, error)

        for owner, name, original, spy in [
            (ipc.Context, "socket_inode", socket_inode, stat_socket),
            (ipc.Context, "marker", marker, read_marker),
            (release_probe, "emit", cli_emit, emit_cli),
            (resident, "emit", resident_emit, emit_resident),
        ]:
            monkeypatch.setattr(owner, name, create_autospec(original, side_effect=spy))

        caller = asyncio.create_task(asyncio.to_thread(release_probe.main))
        try:
            async with asyncio.timeout(6):
                status = await asyncio.shield(caller)
                client_reported.set()
                if operation != "before_connect":
                    await handler_finished.wait()
        finally:
            client_reported.set()
            # Release test barriers on failure too. Join the caller and any
            # scheduled reject before restoring the renamed entry.
            try:
                async with asyncio.timeout(6):
                    if not caller.done():
                        await asyncio.shield(caller)
                    if accept_tasks:
                        await asyncio.shield(accept_tasks[0])
            finally:
                if held.exists():
                    held.rename(path)

        assert_disappearance_output(
            capsys, (str(server.path), str(settings.ww_release_manifest)), expected
        )
        if status != 2:
            pytest.fail("unexpected managed probe exit status", pytrace=False)
        try:
            restored = path.stat().st_ino == original_inode and not held.exists()
        except OSError:
            restored = False
        if not restored:
            pytest.fail("the renamed entry was not restored", pytrace=False)
        if observer.await_count != int(operation == "marker"):
            pytest.fail("unexpected number of FULL observations", pytrace=False)
        if accepted.call_count != int(operation != "before_connect"):
            pytest.fail("unexpected number of accepted socket connections", pytrace=False)
        joined = int(operation in ("cli_first", "resident_first", "marker"))
        if started.call_count != joined or finished.call_count != joined:
            pytest.fail("unexpected number of IPC handlers", pytrace=False)
        if joined_handler.is_set() != bool(joined) or server.handlers:
            pytest.fail("unexpected IPC handler completion", pytrace=False)
        if observed_eof != ([True] if operation in ("cli_first", "resident_first") else []):
            pytest.fail("unexpected resident result reading the request header", pytrace=False)


@pytest.mark.parametrize(
    "fault,diagnosis",
    [
        ("missing_cli", "unexpected probe observations"),
        ("duplicate_cli", "unexpected probe observations"),
        ("wrong_boundary", "unexpected probe observations"),
        ("extra_resident", "unexpected probe observations"),
        ("invalid_resident", "stderr contains an unread observation line"),
        ("non_observation", "stderr contains an unread observation line"),
        ("past_record_cap", "stderr contains an unread observation line"),
        ("past_byte_cap", "stderr contains an unread observation line"),
        ("path_leak", "private IPC path appeared in probe output"),
    ],
)
def test_disappearance_output_rejects_bad_shared_stderr(capsys, fault, diagnosis):
    expected = [cli_observation("ipc_socket_after_connect"), ADMISSION_EOF]
    private_path = "/private/synthetic-probe-path"
    sys.stdout.write('{"ready": false, "stage": "managed_probe"}\n')
    if fault != "missing_cli":
        boundary = "ipc_connect" if fault == "wrong_boundary" else "ipc_socket_after_connect"
        emit("cli", boundary, 2, FileNotFoundError(private_path))
    eof = asyncio.IncompleteReadError(b"", 4)
    if fault == "invalid_resident":
        # read() would silently discard this line alongside the two valid ones.
        bad = {**ADMISSION_EOF, "unexpected": True}
        sys.stderr.write(PREFIX + json.dumps(bad) + "\n")
    emit("resident", "admission", 2, eof)
    if fault == "duplicate_cli":
        emit("cli", "ipc_socket_after_connect", 2, FileNotFoundError(private_path))
    if fault in ("extra_resident", "past_record_cap"):
        emit("resident", "admission", 2, eof)
    if fault == "past_record_cap":
        for _ in range(2):
            emit("resident", "admission", 2, eof)
        expected += [ADMISSION_EOF, ADMISSION_EOF]  # Match all four records read() yields.
    if fault == "non_observation":
        sys.stderr.write("not an observation\n")
    if fault == "past_byte_cap":
        sys.stderr.write("x" * 4097 + "\n")
    if fault == "path_leak":
        sys.stderr.write(private_path + "\n")
    with pytest.raises(
        pytest.fail.Exception, match=diagnosis, check=lambda error: private_path not in str(error)
    ):
        assert_disappearance_output(capsys, (private_path,), expected)
