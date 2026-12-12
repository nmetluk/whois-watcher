from __future__ import annotations

import asyncio
import threading

import pytest

from src.services.restore_io import owned_thread


async def test_cancellation_retains_running_thread_until_actual_join() -> None:
    started, release, completed = threading.Event(), threading.Event(), threading.Event()

    def work() -> int:
        started.set()
        assert release.wait(2)
        completed.set()
        return 42

    task = asyncio.create_task(owned_thread(work))
    for _ in range(100):
        if started.is_set():
            break
        await asyncio.sleep(0.001)
    assert started.is_set()
    task.cancel()
    await asyncio.sleep(0.005)
    task.cancel()
    await asyncio.sleep(0.005)
    assert not task.done() and not completed.is_set()
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert completed.is_set()


async def test_thread_error_propagates_unchanged() -> None:
    error = ValueError("synthetic")

    def work() -> None:
        raise error

    with pytest.raises(ValueError) as result:
        await owned_thread(work)
    assert result.value is error
