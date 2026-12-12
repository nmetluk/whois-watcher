"""Probe-local actual join; cancelling an await never certifies a running thread."""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Generic, TypeVar, cast

T = TypeVar("T")


@dataclass
class ThreadTicket:
    task: asyncio.Task[object]
    finished: threading.Event


_CURRENT: ContextVar[Work[object] | None] = ContextVar("private_probe_work", default=None)


class Work(Generic[T]):
    def __init__(self, operation: Callable[[], Awaitable[T]]) -> None:
        self.threads: list[ThreadTicket] = []
        self.task = asyncio.create_task(self._run(operation))

    async def _run(self, operation: Callable[[], Awaitable[T]]) -> T:
        token = _CURRENT.set(cast("Work[object]", self))
        try:
            return await operation()
        finally:
            _CURRENT.reset(token)

    def cancel(self) -> None:
        if not self.task.done() and not self.task.cancelling():
            self.task.cancel()  # Exactly one cancellation through SQL/client cleanup.

    async def join(self) -> None:
        # wait(), unlike awaiting a cancelled child, does not confuse the child's
        # cancellation with cancellation of this owner/join task.
        await asyncio.wait({self.task})
        if not self.task.cancelled():
            self.task.exception()
        while any(not ticket.finished.is_set() for ticket in self.threads):
            await asyncio.sleep(0.01)
        if self.threads:
            await asyncio.wait({ticket.task for ticket in self.threads})
            for ticket in self.threads:
                if not ticket.task.cancelled():
                    ticket.task.exception()


async def to_thread(operation: Callable[[], T]) -> T:
    owner = _CURRENT.get()
    if owner is None:
        return await asyncio.to_thread(operation)  # Existing standalone semantics.
    finished = threading.Event()

    def invoke() -> T:
        try:
            return operation()
        finally:
            finished.set()  # Actual worker completion, not asyncio future state.

    task = asyncio.create_task(asyncio.to_thread(invoke))
    owner.threads.append(ThreadTicket(cast("asyncio.Task[object]", task), finished))
    return await asyncio.shield(task)  # Owner retains and actually joins this work.
