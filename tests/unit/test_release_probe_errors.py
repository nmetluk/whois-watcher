"""Dependency outage is distinct from broken identity/config/protocol."""

import asyncio
import errno
import socket
from unittest.mock import AsyncMock

import pytest
from redis.exceptions import AuthenticationError
from redis.exceptions import ConnectionError as RedisConnectionError
from sqlalchemy.exc import OperationalError, ProgrammingError

from src.services import release_probe as probe


@pytest.mark.parametrize(
    "error,transient",
    [
        (TimeoutError(), True),
        (ConnectionRefusedError(errno.ECONNREFUSED, "private"), True),
        (RedisConnectionError("private"), True),
        (AuthenticationError("private"), False),
        (socket.gaierror(socket.EAI_AGAIN, "private"), True),
        (socket.gaierror(socket.EAI_NONAME, "private"), False),
        (ValueError("schema"), False),
        (KeyError("nonce"), False),
        (RuntimeError("unknown"), False),
        (probe.ProbeTransientError("heartbeat"), True),
        (OperationalError("private SQL", {}, ConnectionRefusedError()), True),
        (ProgrammingError("private SQL", {}, ConnectionRefusedError()), False),
    ],
)
async def test_exact_transient_classification_and_closed_negative(monkeypatch, error, transient):
    error.__cause__ = ConnectionRefusedError()  # Unknown errors must not borrow this cause.
    monkeypatch.setattr(probe, "inspect", AsyncMock(spec=probe.inspect, side_effect=error))
    status, body = await probe.inspect_result()
    assert status == (1 if transient else 2)
    assert body == {"ready": False, "stage": "managed_probe"}


async def test_source_cancellation_propagates(monkeypatch):
    monkeypatch.setattr(
        probe, "inspect", AsyncMock(spec=probe.inspect, side_effect=asyncio.CancelledError)
    )
    with pytest.raises(asyncio.CancelledError):
        await probe.inspect_result()
