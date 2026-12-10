"""Transactional WHOIS intent state machine. All locks are caller-owned, short SQL work."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

from sqlalchemy import func, or_, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.config.limits import Limits
from src.db.models import UserDomain, WhoisCheckDownloadBatch, WhoisCheckIntent, Wishlist
from src.db.repositories.base import BaseRepository
from src.utils.domains import registrable_domain

IntentSource = Literal[
    "webapp_add",
    "webapp_import",
    "webapp_wishlist",
    "bot_add",
    "bot_whois_add",
    "bot_subdomain",
    "bot_subdomain_all",
    "bot_download",
    "bot_wishlist_add",
    "bot_wishlist_move",
]
ACTIVE = ("ready", "publishing", "awaiting_ack", "running")


@dataclass(frozen=True, slots=True)
class Publication:
    id: UUID
    epoch: int
    token: UUID
    domain: str
    slot: datetime | None
    batch_id: UUID | None
    batch_token: UUID | None
    reconcile: bool

    @property
    def job_id(self) -> str:
        return f"ww-whois-intent:{self.id.hex}:{self.epoch}"


@dataclass(frozen=True, slots=True)
class Receipt:
    id: UUID
    epoch: int
    token: UUID
    domain: str


# Each branch follows an existing partial/indexed work set. Initial download tail
# is intentionally separate: it is excluded from ix_whois_intents_due.
SNAPSHOT_SQL = """
WITH active_batches AS MATERIALIZED (
    SELECT id FROM whois_check_download_batches WHERE next_ordinal < initial_count
), active_work AS (
    SELECT state, created_at, attempts, last_error_code FROM whois_check_intents
    WHERE state IN ('ready','publishing','awaiting_ack','running')
      AND (source<>'bot_download' OR initial_eligible_at IS NOT NULL)
    UNION ALL
    SELECT i.state, i.created_at, i.attempts, i.last_error_code
    FROM active_batches b CROSS JOIN LATERAL (
        SELECT state, created_at, attempts, last_error_code FROM whois_check_intents
        WHERE download_batch_id=b.id AND source='bot_download'
          AND initial_eligible_at IS NULL
          AND state IN ('ready','publishing','awaiting_ack','running')
        OFFSET 0
    ) i
)
SELECT state, last_error_code, count(*) AS count, min(created_at) AS oldest,
       sum(attempts) AS attempts, max(attempts) AS max_attempts
