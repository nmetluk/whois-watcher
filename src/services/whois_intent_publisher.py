"""Bounded post-commit publication/reconciliation. PostgreSQL receipt is completion."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Literal

from arq import ArqRedis
from arq.jobs import Job, SerializationError

from src.config.limits import Limits
from src.db.repositories.whois_intents import Publication, WhoisIntentRepository
from src.db.session import get_session


@dataclass(slots=True)
class TickProgress:
    confirmed: int = 0
    superseded: int = 0
    errors: dict[str, int] = field(default_factory=dict)

    def record(self, outcome: str) -> None:
        if outcome == "confirmed":
            self.confirmed += 1
        elif outcome == "superseded":
            self.superseded += 1
        else:
            self.errors[outcome] = self.errors.get(outcome, 0) + 1


async def _observe(
    queue: ArqRedis, publication: Publication
) -> Literal["live", "missing", "terminal", "invalid"]:
    job = Job(
        publication.job_id,
        queue,
        _queue_name=queue.default_queue_name,
        _deserializer=queue.job_deserializer,
    )
    try:
        info, status = await asyncio.gather(job.info(), job.status())
    except SerializationError:
        return "invalid"
    if status.value == "complete":
        return "terminal"
    if info is None or status.value == "not_found":
        return "missing"
    if (
        info.function != "check_domain_intent"
        or info.args != (str(publication.id), publication.epoch)
        or info.kwargs
    ):
        return "invalid"
    if publication.slot is not None and info.score != round(publication.slot.timestamp() * 1000):
        return "invalid"
    return "live" if status.value in {"queued", "deferred", "in_progress"} else "invalid"


async def publish_one(queue: ArqRedis, publication: Publication, limits: Limits) -> str:
    try:
        async with asyncio.timeout(limits.whois_intent_operation_timeout_seconds):
            observation = await _observe(queue, publication) if publication.reconcile else None
            if observation is None:
                now = datetime.now(UTC)
                expiry = limits.whois_intent_job_expiry_seconds + max(
                    0, ((publication.slot or now) - now).total_seconds()
                )
                accepted = await queue.enqueue_job(
                    "check_domain_intent",
                    str(publication.id),
                    publication.epoch,
                    _job_id=publication.job_id,
                    _defer_until=publication.slot,
                    _expires=timedelta(seconds=expiry),
                )
                observation = "live" if accepted is not None else await _observe(queue, publication)
        async with get_session() as session:
            repository = WhoisIntentRepository(session)
            if observation == "live":
                changed = await repository.published(publication, limits)
                outcome = "confirmed" if changed else "superseded"
            else:
                code = {
                    "missing": "job_missing",
                    "terminal": "job_terminal_without_receipt",
                    "invalid": "invalid_job",
                }[observation]
                changed = await repository.retry(publication, limits, code, retire=True)
                outcome = code if changed else "superseded"
    except Exception:
        # An unknown network outcome must not trigger immediate replay or compensation.
        async with get_session() as session:
            changed = await WhoisIntentRepository(session).retry(
                publication, limits, "publication_unknown", retire=False
            )
        return "publication_unknown" if changed else "superseded"
    return outcome


async def publish_tick(
    queue: ArqRedis, limits: Limits, *, progress: TickProgress | None = None
) -> int:
    total = 0
    progress = progress if progress is not None else TickProgress()
    half = (limits.whois_intent_batch_size + 1) // 2
    async with get_session() as session:
        ordinary = await WhoisIntentRepository(session).claim_general(half, limits)
    semaphore = asyncio.Semaphore(limits.whois_intent_concurrency)

    async def bounded(publication: Publication) -> None:
        async with semaphore:
            progress.record(await publish_one(queue, publication, limits))

    await asyncio.gather(*(bounded(item) for item in ordinary))
    total += len(ordinary)
    while total < limits.whois_intent_batch_size:
        claims = []
        for _ in range(
            min(limits.whois_intent_concurrency, limits.whois_intent_batch_size - total)
        ):
            async with get_session() as session:
                publication = await WhoisIntentRepository(session).claim_batch(limits)
            if publication is not None:
                claims.append(publication)
        if not claims:
            break
        await asyncio.gather(*(bounded(item) for item in claims))
        total += len(claims)
    if total < limits.whois_intent_batch_size:
        async with get_session() as session:
            rest = await WhoisIntentRepository(session).claim_general(
                limits.whois_intent_batch_size - total, limits
            )
        await asyncio.gather(*(bounded(item) for item in rest))
        total += len(rest)
    return total
