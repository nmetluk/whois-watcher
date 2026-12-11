"""Репозиторий общего кэша WHOIS (ADR 006)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any, cast

from sqlalchemy import delete, func, select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import CursorResult

from src.db.models import UserDomain, WhoisCache, WhoisCheckIntent, Wishlist
from src.db.repositories.base import BaseRepository


class WhoisCacheRepository(BaseRepository):
    """CRUD по таблице ``whois_cache`` и спецзапросы для воркеров."""

    async def get(self, domain: str) -> WhoisCache | None:
        """Возвращает запись кэша или ``None``."""
        result = await self.session.get(WhoisCache, domain)
        return result

    async def warm_targets(self, domains: Sequence[str]) -> set[str]:
        """Same expiry-present policy as single add, including stale cached expiry."""
        if not domains:
            return set()
        rows = await self.session.scalars(
            select(WhoisCache.domain).where(
                WhoisCache.domain.in_(domains), WhoisCache.expires_at.is_not(None)
            )
        )
        return set(rows)

    async def cold_targets(self, domains: Sequence[str]) -> set[str]:
        """Existing ambiguous/cold rows, queried once for a download batch."""
        if not domains:
            return set()
        rows = await self.session.scalars(
            select(WhoisCache.domain).where(
                WhoisCache.domain.in_(domains), WhoisCache.expires_at.is_(None)
            )
        )
        return set(rows)

    async def upsert(self, domain: str, /, **fields: Any) -> WhoisCache:
        """UPSERT через PostgreSQL ON CONFLICT (domain) DO UPDATE.

        Все переданные поля попадают в SET. Имя ``domain`` обязательное
        (это PK). Возвращает свежую запись.
        """
        if not fields:
            # Чистый insert-if-missing, без UPDATE.
            stmt = (
                pg_insert(WhoisCache)
                .values(domain=domain)
                .on_conflict_do_nothing(index_elements=[WhoisCache.domain])
            )
            await self.session.execute(stmt)
        else:
            stmt = (
                pg_insert(WhoisCache)
                .values(domain=domain, **fields)
                .on_conflict_do_update(
                    index_elements=[WhoisCache.domain],
                    set_=fields,
                )
            )
            await self.session.execute(stmt)
        # Перечитываем после upsert, чтобы получить заполненные дефолты и тип-конвертацию.
        await self.session.flush()
        refreshed = await self.session.get(WhoisCache, domain)
        assert refreshed is not None  # invariant: только что вставили
        return refreshed

    async def bulk_ensure(self, domains: Sequence[str]) -> Sequence[str]:
        """Вставляет недостающие строки в ``whois_cache`` (без UPDATE).

        Возвращает домены, для которых строка была фактически создана —
        вызывающая сторона может поставить им ``check_domain``.
        Используется ``/download`` после bulk_add в user_domains.
        """
        if not domains:
            return []
        rows = [{"domain": d} for d in domains]
        stmt = (
            pg_insert(WhoisCache)
            .values(rows)
            .on_conflict_do_nothing(index_elements=[WhoisCache.domain])
            .returning(WhoisCache.domain)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_due_for_check(self, *, limit: int) -> Sequence[WhoisCache]:
        """Доменные записи, у которых ``next_check_at <= now()``.

        Используется планировщиком каждые 5 минут (см. docs/architecture.md).
        """
        stmt = (
            select(WhoisCache)
            .where(
                WhoisCache.next_check_at.is_not(None),
                WhoisCache.next_check_at <= text("now()"),
            )
            .order_by(WhoisCache.next_check_at.asc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def delete_orphans(self) -> int:
        """Удаляет записи кэша, на которые никто не подписан (ADR 020).

        Возвращает количество удалённых строк.
        """
        tracked = (
            select(UserDomain.id)
            .where(
                func.coalesce(UserDomain.registrable_domain, UserDomain.domain) == WhoisCache.domain
            )
            .exists()
        )
        wished = (
            select(Wishlist.id).where(Wishlist.registrable_domain == WhoisCache.domain).exists()
        )
        pinned = (
            select(WhoisCheckIntent.id)
            .where(WhoisCheckIntent.target_domain == WhoisCache.domain)
            .exists()
        )
        stmt = delete(WhoisCache).where(~tracked, ~wished, ~pinned)
        result = cast(CursorResult[Any], await self.session.execute(stmt))
        return result.rowcount or 0

    async def update_fail(
        self,
        domain: str,
        error: str,
        *,
        next_check_at: datetime | None = None,
        result_code: str | None = None,
        attempted_at: datetime | None = None,
    ) -> None:
        """Регистрирует неудачную попытку WHOIS-запроса.

        Инкрементит ``fail_count``, обновляет ``last_error``, ``fetched_at`` и
        (опционально) ``next_check_at``. Расчёт следующего интервала — забота
        вызывающей стороны (см. ``src/whois/scheduler.py``).
        """
        values: dict[str, Any] = {
            "fail_count": WhoisCache.fail_count + 1,
            "last_error": error,
            "fetched_at": attempted_at if attempted_at is not None else text("now()"),
            "last_result_code": result_code,
        }
        if next_check_at is not None:
            values["next_check_at"] = next_check_at
        stmt = update(WhoisCache).where(WhoisCache.domain == domain).values(**values)
        await self.session.execute(stmt)
