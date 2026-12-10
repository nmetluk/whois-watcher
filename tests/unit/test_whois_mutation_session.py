"""Opt-in transaction outcome/cancellation boundaries, strict session specs."""

import asyncio
from unittest.mock import create_autospec

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.db import mutation_session as mutation


@pytest.mark.parametrize("point", ["body", "commit", "close"])
async def test_cancellation_stays_original_after_cleanup(monkeypatch, point):
    session = create_autospec(AsyncSession, instance=True)
    original = asyncio.CancelledError("source cancellation")
    if point == "commit":
        session.commit.side_effect = original
    if point == "close":
        session.close.side_effect = original
    monkeypatch.setattr(mutation, "_get_sessionmaker", lambda: lambda: session)
    with pytest.raises(asyncio.CancelledError) as caught:
        async with mutation.get_whois_mutation_session():
            if point == "body":
                raise original
    assert caught.value is original
    if point != "close":
        session.rollback.assert_awaited_once()
    else:
        session.rollback.assert_not_awaited()
    session.close.assert_awaited_once()


@pytest.mark.parametrize(
    "error,unknown",
    [
        (ConnectionError("private"), True),
        (TimeoutError("private"), True),
        (IntegrityError("SQL", "secret", ValueError("bad")), False),
    ],
)
async def test_ambiguous_commit_distinct_from_confirmed_database_error(monkeypatch, error, unknown):
    session = create_autospec(AsyncSession, instance=True)
    session.commit.side_effect = error
    monkeypatch.setattr(mutation, "_get_sessionmaker", lambda: lambda: session)
    with pytest.raises(mutation.CommitOutcomeUnknownError if unknown else IntegrityError) as caught:
        async with mutation.get_whois_mutation_session():
            pass
    if unknown:
        assert str(caught.value) == "commit_unknown"
    session.rollback.assert_awaited_once()
    session.close.assert_awaited_once()


async def test_cleanup_is_bounded_and_body_error_preserved(monkeypatch):
    from src.config.limits import Limits

    session = create_autospec(AsyncSession, instance=True)
    started = asyncio.Event()

    async def stalled():
        started.set()
        await asyncio.Future()

    session.rollback.side_effect = stalled
    monkeypatch.setattr(mutation, "_get_sessionmaker", lambda: lambda: session)
    monkeypatch.setattr(
        mutation, "get_limits", lambda: Limits(whois_mutation_cleanup_timeout_seconds=0.01)
    )
    original = ValueError("confirmed body failure")
    with pytest.raises(ValueError) as caught:
        async with mutation.get_whois_mutation_session():
            raise original
    assert caught.value is original and started.is_set()
    await asyncio.sleep(0)  # Drain the canceled cleanup task; no background mutation remains.
    session.close.assert_awaited_once()
