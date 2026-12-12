"""Private backup I/O ownership; cancellation never detaches a running thread."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import ParamSpec, TypeVar

P = ParamSpec("P")
T = TypeVar("T")


async def owned_thread(function: Callable[P, T], *args: P.args, **kwargs: P.kwargs) -> T:
    task = asyncio.create_task(asyncio.to_thread(function, *args, **kwargs))
    return await owned_task(task)


async def owned_task(task: asyncio.Task[T], on_cancel: Callable[[], None] | None = None) -> T:
    """Keep the submitted work strongly owned until it actually finishes."""
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        if on_cancel is not None:
            on_cancel()  # A stop request is not proof of completion; join below.
        # Retain this future and caller-owned FDs until actual completion. Repeated
        # cancellation is not a request to dispose work or return late success.
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                continue
            except Exception:
                break
        if not task.cancelled():
            task.exception()  # Retrieve without logging provider/row/secret payload.
        raise
