"""Репозиторий общего кэша email/policy-записей (ADR 036)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any, cast

from sqlalchemy import and_, case, delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import CursorResult

from src.db.models import EmailIntelCache, UserDomain
from src.db.repositories.base import BaseRepository
from src.utils.mx_freshness import MX_MAX_AGE


class EmailIntelCacheRepository(BaseRepository):
    """CRUD по таблице ``email_intel_cache`` + выборка для scheduler-tick."""

    async def get(self, domain: str) -> EmailIntelCache | None:
        return await self.session.get(EmailIntelCache, domain)

    async def get_for_update(self, domain: str) -> EmailIntelCache | None:
        result = await self.session.execute(
            select(EmailIntelCache)
            .where(EmailIntelCache.domain == domain)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return result.scalar_one_or_none()

    async def upsert(self, domain: str, /, **fields: Any) -> EmailIntelCache:
        """UPSERT через ``ON CONFLICT (domain) DO UPDATE``.

        Если поля не переданы — простой `INSERT … DO NOTHING` (для
        создания пустой записи; типично из планировщика, когда новый
        домен впервые попадает в email_intel_scheduler).
        """
        if not fields:
            stmt = (
                pg_insert(EmailIntelCache)
                .values(domain=domain)
                .on_conflict_do_nothing(index_elements=[EmailIntelCache.domain])
            )
            await self.session.execute(stmt)
        else:
            stmt = (
                pg_insert(EmailIntelCache)
                .values(domain=domain, **fields)
                .on_conflict_do_update(
                    index_elements=[EmailIntelCache.domain],
                    set_=fields,
                )
            )
            await self.session.execute(stmt)
        await self.session.flush()
        refreshed = await self.session.get(EmailIntelCache, domain)
        assert refreshed is not None  # invariant
        return refreshed

    async def get_due_for_check(self, *, limit: int) -> Sequence[EmailIntelCache]:
        """Due/expired MX with an active, unmuted email subscriber.

        Old weekly schedules cannot extend successful MX observations.
        Preserve failed-attempt backoff, bound the page, order by effective
        due time with a stable domain tie-breaker.
        """
        # Используем EXISTS вместо JOIN/GROUP BY — короче, эквивалентно.
        subq = (
            select(UserDomain.id)
            .where(
                UserDomain.domain == EmailIntelCache.domain,
                UserDomain.track_email.is_(True),
                UserDomain.is_muted.is_(False),
            )
            .limit(1)
        )
        # A previously persisted weekly schedule cannot extend MX freshness.
        # A failed refresh still observes its persisted retry backoff.
        now = func.now()
        success = EmailIntelCache.last_successful_check_at
        # PostgreSQL timestamptz +/- a Python timedelta(days=1) follows the
        # session's calendar day (23/25 hours at DST). Compare/order in UTC
        # timestamps so this is the same elapsed 24h policy as the bot reader.
        now_utc = func.timezone("UTC", now)
        success_utc = func.timezone("UTC", success)
        next_utc = func.timezone("UTC", EmailIntelCache.next_check_at)
        failed = or_(
            EmailIntelCache.fail_count > 0,
            EmailIntelCache.last_error.is_not(None),
            and_(
                EmailIntelCache.last_result_code.is_not(None),
                EmailIntelCache.last_result_code != "ok",
            ),
        )
        expired = or_(
            success.is_(None),
            success > now,
            success_utc <= now_utc - MX_MAX_AGE,
            EmailIntelCache.fetched_at.is_distinct_from(success),
            EmailIntelCache.mx_records.is_(None),
            func.jsonb_typeof(EmailIntelCache.mx_records) != "array",
        )
        forced = and_(expired, ~failed)
        stmt = (
            select(EmailIntelCache)
            .where(
                or_(EmailIntelCache.next_check_at <= now, forced),
                subq.exists(),
            )
            .order_by(
                case(
                    (
                        forced,
                        func.least(
                            next_utc,
                            func.coalesce(success_utc + MX_MAX_AGE, now_utc),
                            now_utc,
                        ),
                    ),
                    else_=next_utc,
                ).asc(),
                EmailIntelCache.domain.asc(),
            )
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def update_fail(
        self,
        domain: str,
        error: str,
        *,
        next_check_at: datetime,
        result_code: str | None = None,
        attempted_at: datetime | None = None,
    ) -> None:
        """Retain the good snapshot; atomically persist even a first failed result."""
        moment = attempted_at or datetime.now(UTC)
        fields: dict[str, Any] = {
            "last_error": error,
            "next_check_at": next_check_at,
            "last_result_code": result_code,
            "last_attempt_at": moment if result_code is not None else None,
        }
        stmt = pg_insert(EmailIntelCache).values(domain=domain, fail_count=1, **fields)
        await self.session.execute(
            stmt.on_conflict_do_update(
                index_elements=[EmailIntelCache.domain],
                set_={**fields, "fail_count": EmailIntelCache.fail_count + 1},
            )
        )

    async def delete_orphans(self) -> int:
        """Удаляет email_intel_cache записи, на которые никто не подписан
        (аналог ADR 020 для whois_cache).
        """
        subq = select(UserDomain.domain).distinct().scalar_subquery()
        stmt = delete(EmailIntelCache).where(EmailIntelCache.domain.not_in(subq))
        result = cast(CursorResult[Any], await self.session.execute(stmt))
        return result.rowcount or 0
