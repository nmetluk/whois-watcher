"""Typed SQLAlchemy boundary: cancelled checkout never loses a late connection."""

from __future__ import annotations

import asyncio
from unittest.mock import create_autospec

import pytest
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, AsyncTransaction

from src.db.repositories.restore_inspection import _read_connection


async def test_cancelled_checkout_is_joined_then_closed_without_queries_or_dispose() -> None:
    engine = create_autospec(AsyncEngine, instance=True)
    connection = create_autospec(AsyncConnection, instance=True)
    engine.connect.return_value = connection
    started, release = asyncio.Event(), asyncio.Event()
    body = []

    async def start():
        started.set()
        await release.wait()
        return connection

    connection.start.side_effect = start

    async def operation():
        async with _read_connection(engine, "REPEATABLE READ"):
            body.append("must-not-run-after-cancel")

    task = asyncio.create_task(operation())
    await asyncio.wait_for(started.wait(), 1)
    task.cancel()
    await asyncio.sleep(0.01)
    task.cancel()
    assert not task.done()
    connection.close.assert_not_awaited()
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await task
    connection.close.assert_awaited_once_with()
    connection.execute.assert_not_awaited()
    engine.dispose.assert_not_awaited()
    assert not body


async def test_cancelled_body_keeps_checkout_until_actual_pool_return_finishes() -> None:
    engine = create_autospec(AsyncEngine, instance=True)
    connection = create_autospec(AsyncConnection, instance=True)
    transaction = create_autospec(AsyncTransaction, instance=True)
    engine.connect.return_value = connection
    connection.execution_options.return_value = connection
    connection.begin.return_value = transaction
    ready, closing, release, completed = (asyncio.Event() for _ in range(4))

    async def close():
        closing.set()
        await release.wait()
        completed.set()

    connection.close.side_effect = close

    async def operation():
        async with _read_connection(engine, "REPEATABLE READ") as actual:
            assert actual is connection
            ready.set()
            await asyncio.Event().wait()

    task = asyncio.create_task(operation())
    await asyncio.wait_for(ready.wait(), 1)
    task.cancel()
    await asyncio.wait_for(closing.wait(), 1)
    task.cancel()
    await asyncio.sleep(0.01)
    assert not task.done() and not completed.is_set()
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert completed.is_set()
    engine.dispose.assert_not_awaited()
    transaction.start.assert_awaited_once_with()
    connection.execution_options.assert_awaited_once_with(isolation_level="REPEATABLE READ")