FROM active_work GROUP BY state,last_error_code
"""


@dataclass(frozen=True, slots=True)
class IntentSnapshot:
    active_count: int
    oldest_age_seconds: int
    attempts: int
    max_attempts: int
    states: dict[str, int]
    errors: dict[str, int]
    retained_completed: int
    last_completed_at: datetime | None

    def payload(self) -> dict[str, object]:
        return {
            "active_count": self.active_count,
            "oldest_age_seconds": self.oldest_age_seconds,
            "attempts": self.attempts,
            "max_attempts": self.max_attempts,
            "states": self.states,
            "errors": self.errors,
            "retained_completed": self.retained_completed,
            "last_completed_at": (
                self.last_completed_at.isoformat() if self.last_completed_at else None
            ),
        }


class WhoisIntentRepository(BaseRepository):
    async def clock(self) -> datetime:
        value = (await self.session.execute(select(func.clock_timestamp()))).scalar_one()
        assert isinstance(value, datetime)
        return value

    async def snapshot(self) -> IntentSnapshot:
        """Aggregate bounded state/error classes over indexed active work, not history rows."""
        now = await self.clock()
        rows = (await self.session.execute(text(SNAPSHOT_SQL))).mappings().all()
        states: dict[str, int] = {}
        errors: dict[str, int] = {}
        oldest: datetime | None = None
        attempts = maximum = count = 0
        for row in rows:
            count += int(row["count"])
            states[row["state"]] = states.get(row["state"], 0) + int(row["count"])
            if row["last_error_code"] is not None:
                errors[row["last_error_code"]] = errors.get(row["last_error_code"], 0) + int(
                    row["count"]
                )
            oldest = min(oldest, row["oldest"]) if oldest is not None else row["oldest"]
            attempts += int(row["attempts"])
            maximum = max(maximum, int(row["max_attempts"]))
        completed, last_completed = (
            await self.session.execute(
                text(
                    """
            SELECT count(*) FILTER (WHERE state='completed') AS count,
                   max(finished_at) FILTER (WHERE state='completed') AS latest
            FROM whois_check_intents WHERE state IN ('completed','canceled')
        """
                )
            )
        ).one()
        age = max(0, int((now - oldest).total_seconds())) if oldest is not None else 0
        return IntentSnapshot(
            count, age, attempts, maximum, states, errors, int(completed), last_completed
        )

    async def stage_created(
        self,
        subscription: UserDomain | Wishlist,
        source: IntentSource,
        *,
        batch: WhoisCheckDownloadBatch | None = None,
        ordinal: int | None = None,
    ) -> UUID:
        parent = self._subscription_parent(subscription)
        intent = WhoisCheckIntent(
            id=uuid4(),
            target_domain=parent,
            source=source,
            tracked_id=subscription.id if isinstance(subscription, UserDomain) else None,
            wishlist_id=subscription.id if isinstance(subscription, Wishlist) else None,
            download_batch_id=batch.id if batch else None,
            download_batch_size=batch.initial_count if batch else None,
            download_ordinal=ordinal,
        )
        self.session.add(intent)
        await self.session.flush()
        return intent.id

    @staticmethod
    def _subscription_parent(subscription: UserDomain | Wishlist) -> str:
        if subscription.id is None or subscription.id < 1:
            raise ValueError("persisted subscription required")
        parent = registrable_domain(subscription.domain)
        if parent != subscription.registrable_domain:
            raise ValueError("invalid subscription parent")
        return parent

    async def stage_tracked_many(
        self, rows: Sequence[UserDomain], source: IntentSource
    ) -> list[UUID]:
        """Stage one intent per actual-created tracked subscription, no per-row flush.

        Caller bounds chunk size and owns this session/transaction. Download's
        header/ordinal protocol continues through its existing separate entrypoint.
        """
        if not rows:
            return []
        if source in ("bot_download", "webapp_wishlist", "bot_wishlist_add"):
            raise ValueError("invalid tracked batch source")
        values = [
            {
                "id": uuid4(),
                "tracked_id": row.id,
                "target_domain": self._subscription_parent(row),
                "source": source,
            }
            for row in rows
        ]
        result = await self.session.scalars(
            pg_insert(WhoisCheckIntent).values(values).returning(WhoisCheckIntent.id)
        )
        return list(result)

    async def stage_download(self, rows: list[UserDomain]) -> None:
        if not rows:
            return
        batch = WhoisCheckDownloadBatch(id=uuid4(), initial_count=len(rows))
        self.session.add(batch)
        await self.session.flush()
        for ordinal, row in enumerate(rows):
            await self.stage_created(row, "bot_download", batch=batch, ordinal=ordinal)

    async def _pair(
        self, identity: UUID
    ) -> tuple[WhoisCheckDownloadBatch | None, WhoisCheckIntent | None]:
        batch_id = (
            await self.session.execute(
                select(WhoisCheckIntent.download_batch_id).where(WhoisCheckIntent.id == identity)
            )
        ).scalar_one_or_none()
        batch = None
        if batch_id is not None:
            batch = await self.session.get(
                WhoisCheckDownloadBatch, batch_id, with_for_update=True, populate_existing=True
            )
        intent = await self.session.get(
            WhoisCheckIntent, identity, with_for_update=True, populate_existing=True
        )
        return batch, intent

    async def _advance(self, batch: WhoisCheckDownloadBatch, start: int, now: datetime) -> None:
        ordinal = (
            await self.session.execute(
                select(WhoisCheckIntent.download_ordinal)
                .where(
                    WhoisCheckIntent.download_batch_id == batch.id,
                    WhoisCheckIntent.download_ordinal >= start,
                    WhoisCheckIntent.state != "canceled",
                )
                .order_by(WhoisCheckIntent.download_ordinal)
                .limit(1)
            )
        ).scalar_one_or_none()
        batch.next_ordinal = batch.initial_count if ordinal is None else ordinal
        if batch.next_ordinal == batch.initial_count:
            batch.initial_done_at = now
            batch.next_attempt_at = None
            batch.lease_token = batch.lease_until = None

    async def _freeze(
        self, batch: WhoisCheckDownloadBatch, intent: WhoisCheckIntent, now: datetime
    ) -> None:
        if intent.initial_eligible_at is not None:
            return
        assert intent.dispatch_eligible_at is not None
        assert intent.download_ordinal == batch.next_ordinal
        # Advance before mutating counters: the SELECT can autoflush, and all
        # persisted header invariants must hold at each flush boundary.
        await self._advance(batch, batch.next_ordinal + 1, now)
        intent.initial_eligible_at = intent.dispatch_eligible_at
        if batch.anchor_at is None:
            batch.anchor_at = intent.initial_eligible_at
            batch.anchor_ordinal = intent.download_ordinal
        batch.last_eligible_at = intent.initial_eligible_at
        batch.last_ordinal = intent.download_ordinal
        batch.accepted_count += 1
        if batch.initial_done_at is None:
            batch.lease_token = batch.lease_until = None
            batch.next_attempt_at = now

    def _lease(self, intent: WhoisCheckIntent, now: datetime, limits: Limits) -> UUID:
        intent.state = "publishing"
        intent.lease_token = uuid4()
        intent.lease_until = now + timedelta(seconds=limits.whois_intent_publisher_lease_seconds)
        intent.next_attempt_at = intent.lease_until
        intent.attempts = min(intent.attempts + 1, 2**63 - 1)
        return intent.lease_token

    async def claim_general(self, limit: int, limits: Limits) -> list[Publication]:
        now = await self.clock()
        # Select IDs first: download operations MUST acquire batch before intent.
        ids = (
            (
                await self.session.execute(
                    select(WhoisCheckIntent.id)
                    .where(
                        WhoisCheckIntent.state.in_(ACTIVE),
                        WhoisCheckIntent.next_attempt_at <= now,
                        or_(
                            WhoisCheckIntent.source != "bot_download",
                            WhoisCheckIntent.initial_eligible_at.is_not(None),
                        ),
                    )
                    .order_by(WhoisCheckIntent.next_attempt_at, WhoisCheckIntent.id)
                    .limit(limit)
                )
            )
            .scalars()
            .all()
        )
        claims = []
        for identity in ids:
            batch_id = (
                await self.session.execute(
                    select(WhoisCheckIntent.download_batch_id).where(
                        WhoisCheckIntent.id == identity
                    )
                )
            ).scalar_one_or_none()
            if batch_id is not None:
                batch = (
                    await self.session.execute(
                        select(WhoisCheckDownloadBatch)
                        .where(WhoisCheckDownloadBatch.id == batch_id)
                        .with_for_update(skip_locked=True)
                    )
                ).scalar_one_or_none()
                if batch is None:
                    continue
            intent = (
                await self.session.execute(
                    select(WhoisCheckIntent)
                    .where(WhoisCheckIntent.id == identity)
                    .with_for_update(skip_locked=True)
                    .execution_options(populate_existing=True)
                )
            ).scalar_one_or_none()
            if intent is None or intent.state not in ACTIVE or intent.next_attempt_at > now:
                continue
            if intent.lease_until is not None and intent.lease_until > now:
                continue
            reconcile = intent.state in (
                "publishing",
                "awaiting_ack",
            ) or intent.last_error_code in ("publication_unknown", "redis_unavailable")
            if intent.state == "running":
                intent.dispatch_epoch += 1
                reconcile = False
            token = self._lease(intent, now, limits)
            claims.append(
                Publication(
                    intent.id,
                    intent.dispatch_epoch,
                    token,
                    intent.target_domain,
                    intent.dispatch_eligible_at,
                    intent.download_batch_id,
                    None,
                    reconcile,
                )
            )
        await self.session.flush()
        return claims

    async def claim_batch(self, limits: Limits) -> Publication | None:
        now = await self.clock()
        batch = (
            await self.session.execute(
                select(WhoisCheckDownloadBatch)
                .where(
                    WhoisCheckDownloadBatch.next_ordinal < WhoisCheckDownloadBatch.initial_count,
                    WhoisCheckDownloadBatch.next_attempt_at <= now,
                )
                .order_by(WhoisCheckDownloadBatch.next_attempt_at, WhoisCheckDownloadBatch.id)
                .limit(1)
                .with_for_update(skip_locked=True)
                .execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()
        if batch is None:
            return None
        if batch.lease_until is not None and batch.lease_until > now:
            return None
        await self._advance(batch, batch.next_ordinal, now)
        if batch.next_ordinal == batch.initial_count:
            await self.session.flush()
            return None
        intent = (
            await self.session.execute(
                select(WhoisCheckIntent)
                .where(
                    WhoisCheckIntent.download_batch_id == batch.id,
                    WhoisCheckIntent.download_ordinal == batch.next_ordinal,
                )
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).scalar_one()
        batch.lease_token = uuid4()
        batch.lease_until = now + timedelta(seconds=limits.whois_intent_publisher_lease_seconds)
        batch.next_attempt_at = batch.lease_until
        reconcile = intent.dispatch_eligible_at is not None
        if not reconcile:
            rounded = now + timedelta(microseconds=(-now.microsecond) % 1000)
            candidate = rounded + timedelta(seconds=limits.whois_intent_download_lead_seconds)
            if batch.last_eligible_at is not None:
                assert batch.last_ordinal is not None
                candidate = max(
                    candidate,
                    batch.last_eligible_at
                    + timedelta(
                        seconds=(batch.next_ordinal - batch.last_ordinal)
                        * limits.whois_intent_download_spacing_seconds
                    ),
                )
            intent.dispatch_eligible_at = candidate
        token = self._lease(intent, now, limits)
        await self.session.flush()
        return Publication(
            intent.id,
            intent.dispatch_epoch,
            token,
            intent.target_domain,
            intent.dispatch_eligible_at,
            batch.id,
            batch.lease_token,
            reconcile,
        )

    def _owned(
        self, intent: WhoisCheckIntent | None, publication: Publication, now: datetime
    ) -> bool:
        return bool(
            intent is not None
            and intent.state == "publishing"
            and intent.dispatch_epoch == publication.epoch
            and intent.lease_token == publication.token
            and intent.lease_until is not None
            and intent.lease_until > now
        )

    def _batch_owned(
        self, batch: WhoisCheckDownloadBatch | None, publication: Publication, now: datetime
    ) -> bool:
        return publication.batch_token is None or bool(
            batch is not None
            and batch.lease_token == publication.batch_token
            and batch.lease_until is not None
            and batch.lease_until > now
        )

    async def published(self, publication: Publication, limits: Limits) -> bool:
        batch, intent = await self._pair(publication.id)
        now = await self.clock()
        if not self._owned(intent, publication, now) or not self._batch_owned(
            batch, publication, now
        ):
            return False
        assert intent is not None
        if batch is not None and intent.initial_eligible_at is None:
            await self._freeze(batch, intent, now)
        intent.state = "awaiting_ack"
        intent.lease_token = intent.lease_until = None
        intent.next_attempt_at = max(now, intent.dispatch_eligible_at or now) + timedelta(
            seconds=limits.whois_intent_reconcile_seconds
        )
        intent.last_error_code = None
        if (
            batch is not None
            and publication.batch_token is not None
            and batch.initial_done_at is None
        ):
            batch.lease_token = batch.lease_until = None
            batch.next_attempt_at = now
        await self.session.flush()
        return True

    async def retry(
        self, publication: Publication, limits: Limits, code: str, *, retire: bool
    ) -> bool:
        batch, intent = await self._pair(publication.id)
        now = await self.clock()
        if not self._owned(intent, publication, now) or not self._batch_owned(
            batch, publication, now
        ):
            return False
        assert intent is not None
        if retire:
            intent.dispatch_epoch += 1
            if intent.initial_eligible_at is None:
                intent.dispatch_eligible_at = None
        delay = min(
            limits.whois_intent_retry_base_seconds * 2 ** min(intent.attempts, 6),
            limits.whois_intent_retry_max_seconds,
        )
        intent.state, intent.last_error_code = "ready", code
        intent.lease_token = intent.lease_until = None
        intent.next_attempt_at = now + timedelta(seconds=delay)
        if batch is not None and publication.batch_token is not None:
            batch.lease_token = batch.lease_until = None
            batch.next_attempt_at = intent.next_attempt_at
        await self.session.flush()
        return True

    async def claim_processing(self, identity: UUID, epoch: int, limits: Limits) -> Receipt | None:
        batch, intent = await self._pair(identity)
        now = await self.clock()
        if intent is None or intent.state not in ACTIVE or intent.dispatch_epoch != epoch:
            return None
        if (
            intent.state == "running"
            and intent.lease_until is not None
            and intent.lease_until > now
        ):
            return None
        if intent.dispatch_eligible_at is not None and intent.dispatch_eligible_at > now:
            return None
        subscription = (
            await self.session.get(UserDomain, intent.tracked_id)
            if intent.tracked_id is not None
            else await self.session.get(Wishlist, intent.wishlist_id)
        )
        if (
            subscription is None
            or registrable_domain(subscription.domain) != intent.target_domain
            or subscription.registrable_domain != intent.target_domain
        ):
            intent.last_error_code = "invalid_identity"
            return None
        if batch is not None and intent.initial_eligible_at is None:
            await self._freeze(batch, intent, now)
        intent.state = "running"
        intent.lease_token = uuid4()
        intent.lease_until = now + timedelta(seconds=limits.whois_intent_worker_lease_seconds)
        intent.next_attempt_at = intent.lease_until
        await self.session.flush()
        return Receipt(intent.id, epoch, intent.lease_token, intent.target_domain)

    async def lock_receipt(self, receipt: Receipt) -> WhoisCheckIntent | None:
        _, intent = await self._pair(receipt.id)
        now = await self.clock()
        if (
            intent is None
            or intent.state != "running"
            or intent.dispatch_epoch != receipt.epoch
            or intent.lease_token != receipt.token
            or intent.lease_until is None
            or intent.lease_until <= now
        ):
            return None
        return intent

    async def complete(self, intent: WhoisCheckIntent, *, success: bool) -> None:
        intent.state = "completed"
        intent.outcome = "lookup_success" if success else "lookup_error"
        intent.finished_at = await self.clock()
        intent.lease_token = intent.lease_until = None
        intent.last_error_code = None
        await self.session.flush()

    async def parent_busy(self, receipt: Receipt, limits: Limits) -> None:
        intent = await self.lock_receipt(receipt)
        if intent is not None:
            intent.state = "ready"
            intent.dispatch_epoch += 1
            intent.lease_token = intent.lease_until = None
            intent.last_error_code = "parent_busy"
            intent.next_attempt_at = await self.clock() + timedelta(
                seconds=limits.whois_intent_retry_base_seconds
            )
            await self.session.flush()

    async def cleanup(self, limits: Limits) -> int:
        now = await self.clock()
        cutoff = now - timedelta(days=limits.whois_intent_retention_days)
        ids = (
            (
                await self.session.execute(
                    select(WhoisCheckIntent.id)
                    .where(
                        WhoisCheckIntent.state.in_(("completed", "canceled")),
                        WhoisCheckIntent.finished_at < cutoff,
                    )
                    .order_by(WhoisCheckIntent.finished_at, WhoisCheckIntent.id)
                    .limit(limits.whois_intent_cleanup_batch)
                )
            )
            .scalars()
            .all()
        )
        count = 0
        for identity in ids:
            _, intent = await self._pair(identity)
            if (
                intent is not None
                and intent.state in ("completed", "canceled")
                and intent.finished_at is not None
                and intent.finished_at < cutoff
            ):
                await self.session.delete(intent)
                count += 1
        await self.session.flush()
        batches = (
            (
                await self.session.execute(
                    select(WhoisCheckDownloadBatch)
                    .where(
                        WhoisCheckDownloadBatch.initial_done_at < cutoff,
                        ~select(WhoisCheckIntent.id)
                        .where(WhoisCheckIntent.download_batch_id == WhoisCheckDownloadBatch.id)
                        .exists(),
                    )
                    .order_by(WhoisCheckDownloadBatch.initial_done_at, WhoisCheckDownloadBatch.id)
                    .limit(limits.whois_intent_cleanup_batch)
                    .with_for_update(skip_locked=True)
                )
            )
            .scalars()
            .all()
        )
        for batch in batches:
            await self.session.delete(batch)
        await self.session.flush()
        return count
