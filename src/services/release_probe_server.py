"""One role-owned resident listener; no cached observations or queued FULL work."""

from __future__ import annotations

import asyncio
import os
import select
import socket
import time
from contextlib import suppress
from pathlib import Path
from typing import TYPE_CHECKING, cast

from scripts.release_lib.probe_observation import emit
from src.release_ipc import (
    CAP,
    SOCKET_NAME,
    WINDOW_NS,
    Context,
    Identity,
    Request,
    decode,
    frame,
    length,
    peer,
    remaining,
    reply,
    require,
)
from src.services.release_probe_work import Work

if TYPE_CHECKING:
    from src.config.settings import Settings


async def observe(settings: Settings) -> dict[str, object]:
    from src.services.release_probe import _inspect

    return await _inspect(settings)  # Fresh session; do NOT dispose borrowed engine.


class ProbeServer:
    def __init__(self, path: Path, identity: Identity, settings: Settings) -> None:
        self.path, self.identity = path, identity
        self.settings = settings
        self.context = Context(path)
        self.inode: tuple[int, int] | None = None
        self.server: asyncio.Server | None = None
        self.handlers: set[Handler] = set()
        self.stopping = self.poisoned = False
        self.cleanup: asyncio.Task[None] | None = None
        self.socket: socket.socket | None = None
        self.bound = self.secured = False
        self.publication_inode: tuple[int, int] | None = None

    def expect_publication(self, inode: tuple[int, int]) -> None:
        require(self.publication_inode is None)
        self.publication_inode = inode  # Captured own temporary file BEFORE atomic rename.

    def published(self, context: Context) -> None:
        require(
            self.publication_inode is not None
            and context.marker() == self.identity
            and context.marker_seen == self.publication_inode
        )

    async def bind(self) -> None:
        address = str(self.path / SOCKET_NAME)
        require(len(os.fsencode(address)) < 108 and "\0" not in address)
        self.socket = connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        connection.set_inheritable(False)
        # Native bind fails on ANY existing entry. asyncio's path convenience
        # would unlink an existing socket, so transfer an already bound FD.
        connection.bind(address)
        self.bound = True
        self.inode = self.context.socket_inode(private=False)
        require(self.context.socket_inode(private=False) == self.inode)
        os.chmod(address, 0o600)
        require(self.context.socket_inode() == self.inode)
        self.secured = True
        # Pin the SAME file's inode for the entire server lifetime (unlocked).
        # Every admission/positive check now rejects a replacement, even while
        # an existing FULL still owns its independent authoritative locked FD.
        # This is not a second lock/file or a shared open-description handoff.
        self.context.open_lock()
        connection.setblocking(False)
        connection.listen(2)
        self.server = await asyncio.start_unix_server(
            self.admit, sock=connection, limit=CAP + 1, backlog=2, start_serving=False
        )
        # Owner captures the server BEFORE its first serving/cancellation point.
        await self.server.start_serving()

    def check(self) -> None:
        require(not self.stopping and not self.poisoned and self.inode is not None)
        require(self.context.socket_inode() == self.inode)

    def admit(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        # This is deliberately NOT a coroutine callback: reserve a slot BEFORE
        # scheduling tasks, including framing/EOF and actual cleanup lifetime.
        if self.stopping or self.poisoned or len(self.handlers) >= 2:
            writer.close()
            return
        try:
            self.check()
            peer(cast(socket.socket, writer.get_extra_info("socket")))
        except Exception:
            writer.close()
            return
        handler = Handler(self, reader, writer)
        self.handlers.add(handler)
        handler.task = asyncio.create_task(handler.run())
        handler.task.add_done_callback(handler.task_done)
        handler.cleanup = asyncio.create_task(handler.finish())

    async def stop(self) -> None:
        self.quiesce()
        if self.cleanup is None:
            self.cleanup = asyncio.create_task(self._stop())
        await asyncio.shield(self.cleanup)

    def quiesce(self) -> None:
        self.stopping = True  # Intent flag; physical close follows marker removal.
        for handler in tuple(self.handlers):
            handler.interrupt()

    async def _stop(self) -> None:
        self.stopping = True
        if self.server is not None:
            self.server.close()
        elif self.socket is not None:
            self.socket.close()
        handlers = tuple(self.handlers)
        for handler in handlers:
            handler.interrupt()
        outcomes = await asyncio.gather(
            *(asyncio.shield(h.cleanup) for h in handlers if h.cleanup is not None),
            return_exceptions=True,
        )
        if self.handlers or any(isinstance(v, BaseException) for v in outcomes):
            self.poisoned = True
            raise RuntimeError("private_probe_cleanup_unknown")
        if self.server is not None:
            await self.server.wait_closed()
        if self.bound:
            require(
                self.inode is not None
                and self.context.socket_inode(private=self.secured) == self.inode
            )
            os.unlink(SOCKET_NAME, dir_fd=self.context.parent)
        self.context.close()


class Handler:
    def __init__(
        self, owner: ProbeServer, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        self.owner, self.reader, self.writer = owner, reader, writer
        self.accepted = time.monotonic_ns()
        self.deadline = self.accepted + WINDOW_NS
        self.task: asyncio.Task[None] | None = None
        self.cleanup: asyncio.Task[None] | None = None
        self.work: Work[dict[str, object]] | None = None
        self.context: Context | None = None
        self.handled = asyncio.Event()
        self.invalid = False

    def task_done(self, task: asyncio.Task[None]) -> None:
        if not self.handled.is_set():
            # Cancellation before the coroutine's first instruction has no finally.
            self.invalid = True
            if self.work is not None:
                self.work.cancel()
            self.writer.close()
            self.handled.set()

    def interrupt(self) -> None:
        self.invalid = True
        if self.work is not None:
            self.work.cancel()
        elif self.task is not None:
            self.task.cancel()  # No observation/thread work exists during framing.

    def disconnected(self) -> bool:
        poll = select.poll()
        poll.register(
            self.writer.get_extra_info("socket").fileno(), select.POLLHUP | select.POLLERR
        )
        return any(bits & (select.POLLHUP | select.POLLERR) for _fd, bits in poll.poll(0))

    async def read_request(self) -> Request:
        async def receive() -> Request:
            data = await self.reader.readexactly(length(await self.reader.readexactly(4)))
            require(await self.reader.read(1) == b"")  # Request EOF BEFORE FULL.
            return Request.read(decode(data), self.accepted)

        request = await asyncio.wait_for(receive(), remaining(self.deadline))
        self.deadline = min(self.deadline, request.deadline_ns)
        remaining(self.deadline)
        return request

    async def send(self, request: Request, status: int, packet: object) -> None:
        data = frame(reply(request, status, packet))
        self.owner.check()
        require(not self.invalid)
        self.owner.published(self.owner.context)
        assert self.context is not None
        self.context.check()
        remaining(self.deadline)
        self.writer.write(data)
        await asyncio.wait_for(self.writer.drain(), remaining(self.deadline))
        remaining(self.deadline)

    async def run(self) -> None:
        request: Request | None = None
        try:
            request = await self.read_request()
            require(request.identity == self.owner.identity)
            self.owner.check()
            self.context = Context(self.owner.path)
            # Publication is the actual atomic ready.json entry, not a flag set
            # before its write. A listener alone cannot accept FULL work.
            self.owner.published(self.context)
            if not self.context.acquire():
                await self.send(request, 1, {"ready": False, "stage": "busy"})
                return
            self.context.check()
            self.owner.published(self.context)
            remaining(self.deadline)
            self.work = Work(lambda: observe(self.owner.settings))
            while not self.work.task.done():
                if self.owner.stopping or self.invalid or self.disconnected():
                    self.invalid = True
                    self.work.cancel()
                    return
                await asyncio.wait({self.work.task}, timeout=min(0.02, remaining(self.deadline)))
            remaining(self.deadline)
            if self.work.task.cancelled():
                return
            try:
                packet = self.work.task.result()
                status = 0
            except Exception as error:
                from src.services.release_probe import known_transient

                status = 1 if known_transient(error) else 2
                emit("resident", "work", status, error)
                packet = {"ready": False, "stage": "managed_probe"}
            await self.send(request, status, packet)
        except asyncio.CancelledError:
            self.invalid = True
            raise
        except Exception as error:
            emit("resident", "admission", 2, error)
            if request is not None and self.context is not None and self.work is None:
                # Closed/expired/unsafe transport is not positive or busy.
                with suppress(Exception):
                    await self.send(request, 2, {"ready": False, "stage": "managed_probe"})
        finally:
            if self.work is not None:
                self.work.cancel()
            self.writer.close()
            self.handled.set()

    async def finish(self) -> None:
        # No unconditional finally-close: uncertainty/cancelled join RETAINS this
        # slot/context/FD in owner.handlers. A cancelled await isn't completion.
        try:
            await self.handled.wait()
            assert self.task is not None
            await asyncio.wait({self.task})
            if not self.task.cancelled():
                self.task.exception()
            if self.work is not None:
                await self.work.join()
            # A reset means connection_lost has actually completed.
            with suppress(BrokenPipeError, ConnectionResetError):
                await self.writer.wait_closed()
            if self.context is not None:
                self.context.check()
                self.context.close()
            self.owner.handlers.remove(self)
        except BaseException:
            self.owner.poisoned = True
            raise
