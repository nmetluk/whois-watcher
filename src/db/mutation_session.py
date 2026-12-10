"""Opt-in transaction outcome handling for durable WHOIS writers only."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.exc import DataError, DBAPIError, IntegrityError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from src.config.limits import get_limits
from src.db.session import _get_sessionmaker

logger = logging.getLogger(__name__)


class CommitOutcomeUnknownError(Exception):
    """The server may have committed; never claim rollback or replay automatically."""


async def _cleanup(session: AsyncSession, *, rollback: bool) -> None:
    async def close() -> None:
        try:
            if rollback:
                await session.rollback()
        finally:
            await session.close()

    task = asyncio.create_task(close())  # Cleanup only, never a durability/publisher hook.
    try:
        await asyncio.wait_for(
            asyncio.shield(task), get_limits().whois_mutation_cleanup_timeout_seconds
        )
    except asyncio.CancelledError:
        if task.done():
            task.result()  # Preserve cancellation raised by cleanup itself.
        raise
    except Exception:
        logger.warning("whois_mutation_cleanup_unavailable")
    finally:
        if not task.done():
            task.cancel()
        # Retrieve late failures without leaking SQL/connection details.
        task.add_done_callback(lambda future: None if future.cancelled() else future.exception())


def _ambiguous(error: Exception) -> bool:
    if isinstance(error, TimeoutError | ConnectionError | OSError):
        return True
    if (
        isinstance(error, IntegrityError | DataError | ProgrammingError)
        and not error.connection_invalidated
    ):
        return False
    if isinstance(error, DBAPIError):
        # SQLAlchemy wraps several DBAPI drivers; SQLSTATE is the driver boundary.
        code = getattr(error.orig, "sqlstate", None)
        return bool(
            error.connection_invalidated
            or not code
            or str(code).startswith("08")
            or code in {"57P01", "57P02", "57P03"}
        )
    return False


@asynccontextmanager
async def get_whois_mutation_session() -> AsyncIterator[AsyncSession]:
    session = _get_sessionmaker()()
    committed = False
    try:
        yield session
        try:
            await session.commit()
            committed = True
        except asyncio.CancelledError:
            logger.info("whois_commit_cancelled_outcome_unknown")
            raise
        except Exception as error:
            if _ambiguous(error):
                logger.warning("whois_commit_outcome_unknown")
                raise CommitOutcomeUnknownError("commit_unknown") from None
            raise
    except BaseException as original:
        try:
            await _cleanup(session, rollback=not committed)
        except asyncio.CancelledError:
            if not isinstance(original, asyncio.CancelledError):
                raise
        raise
    else:
        # A cancellation during post-commit cleanup stays cancellation, not a 503.
        await _cleanup(session, rollback=False)
