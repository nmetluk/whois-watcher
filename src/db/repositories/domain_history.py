"""Scoped immutable history, bounded fanout/retention and send evidence (ADR051)."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import delete, exists, func, insert, literal, select, text, tuple_, update

from src.config.limits import Limits
from src.db.models import DomainChangeEvent, DomainChangeRecipient, User, UserDomain
from src.db.repositories.base import BaseRepository
from src.domain_history.order import ObservationToken
from src.domain_history.policy import monitored, producer_skip, sender_skip
from src.domain_history.snapshots import Payload, read_payload
from src.domain_history.vocabulary import QUEUE_STATES, SOURCES, Subsystem
from src.utils.database_ids import valid_id


@dataclass(frozen=True)
class EventDraft:
    kind: str
    payload: Payload
    previous_observed_at: datetime | None


@dataclass(frozen=True)
class HistoryItem:
    recipient: DomainChangeRecipient
    event: DomainChangeEvent
    original_domain: str
    registrable_domain: str


@dataclass(frozen=True)
class SendAttempt:
    item: HistoryItem
    user: User
    attempt_token: UUID
    payload: Payload


@dataclass(frozen=True)
class HistoryWindow:
    as_of: datetime
    retained_from: datetime


@dataclass(frozen=True)
class HistoryKey:
    recorded_at: datetime
    recipient_id: UUID


class DomainHistoryRepository(BaseRepository):
    async def lock_subscriptions(self, token: ObservationToken) -> list[UserDomain]:
        """MUST precede batch→intent→cache locks in the same writer transaction."""
        predicate = (
            UserDomain.registrable_domain == token.domain
            if token.subsystem == "whois"
            else UserDomain.domain == token.domain
        )
        rows = await self.session.scalars(
            select(UserDomain)
            .where(predicate)
            .order_by(UserDomain.id)
            .with_for_update(read=True, key_share=True)
        )
        return [row for row in rows if monitored(row, token.subsystem)]

    async def stage(
        self,
        token: ObservationToken,
        subscriptions: list[UserDomain],
        drafts: list[EventDraft],
        *,
        detected_at: datetime,
        source: str,
    ) -> list[UUID]:
        """Caller holds acceptance fence; cache+events+links share its transaction."""
        if source not in SOURCES:
            raise ValueError("history_source")
        if not subscriptions or not drafts:
            return []
        if any(
            not valid_id(sub.id)
            or not valid_id(sub.user_id)
            or not monitored(sub, token.subsystem)
            or (sub.registrable_domain if token.subsystem == "whois" else sub.domain)
            != token.domain
            for sub in subscriptions
        ):
            raise ValueError("history_recipient_scope")
        recorded_at = await self.session.scalar(select(func.clock_timestamp()))
        if recorded_at is None:
            raise ValueError("history_db_clock")
        pending: list[UUID] = []
        producers: dict[Subsystem, str] = {
            "whois": "check_domain",
            "dns": "check_dns",
            "ssl": "check_ssl",
            "email": "check_email_intel",
        }
        for draft in drafts:
            raw = draft.payload.model_dump(mode="json", by_alias=True, exclude_unset=True)
            read_payload(raw, token.subsystem, draft.kind)
            event_id = uuid4()
            self.session.add(
                DomainChangeEvent(
                    id=event_id,
                    observation_id=token.id,
                    schema_version=1,
                    subsystem=token.subsystem,
                    kind=draft.kind,
                    target_domain=token.domain,
                    scope="registrable" if token.subsystem == "whois" else "original",
                    cache_generation=token.generation,
                    observation_order=token.order,
                    detected_at=detected_at,
                    previous_observed_at=draft.previous_observed_at,
                    recorded_at=recorded_at,
                    producer=producers[token.subsystem],
                    source_code=source,
                    payload=raw,
                )
            )
            # Flush once per event (a closed, small set), never per subscription.
            await self.session.flush()
            for offset in range(0, len(subscriptions), 1000):
                values = []
                for sub in subscriptions[offset : offset + 1000]:
                    reason = producer_skip(sub, token.subsystem, draft.kind, token.domain)
                    recipient_id = uuid4()
                    if reason is None:
                        pending.append(recipient_id)
                    values.append(
                        {
                            "id": recipient_id,
                            "event_id": event_id,
                            "user_domain_id": sub.id,
                            "user_id": sub.user_id,
                            "recorded_at": recorded_at,
                            "subsystem": token.subsystem,
                            "queue_state": "pending" if reason is None else "not_requested",
                            "delivery_state": (
                                "awaiting"
                                if reason is None
                                else (
                                    "not_requested"
                                    if reason == "parent_route_not_supported"
                                    else "suppressed"
                                )
                            ),
                            "reason": reason,
                        }
                    )
                await self.session.execute(insert(DomainChangeRecipient), values)
        return pending

    async def mark_queue(self, recipient_id: UUID, state: str) -> None:
        if state not in QUEUE_STATES or state in ("pending", "not_requested"):
            raise ValueError("history_queue_state")
        await self.session.execute(
            update(DomainChangeRecipient)
            .where(
                DomainChangeRecipient.id == recipient_id,
                DomainChangeRecipient.delivery_state == "awaiting",
                DomainChangeRecipient.queue_state == "pending",
            )
            .values(queue_state=state)
        )

    async def begin_send(self, recipient_id: UUID) -> SendAttempt | None:
        """Exact lifetime join + serialized CAS. Caller commits BEFORE the wire."""
        result = await self.session.execute(
            select(DomainChangeRecipient, DomainChangeEvent, UserDomain, User)
            .join(DomainChangeEvent, DomainChangeEvent.id == DomainChangeRecipient.event_id)
            .join(
                UserDomain,
                (UserDomain.id == DomainChangeRecipient.user_domain_id)
                & (UserDomain.user_id == DomainChangeRecipient.user_id),
            )
            .join(User, User.id == UserDomain.user_id)
            .where(DomainChangeRecipient.id == recipient_id)
            .with_for_update(of=DomainChangeRecipient)
        )
        row = result.one_or_none()
        if row is None:
            return None
        recipient, event, sub, user = row
        if recipient.delivery_state != "awaiting":
            return None
        subsystem = subsystem_value(event.subsystem)
        if event.target_domain != (sub.registrable_domain if subsystem == "whois" else sub.domain):
            raise ValueError("history_recipient_scope")
        payload = read_payload(event.payload, subsystem, event.kind)
        reason = (
            "blocked"
            if user.is_blocked
            else sender_skip(sub, subsystem, event.kind, event.target_domain, payload)
        )
        if reason is not None:
            recipient.delivery_state = "suppressed"
            recipient.reason = reason
            return None
        now = await self.session.scalar(select(func.clock_timestamp()))
        attempt = uuid4()
        recipient.delivery_state = "unknown"
        recipient.attempt_token = attempt
        recipient.started_at = now
        return SendAttempt(
            HistoryItem(recipient, event, sub.domain, sub.registrable_domain),
            user,
            attempt,
            payload,
        )

    async def finish_send(
        self,
        recipient_id: UUID,
        attempt: UUID,
        *,
        message_id: int | None = None,
        rejected: str | None = None,
        unknown: str | None = None,
    ) -> bool:
        if sum(value is not None for value in (message_id, rejected, unknown)) != 1:
            raise ValueError("history_send_outcome")
        if message_id is not None and (isinstance(message_id, bool) or message_id <= 0):
            raise ValueError("history_message_id")
        if rejected not in (None, "provider_bad_request", "provider_forbidden"):
            raise ValueError("history_rejection")
        if unknown not in (None, "network_unknown", "cancelled", "local_render_error"):
            raise ValueError("history_unknown")
        # Bulk/account deletion locks the User before cascading subscriptions.
        # Acquire its FK-compatible lock BEFORE the recipient update/mirror,
        # rather than holding a recipient while waiting on the mirror's User FK.
        owners = await self.session.scalars(
            select(User.id)
            .join(DomainChangeRecipient, DomainChangeRecipient.user_id == User.id)
            .where(DomainChangeRecipient.id == recipient_id)
            .with_for_update(of=User, read=True, key_share=True)
        )
        if owners.one_or_none() is None:
            return False
        now = func.clock_timestamp()
        updated = await self.session.scalar(
            update(DomainChangeRecipient)
            .where(
                DomainChangeRecipient.id == recipient_id,
                DomainChangeRecipient.attempt_token == attempt,
                DomainChangeRecipient.delivery_state == "unknown",
            )
            .values(
                delivery_state=(
                    "telegram_accepted"
                    if message_id is not None
                    else ("rejected" if rejected else "unknown")
                ),
                reason=rejected or unknown,
                error_code=rejected or unknown,
                finished_at=now,
                accepted_at=now if message_id is not None else None,
                telegram_message_id=message_id,
            )
            .returning(DomainChangeRecipient.id)
        )
        return updated is not None

    async def window(self, limits: Limits) -> HistoryWindow:
        now = await self.session.scalar(select(func.clock_timestamp()))
        if now is None:
            raise ValueError("history_db_clock")
        return HistoryWindow(now, now - timedelta(days=limits.history_retention_days))

    async def export_snapshot(self) -> None:
        # A fixed repository-owned statement, before the first read of this fresh session.
        await self.session.execute(
            text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        )

    async def owned_subscription(self, user_id: int, domain_id: int) -> UserDomain | None:
        if not valid_id(domain_id):
            return None
        result = await self.session.scalars(
            select(UserDomain).where(UserDomain.id == domain_id, UserDomain.user_id == user_id)
        )
        return result.one_or_none()

    async def owns(self, user_id: int, domain_id: int) -> bool:
        if not valid_id(domain_id):
            return False
        return bool(
            await self.session.scalar(
                select(exists().where(UserDomain.id == domain_id, UserDomain.user_id == user_id))
            )
        )

    async def page(
        self,
        user_id: int,
        domain_id: int,
        window: HistoryWindow,
        *,
        limit: int,
        subsystem: Subsystem | None = None,
        before: HistoryKey | None = None,
        upper: HistoryKey | None = None,
    ) -> list[HistoryItem]:
        if not valid_id(domain_id):
            return []
        if isinstance(limit, bool) or not 1 <= limit <= 10001:
            raise ValueError("history_page_limit")
        statement = (
            select(
                DomainChangeRecipient,
                DomainChangeEvent,
                UserDomain.domain,
                UserDomain.registrable_domain,
            )
            .join(DomainChangeEvent, DomainChangeEvent.id == DomainChangeRecipient.event_id)
            .join(
                UserDomain,
                (UserDomain.id == DomainChangeRecipient.user_domain_id)
                & (UserDomain.user_id == DomainChangeRecipient.user_id),
            )
            .where(
                UserDomain.id == domain_id,
                UserDomain.user_id == user_id,
                DomainChangeRecipient.recorded_at >= window.retained_from,
                DomainChangeRecipient.recorded_at <= window.as_of,
            )
        )
        key = tuple_(DomainChangeRecipient.recorded_at, DomainChangeRecipient.id)
        if before is not None:
            statement = statement.where(
                key < tuple_(literal(before.recorded_at), literal(before.recipient_id))
            )
        if upper is not None:
            statement = statement.where(
                key <= tuple_(literal(upper.recorded_at), literal(upper.recipient_id))
            )
        if subsystem is not None:
            statement = statement.where(DomainChangeRecipient.subsystem == subsystem)
        rows = await self.session.execute(
            statement.order_by(
                DomainChangeRecipient.recorded_at.desc(), DomainChangeRecipient.id.desc()
            ).limit(limit)
        )
        return [
            HistoryItem(recipient, event, name, parent) for recipient, event, name, parent in rows
        ]

    async def retention_backlog(self, limits: Limits) -> tuple[int, int | None]:
        window = await self.window(limits)
        result = await self.session.execute(
            select(func.count(), func.min(DomainChangeRecipient.recorded_at)).where(
                DomainChangeRecipient.recorded_at < window.retained_from
            )
        )
        count, oldest = result.one()
        return int(count), (
            max(0, int((window.as_of - oldest).total_seconds())) if oldest is not None else None
        )

    async def cleanup(self, limits: Limits) -> tuple[int, int]:
        """Bounded SKIP LOCKED deletes; retention reads do not depend on cleanup."""
        window = await self.window(limits)
        recipients = 0
        for _ in range(limits.history_cleanup_chunks):
            picked = (
                select(DomainChangeRecipient.id)
                .where(DomainChangeRecipient.recorded_at < window.retained_from)
                .order_by(DomainChangeRecipient.recorded_at, DomainChangeRecipient.id)
                .limit(limits.history_cleanup_batch)
                .with_for_update(skip_locked=True)
            )
            removed = list(
                await self.session.scalars(
                    delete(DomainChangeRecipient)
                    .where(DomainChangeRecipient.id.in_(picked))
                    .returning(DomainChangeRecipient.id)
                )
            )
            recipients += len(removed)
            if len(removed) < limits.history_cleanup_batch:
                break
        orphan = ~exists().where(DomainChangeRecipient.event_id == DomainChangeEvent.id)
        picked_events = (
            select(DomainChangeEvent.id)
            # Expired events may still have more than the per-tick recipient budget.
            # Never cascade those remaining links through an event deletion.
            .where(orphan)
            .order_by(DomainChangeEvent.recorded_at, DomainChangeEvent.id)
            .limit(limits.history_cleanup_batch)
            .with_for_update(skip_locked=True)
        )
        events = list(
            await self.session.scalars(
                delete(DomainChangeEvent)
                .where(DomainChangeEvent.id.in_(picked_events))
                .returning(DomainChangeEvent.id)
            )
        )
        return recipients, len(events)


def subsystem_value(value: str) -> Subsystem:
    if value == "whois":
        return "whois"
    if value == "dns":
        return "dns"
    if value == "ssl":
        return "ssl"
    if value == "email":
        return "email"
    raise ValueError("history_subsystem")
