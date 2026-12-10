"""Репозиторий ``user_domains``."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import and_, delete, false, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.db.models import User, UserDomain, UserDomainGroup, WhoisCache
from src.db.repositories.base import BaseRepository
from src.utils.database_ids import valid_id
from src.utils.domains import (
    is_subdomain as is_domain_subdomain,
)
from src.utils.domains import (
    registrable_domain as get_registrable_domain,
)
from src.utils.idn import from_punycode, to_punycode

# Дефолтные значения флагов уведомлений (ADR 012).
DEFAULT_NOTIFICATION_FLAGS: dict[str, bool] = {
    "notify_expiry": True,
    "notify_ns_change": False,
    "notify_registrar_change": True,
    "notify_status_change": True,
}

# WHOIS-статусы, считающиеся «критическими» для фильтра ``/list critical``.
# Список синхронен с severity="critical" в ``src.locales.{ru,en}.WHOIS_STATUSES``
# — здесь продублирован, чтобы не дёргать UI-таблицы из SQL-уровня.
_CRITICAL_STATUS_CODES: tuple[str, ...] = (
    "clientHold",
    "serverHold",
    "pendingDelete",
    "BLOCKED",
    "failed",
)


@dataclass(frozen=True, slots=True)
class UserDomainStats:
    """Готовые цифры для ``/stats``: суммарно + истечения + muted + added_month."""

    total: int
    with_data: int
    expiring_7: int
    expiring_30: int
    expiring_90: int
    muted: int
    added_month: int

    @property
    def without_data(self) -> int:
        return self.total - self.with_data


class DomainRepository(BaseRepository):
    """Связь пользователь ↔ домен."""

    async def get_by_id(self, user_id: int, domain_id: int) -> UserDomain | None:
        if not valid_id(domain_id):
            return None
        result = await self.session.execute(
            select(UserDomain)
            .where(UserDomain.user_id == user_id, UserDomain.id == domain_id)
            .execution_options(populate_existing=True)
        )
        return result.scalar_one_or_none()

    async def update_owned_settings(
        self, user_id: int, domain_id: int, fields: Mapping[str, object]
    ) -> bool:
        if not fields or not valid_id(domain_id):
            return False
        result = await self.session.execute(
            update(UserDomain)
            .where(UserDomain.user_id == user_id, UserDomain.id == domain_id)
            .values(**fields)
            .returning(UserDomain.id)
        )
        return result.scalar_one_or_none() is not None

    async def add(
        self,
        user_id: int,
        domain: str,
        *,
        note: str | None = None,
    ) -> UserDomain:
        """Добавляет домен в портфель пользователя.

        Вызывающая сторона должна заранее проверить ``exists`` и лимит:
        репозиторий пробросит ``IntegrityError`` при нарушении UNIQUE.

        Заполняет ``registrable_domain`` и ``is_subdomain`` через PSL.
        """
        registrable = get_registrable_domain(domain)
        is_sub = is_domain_subdomain(domain)
        row = UserDomain(
            user_id=user_id,
            domain=domain,
            registrable_domain=registrable,
            is_subdomain=is_sub,
            note=note,
        )
        self.session.add(row)
        await self.session.flush()
        await self.session.refresh(row)
        return row

    async def lock_owner(self, user_id: int) -> None:
        await self.session.execute(select(User.id).where(User.id == user_id).with_for_update())

    async def add_created(self, user_id: int, domain: str) -> UserDomain | None:
        rows = await self.bulk_add_created(user_id, [domain])
        return rows[0] if rows else None

    async def bulk_add_created(self, user_id: int, domains: Iterable[str]) -> list[UserDomain]:
        values = [
            {
                "user_id": user_id,
                "domain": domain,
                "registrable_domain": get_registrable_domain(domain),
                "is_subdomain": is_domain_subdomain(domain),
            }
            for domain in dict.fromkeys(domains)
        ]
        if not values:
            return []
        result = await self.session.execute(
            pg_insert(UserDomain)
            .values(values)
            .on_conflict_do_nothing(constraint="uq_user_domains_user_domain")
            .returning(UserDomain)
        )
        return list(result.scalars().all())

    async def bulk_add(self, user_id: int, domains: Iterable[str]) -> int:
        """Bulk INSERT в ``user_domains`` с пропуском дублей.

        Используется ``/download`` после превью и подтверждения. Возвращает
        фактическое количество вставленных строк (``ON CONFLICT DO NOTHING``
        отсеет уже добавленные).
        """
        rows = [
            {
                "user_id": user_id,
                "domain": d,
                "registrable_domain": get_registrable_domain(d),
                "is_subdomain": is_domain_subdomain(d),
            }
            for d in domains
        ]
        if not rows:
            return 0
        stmt = (
            pg_insert(UserDomain)
            .values(rows)
            .on_conflict_do_nothing(constraint="uq_user_domains_user_domain")
            .returning(UserDomain.id)
        )
        result = await self.session.execute(stmt)
        return len(result.scalars().all())

    async def bulk_existing_for_user(self, user_id: int, domains: Iterable[str]) -> set[str]:
        """Возвращает множество доменов, уже отслеживаемых пользователем."""
        domains_list = list(domains)
        if not domains_list:
            return set()
        stmt = select(UserDomain.domain).where(
            UserDomain.user_id == user_id,
            UserDomain.domain.in_(domains_list),
        )
        result = await self.session.execute(stmt)
        return set(result.scalars().all())

    async def remove(self, user_id: int, domain: str) -> bool:
        """Удаляет одну запись. Возвращает ``True`` если что-то удалили."""
        stmt = (
            delete(UserDomain)
            .where(UserDomain.user_id == user_id, UserDomain.domain == domain)
            .returning(UserDomain.id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def remove_by_id(self, user_id: int, ud_id: int) -> bool:
        """Удаляет по PK user_domains.id (scoped). Возвращает True если удалено."""
        if not valid_id(ud_id):
            return False
        stmt = (
            delete(UserDomain)
            .where(UserDomain.id == ud_id, UserDomain.user_id == user_id)
            .returning(UserDomain.id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def bulk_remove_by_ids(self, user_id: int, domain_ids: Sequence[int]) -> int:
        """Delete only owned rows, counting actual RETURNING results, including zero."""
        if any(not valid_id(value) for value in domain_ids):
            raise ValueError("invalid domain ids")
        if not domain_ids:
            return 0
        result = await self.session.execute(
            delete(UserDomain)
            .where(UserDomain.user_id == user_id, UserDomain.id.in_(domain_ids))
            .returning(UserDomain.id)
        )
        changed = len(result.scalars().all())
        await self.session.flush()
        return changed

    async def exists(self, user_id: int, domain: str) -> bool:
        """True, если домен уже отслеживается пользователем."""
        stmt = select(UserDomain.id).where(
            UserDomain.user_id == user_id, UserDomain.domain == domain
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def get_for_user(self, user_id: int, domain: str) -> UserDomain | None:
        """Возвращает строку ``user_domains`` для конкретной пары или None.

        Нужна задачам уведомлений: перед send_message проверяем актуальные
        флаги ``notify_*`` и ``last_problem_notified_at`` — на момент рассылки
        пользователь мог уже выключить уведомления.
        """
        stmt = select(UserDomain).where(UserDomain.user_id == user_id, UserDomain.domain == domain)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def mark_problem_notified(self, user_id: int, domain: str, *, at: datetime) -> None:
        """Проставляет ``last_problem_notified_at`` после отправки problem-уведомления."""
        stmt = (
            update(UserDomain)
            .where(and_(UserDomain.user_id == user_id, UserDomain.domain == domain))
            .values(last_problem_notified_at=at)
        )
        await self.session.execute(stmt)

    async def count_by_user(self, user_id: int) -> int:
        """Количество доменов в портфеле."""
        stmt = select(func.count()).select_from(UserDomain).where(UserDomain.user_id == user_id)
        result = await self.session.execute(stmt)
        return int(result.scalar_one())

    async def list_by_user(
        self,
        user_id: int,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> Sequence[UserDomain]:
        """Простой список user_domains пользователя (без JOIN с whois_cache)."""
        stmt = (
            select(UserDomain)
            .where(UserDomain.user_id == user_id)
            .order_by(UserDomain.added_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def iter_all_with_whois(
        self,
        user_id: int,
    ) -> Sequence[tuple[UserDomain, WhoisCache | None]]:
        """Все домены пользователя с WHOIS-кэшем — для экспорта в CSV.

        Без LIMIT/OFFSET: вызывающая сторона должна понимать, что для
        ``MAX_DOMAINS_PER_USER=50_000`` это до 50 тыс. строк.
        """
        stmt = (
            select(UserDomain, WhoisCache)
            .outerjoin(WhoisCache, WhoisCache.domain == UserDomain.registrable_domain)
            .where(UserDomain.user_id == user_id)
            .order_by(
                WhoisCache.expires_at.asc().nulls_last(),
                UserDomain.added_at.desc(),
            )
        )
        result = await self.session.execute(stmt)
        return [(row[0], row[1]) for row in result.all()]

    async def list_with_whois(
        self,
        user_id: int,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> Sequence[tuple[UserDomain, WhoisCache | None]]:
        """Список доменов пользователя с присоединённым кэшем WHOIS.

        Используется для ``/list``: сортировка по ``expires_at ASC NULLS LAST``
        (``docs/commands.md``). Возвращает пары ``(UserDomain, WhoisCache|None)``.
        """
        stmt = (
            select(UserDomain, WhoisCache)
            .outerjoin(WhoisCache, WhoisCache.domain == UserDomain.registrable_domain)
            .where(UserDomain.user_id == user_id)
            .order_by(
                WhoisCache.expires_at.asc().nulls_last(),
                UserDomain.added_at.desc(),
            )
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        # outerjoin делает WhoisCache опциональным на рантайме, но стабы об этом не знают
        return [(row[0], row[1]) for row in result.all()]

    async def list_with_whois_filtered(
        self,
        user_id: int,
        *,
        filter_type: str = "all",
        search_query: str = "",
        limit: int = 50,
        offset: int = 0,
        now: datetime | None = None,
        group_id: int | None = None,
        webapp_filter: str | None = None,
        sort: str = "expiry",
    ) -> tuple[list[tuple[UserDomain, WhoisCache | None]], int]:
        """Версия ``list_with_whois`` с фильтрами + поиском (для ``/list``).

        ``filter_type``:

        - ``"all"``       — все домены пользователя
        - ``"expiring"``  — ``expires_at`` в окне ближайших 30 дней
        - ``"no_data"``   — ``whois_cache.expires_at IS NULL`` (или нет записи)
        - ``"muted"``     — все 4 ``notify_*`` флага выключены
        - ``"critical"``  — ``status &&`` ARRAY критических EPP-кодов
        - ``"expired"``   — ``expires_at < now()``

        ``search_query`` — подстрока имени домена (case-insensitive ILIKE).
        Поиск делается и по punycode-форме, и по unicode-варианту (для
        кириллических доменов: пользователь ищет «пример», находит
        ``xn--e1afmkfd.xn--p1ai``).

        Возвращает ``(rows, total)`` — страница и общее количество под
        фильтром+поиском.
        """
        moment = now if now is not None else datetime.now(tz=UTC)
        in_30 = moment + timedelta(days=30)

        base = (
            select(UserDomain, WhoisCache)
            .outerjoin(WhoisCache, WhoisCache.domain == UserDomain.registrable_domain)
            .where(UserDomain.user_id == user_id)
        )

        if group_id is not None:
            base = base.join(
                UserDomainGroup, UserDomainGroup.user_domain_id == UserDomain.id
            ).where(UserDomainGroup.group_id == group_id)
        if webapp_filter == "crit":
            base = base.where(
                WhoisCache.expires_at >= moment, WhoisCache.expires_at < moment + timedelta(days=7)
            )
        elif webapp_filter == "problem":
            base = base.where(
                WhoisCache.status.bool_op("&&")(["clientHold", "pendingDelete", "redemptionPeriod"])
            )
        elif webapp_filter == "wish":
            base = base.where(false())

        if filter_type == "expiring":
            base = base.where(
                WhoisCache.expires_at.is_not(None),
                WhoisCache.expires_at <= in_30,
                WhoisCache.expires_at >= moment,
            )
        elif filter_type == "no_data":
            base = base.where(WhoisCache.expires_at.is_(None))
        elif filter_type == "muted":
            base = base.where(
                UserDomain.notify_expiry.is_(False),
                UserDomain.notify_ns_change.is_(False),
                UserDomain.notify_registrar_change.is_(False),
                UserDomain.notify_status_change.is_(False),
            )
        elif filter_type == "critical":
            # Postgres array overlap: status && ARRAY['clientHold', ...].
            # Generic ARRAY has no overlap comparator; PostgreSQL && is explicit.
            base = base.where(
                WhoisCache.status.is_not(None),
                WhoisCache.status.bool_op("&&")(list(_CRITICAL_STATUS_CODES)),
            )
        elif filter_type == "expired":
            base = base.where(
                WhoisCache.expires_at.is_not(None),
                WhoisCache.expires_at < moment,
            )
        # else: filter_type=="all" — никаких доп. WHERE.

        if search_query:
            base = base.where(
                or_(_search_clause(search_query), WhoisCache.registrar.ilike(f"%{search_query}%"))
                if group_id is not None
                else _search_clause(search_query)
            )

        # Считаем total отдельным запросом — пагинированный COUNT.
        count_stmt = select(func.count()).select_from(base.subquery())
        total_result = await self.session.execute(count_stmt)
        total = int(total_result.scalar_one())

        ordering: list[Any] = [
            WhoisCache.expires_at.asc().nulls_last(),
            UserDomain.added_at.desc(),
            UserDomain.id,
        ]
        if sort == "name":
            ordering = [UserDomain.domain.asc(), UserDomain.id]
        elif sort == "added":
            ordering = [UserDomain.added_at.desc(), UserDomain.id]
        page_stmt = (
            base.order_by(
                *ordering,
            )
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(page_stmt)
        rows: list[tuple[UserDomain, WhoisCache | None]] = [
            (row[0], row[1]) for row in result.all()
        ]
        return rows, total

    async def get_subscribers_for_domain(self, domain: str) -> Sequence[UserDomain]:
        """Все ``user_domains``-записи для домена (для followup'ов воркера).

        Воркер ``check_domain`` после обновления кэша зовёт этот метод и шлёт
        ``send_change_notice`` подписчикам. Метод НЕ фильтрует по флагам
        уведомлений — это забота вызывающей стороны (разные типы изменений
        смотрят разные флаги).
        """
        stmt = select(UserDomain).where(UserDomain.domain == domain)
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_subscribers_by_registrable(
        self, registrable_domain: str, *, track_subdomains: bool | None = None
    ) -> Sequence[UserDomain]:
        """Подписчики registrable-домена (для subdomain уведомлений, ADR 038).

        Args:
            registrable_domain: Registrable-домен (eTLD+1)
            track_subdomains: Фильтр по ``track_subdomains`` (None — без фильтра)

        Returns:
            Список ``UserDomain`` записей подписчиков
        """
        stmt = select(UserDomain).where(UserDomain.registrable_domain == registrable_domain)
        if track_subdomains is not None:
            stmt = stmt.where(UserDomain.track_subdomains.is_(track_subdomains))
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def toggle_notifications(
        self,
        user_id: int,
        domain: str,
        *,
        enabled: bool,
    ) -> bool:
        """Включает/выключает все 4 типа уведомлений по домену (ADR 015).

        - ``enabled=True``  → возвращаем все флаги к дефолту (см. ADR 012)
        - ``enabled=False`` → выключаем все типы

        Возвращает True, если строка существовала и была обновлена.
        """
        if enabled:
            values: dict[str, Any] = dict(DEFAULT_NOTIFICATION_FLAGS)
        else:
            values = {k: False for k in DEFAULT_NOTIFICATION_FLAGS}
        stmt = (
            update(UserDomain)
            .where(and_(UserDomain.user_id == user_id, UserDomain.domain == domain))
            .values(**values)
            .returning(UserDomain.id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def get_user_stats(self, user_id: int, *, now: datetime | None = None) -> UserDomainStats:
        """Агрегаты для ``/stats``: один SQL-проход по портфелю пользователя.

        Использует FILTER-агрегаты Postgres, чтобы посчитать всё одним запросом
        с ``user_domains LEFT JOIN whois_cache``. ``now`` параметризован для
        тестов.
        """
        moment = now if now is not None else datetime.now(tz=UTC)
        in_7 = moment + timedelta(days=7)
        in_30 = moment + timedelta(days=30)
        in_90 = moment + timedelta(days=90)
        month_ago = moment - timedelta(days=30)

        has_data = WhoisCache.expires_at.is_not(None)
        muted_expr = and_(
            UserDomain.notify_expiry.is_(False),
            UserDomain.notify_ns_change.is_(False),
            UserDomain.notify_registrar_change.is_(False),
            UserDomain.notify_status_change.is_(False),
        )

        stmt = (
            select(
                func.count().label("total"),
                func.count().filter(has_data).label("with_data"),
                func.count()
                .filter(
                    and_(
                        WhoisCache.expires_at.is_not(None),
                        WhoisCache.expires_at <= in_7,
                        WhoisCache.expires_at >= moment,
                    )
                )
                .label("exp_7"),
                func.count()
                .filter(
                    and_(
                        WhoisCache.expires_at.is_not(None),
                        WhoisCache.expires_at <= in_30,
                        WhoisCache.expires_at >= moment,
                    )
                )
                .label("exp_30"),
                func.count()
                .filter(
                    and_(
                        WhoisCache.expires_at.is_not(None),
                        WhoisCache.expires_at <= in_90,
                        WhoisCache.expires_at >= moment,
                    )
                )
                .label("exp_90"),
                func.count().filter(muted_expr).label("muted"),
                func.count().filter(UserDomain.added_at >= month_ago).label("added_month"),
            )
            .select_from(UserDomain)
            .outerjoin(WhoisCache, WhoisCache.domain == UserDomain.registrable_domain)
            .where(UserDomain.user_id == user_id)
        )

        result = await self.session.execute(stmt)
        row = result.one()
        return UserDomainStats(
            total=int(row.total),
            with_data=int(row.with_data),
            expiring_7=int(row.exp_7),
            expiring_30=int(row.exp_30),
            expiring_90=int(row.exp_90),
            muted=int(row.muted),
            added_month=int(row.added_month),
        )

    async def update_notification_settings(
        self,
        user_id: int,
        domain: str,
        /,
        **values: Any,
    ) -> bool:
        """Частичное обновление настроек уведомлений (для конфигуратора).

        Принимает любые поля ``UserDomain``: boolean toggle'ы
        (``notify_*``, ``is_muted``) или ``notify_days: list[int] | None``.
        Неизвестные ключи пробрасываются как SQL-ошибка — намеренно.
        """
        if not values:
            return False
        stmt = (
            update(UserDomain)
            .where(and_(UserDomain.user_id == user_id, UserDomain.domain == domain))
            .values(**values)
            .returning(UserDomain.id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none() is not None


# ---------------------------------------------------------------------------
# Search-helper для /list (Этап 9)
# ---------------------------------------------------------------------------


def _search_clause(query: str) -> Any:
    """ILIKE-условие по domain: ищет и по punycode, и по unicode.

    Для русских доменов пользователь ввёл «пример» — без преобразования
    он не нашёл бы ``xn--e1afmkfd.xn--p1ai``. Поэтому пытаемся получить
    punycode-форму запроса, ищем по обоим вариантам через OR.
    """
    needle = query.strip().lower()
    if not needle:
        # Defensive fallback: пустой поиск возвращает «true»-условие.
        return func.true()
    like_unicode = f"%{from_punycode(needle)}%"
    candidates = [UserDomain.domain.ilike(f"%{needle}%"), UserDomain.domain.ilike(like_unicode)]
    try:
        punycoded = to_punycode(needle)
    except Exception:
        punycoded = ""
    if punycoded and punycoded != needle:
        candidates.append(UserDomain.domain.ilike(f"%{punycoded}%"))
    return or_(*candidates)
