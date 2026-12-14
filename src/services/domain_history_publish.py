"""Best-effort post-commit publication; admission is not delivery or durable outbox recovery."""

import asyncio
from contextlib import suppress
from uuid import UUID

import structlog
from arq import ArqRedis

from src.db.repositories.domain_history import DomainHistoryRepository
from src.db.session import get_session
from src.domain_history.vocabulary import HISTORY_FUNCTION, HISTORY_JOB_PREFIX

log = structlog.get_logger(__name__)


async def _record(recipient: UUID, state: str) -> None:
    async with get_session() as session:
        await DomainHistoryRepository(session).mark_queue(recipient, state)


async def publish_history(redis: ArqRedis | None, recipients: list[UUID]) -> None:
    """Only called after confirmed T/C/I commit. Never rewrite a consumer's evidence."""
    evidence_failures = 0
    for recipient in recipients:
        state = "enqueue_failed"
        try:
            if redis is not None:
                job = await redis.enqueue_job(
                    HISTORY_FUNCTION, str(recipient), _job_id=HISTORY_JOB_PREFIX + str(recipient)
                )
                state = "job_returned" if job is not None else "dedup_unconfirmed"
        except asyncio.CancelledError:
            # Preserve the source cancellation, even during a second cancellation/DB failure.
            with suppress(BaseException):
                await _record(recipient, "enqueue_unknown")
            raise
        except (ValueError, TypeError):
            state = "enqueue_failed"
        except Exception:
            state = "enqueue_unknown"
        try:
            await _record(recipient, state)
        except asyncio.CancelledError:
            raise
        except Exception:
            evidence_failures += 1
    if evidence_failures:
        # One aggregate, no per-owner/event/domain payload or exception text.
        with suppress(Exception):
            log.warning("history_publication_evidence_unavailable", count=evidence_failures)
