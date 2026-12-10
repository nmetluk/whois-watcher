"""``DomainService`` — бизнес-логика ``/add``, ``/rmv``, ``/list``.

Хэндлеры зовут только эти методы. Внутри:

- нормализация и валидация домена (через ``utils.idn`` и ``bot.validators``)
- проверка лимитов
- работа с репозиториями ``UserDomain`` / ``WhoisCache``
- durable intent фоновой проверки, если в общем кэше нет срока

Никаких аиограм-объектов, Redis RPC или сетевых запросов в mutation path —
подписка/cache/intent сохраняются в одной транзакции.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence

import idna

from src.bot.validators import is_valid_domain
from src.config.limits import Limits
from src.db.repositories import DomainRepository, WhoisCacheRepository
from src.db.repositories.whois_intents import IntentSource, WhoisIntentRepository
from src.services.results import (
    AddDomainResult,
    AddStatus,
    BatchAddResult,
    FacadeResult,
    ListFilter,
    ListPage,
    RemoveDomainResult,
)
from src.services.whois_facade import WhoisFacade
from src.utils.domains import registrable_domain as get_registrable_domain
from src.utils.idn import normalize_domain
from src.whois.types import WhoisData

logger = logging.getLogger(__name__)


class WhoisIntentConfigurationError(Exception):
    """Required durable writer dependencies are not configured."""


class DomainService:
    """Бизнес-логика управления портфелем доменов пользователя."""

    def __init__(
        self,
        *,
        domain_repo: DomainRepository,
        cache_repo: WhoisCacheRepository,
        facade: WhoisFacade,
        limits: Limits,
        intents: WhoisIntentRepository | None = None,
        source: IntentSource = "bot_add",
    ) -> None:
        self._domains = domain_repo
        self._cache = cache_repo
        self._facade = facade
        self._limits = limits
        self._intents = intents
        self._source = source

    # ------------------------------------------------------------------
    # /add
    # ------------------------------------------------------------------
    async def add_for_user(
        self,
        *,
        user_id: int,
        notify_days: list[int],
        domain_input: str,
    ) -> AddDomainResult:
        """Добавляет домен в портфель пользователя.

        ``notify_days`` — текущие дни напоминаний пользователя (для UI).
        Сам по себе сервис их не использует, кроме как для возврата label'а
        в результате.
        """
        normalized, valid = _validated_add_domain(domain_input)
        if not valid:
            return AddDomainResult(status="invalid_domain", normalized_domain=normalized)

        # WHOIS-операции работаем по registrable-домену (eTLD+1)
        registrable = get_registrable_domain(normalized)

        # Проверка дубля (wishlist не учитывается — независимые списки, ADR 039)
        existing = await self._domains.get_for_user(user_id, normalized)
        if existing is not None:
            # Уже tracked
            cached = await self._cache.get(registrable)
            return AddDomainResult(
                status="already_tracked",
                normalized_domain=normalized,
                whois_data=_cache_to_data(cached, normalized) if cached else None,
                notify_days_label=_format_days(notify_days),
            )

        if self._intents is None or not self._facade.queue_configured:
            raise WhoisIntentConfigurationError("queue_unavailable")
        await self._domains.lock_owner(user_id)
        # Recheck after the per-user lock, before quota, for concurrent duplicates.
        if await self._domains.get_for_user(user_id, normalized) is not None:
            cached = await self._cache.get(registrable)
            return AddDomainResult(
                status="already_tracked",
                normalized_domain=normalized,
                whois_data=_cache_to_data(cached, normalized) if cached else None,
                notify_days_label=_format_days(notify_days),
            )

        # Лимит ограничивает только новые записи, не повторное добавление.
        current_count = await self._domains.count_by_user(user_id)
        if current_count >= self._limits.max_domains_per_user:
            return AddDomainResult(
                status="limit_reached",
                normalized_domain=normalized,
                limit=self._limits.max_domains_per_user,
            )

        # Вставка в user_domains.
        created = await self._domains.add_created(user_id, normalized)
        if created is None:
            cached = await self._cache.get(registrable)
            return AddDomainResult(
                status="already_tracked",
                normalized_domain=normalized,
                whois_data=_cache_to_data(cached, normalized) if cached else None,
                notify_days_label=_format_days(notify_days),
            )

        # Что насчёт общего кэша? Ищем по registrable-домену.
        cached = await self._cache.get(registrable)
        if cached is not None and cached.expires_at is not None:
            return AddDomainResult(
                status="added",
                normalized_domain=normalized,
                whois_data=_cache_to_data(cached, normalized),
                notify_days_label=_format_days(notify_days),
            )

        # Кэша нет — заводим строку и ставим задачу по registrable.
        await self._cache.upsert(registrable)  # пустая строка с PK
        await self._intents.stage_created(created, self._source)
        return AddDomainResult(
            status="added_pending",
            normalized_domain=normalized,
            notify_days_label=_format_days(notify_days),
        )

    async def add_many_for_user(
        self, *, user_id: int, domain_inputs: Sequence[str]
    ) -> list[BatchAddResult]:
        """Bounded import path, same validation/quota/cache policy, one owner lock/count.

        No commit or Redis RPC: every chunk shares the caller's mutation session.
        Results retain input order; PostgreSQL RETURNING order is never relied on.
        """
        prepared = [_validated_add_domain(value) for value in domain_inputs]
        results = [BatchAddResult(name, "invalid_domain") for name, _ in prepared]
        valid_inputs = [(i, name) for i, (name, valid) in enumerate(prepared) if valid]
        if not valid_inputs:
            return results
        if self._intents is None or not self._facade.queue_configured:
            raise WhoisIntentConfigurationError("queue_unavailable")
        await self._domains.lock_owner(user_id)
        occupied = await self._domains.count_by_user(user_id)
        chunk_size = self._limits.webapp_import_chunk_size
        for offset in range(0, len(valid_inputs), chunk_size):
            chunk = valid_inputs[offset : offset + chunk_size]
            names = list(dict.fromkeys(name for _, name in chunk))
            existing = await self._domains.bulk_existing_for_user(user_id, names)
            candidates = [name for name in names if name not in existing]
            selected = candidates[: max(0, self._limits.max_domains_per_user - occupied)]
            selected_set = set(selected)
            created = await self._domains.bulk_add_created(user_id, selected) if selected else []
            by_name = {row.domain: row for row in created}
            if any(row.user_id != user_id or row.domain not in selected_set for row in created):
                raise ValueError("invalid_created_rows")
            # Missing RETURNING rows are concurrent same-owner conflicts, not creations.
            occupied += len(selected)
            parents = list(dict.fromkeys(row.registrable_domain for row in created))
            warm = await self._cache.warm_targets(parents) if parents else set()
            cold = [
                by_name[name]
                for name in selected
                if name in by_name and by_name[name].registrable_domain not in warm
            ]
            if cold:
                await self._cache.bulk_ensure(
                    list(dict.fromkeys(row.registrable_domain for row in cold))
                )
                await self._intents.stage_tracked_many(cold, self._source)
            handled: set[str] = set()
            for index, name in chunk:
                if name in existing or (name in handled and name in selected_set):
                    status: AddStatus = "already_tracked"
                elif name not in selected_set:
                    status = "limit_reached"
                elif name not in by_name:
                    status = "already_tracked"
                else:
                    status = (
                        "added" if by_name[name].registrable_domain in warm else "added_pending"
                    )
                results[index] = BatchAddResult(name, status)
                handled.add(name)
        return results

    # ------------------------------------------------------------------
    # /rmv
    # ------------------------------------------------------------------
    async def remove_for_user(
        self,
        *,
        user_id: int,
        domain_input: str,
    ) -> RemoveDomainResult:
        """Удаляет домен из портфеля пользователя.

        ``whois_cache``-запись НЕ трогаем (ADR 020): её подхватит сборщик
        мусора, если ни у кого больше нет этого домена.
        """
        try:
            normalized = normalize_domain(domain_input)
        except (idna.IDNAError, ValueError, UnicodeError):
            return RemoveDomainResult(status="invalid_domain")
        if not is_valid_domain(normalized):
            return RemoveDomainResult(status="invalid_domain", normalized_domain=normalized)

        removed = await self._domains.remove(user_id, normalized)
        return RemoveDomainResult(
            status="removed" if removed else "not_tracked",
            normalized_domain=normalized,
        )

    # ------------------------------------------------------------------
    # /list
    # ------------------------------------------------------------------
    async def list_for_user(
        self,
        *,
        user_id: int,
        page: int = 0,
        page_size: int = 50,
        filter_type: ListFilter = "all",
        search_query: str = "",
    ) -> ListPage:
        """Страница списка доменов с фильтром, поиском и пагинацией."""
        page = max(0, page)
        page_size = max(1, page_size)
        rows, total = await self._domains.list_with_whois_filtered(
            user_id,
            filter_type=filter_type,
            search_query=search_query,
            limit=page_size,
            offset=page * page_size,
        )
        return ListPage(
            rows=list(rows),
            total=total,
            page=page,
            page_size=page_size,
            filter_type=filter_type,
            search_query=search_query,
        )

    # ------------------------------------------------------------------
    # /whois — переиспользует фасад напрямую
    # ------------------------------------------------------------------
    async def lookup_for_user(
        self,
        domain_input: str,
        *,
        force_refresh: bool = False,
    ) -> FacadeResult:
        """Делегирует в ``WhoisFacade.get_or_fetch`` с предварительной нормализацией.

        WHOIS-данные запрашиваются по registrable-домену (eTLD+1), чтобы
        поддомены наследовали данные родителя.
        """
        try:
            normalized = normalize_domain(domain_input)
        except (idna.IDNAError, ValueError, UnicodeError):
            from src.whois.types import WhoisError

            return FacadeResult(
                error=WhoisError(
                    domain=domain_input, error_type="parse_error", message="invalid domain"
                )
            )
        # WHOIS по registrable-домену
        registrable = get_registrable_domain(normalized)
        return await self._facade.get_or_fetch(registrable, force_refresh=force_refresh)


# ---------------------------------------------------------------------------
# Внутреннее
# ---------------------------------------------------------------------------


def _format_days(days: list[int]) -> str:
    """``[30, 7, 1]`` → ``"30, 7, 1"`` (порядок сохраняем)."""
    return ", ".join(str(d) for d in days) if days else "—"


def _cache_to_data(cache: object | None, domain: str) -> WhoisData | None:
    """Делегат в фасадный конвертер — отдельно, чтобы не плодить импорты в хэндлерах."""
    if cache is None:
        return None
    from src.services.whois_facade import _cache_to_data as _impl

    return _impl(cache, domain)


def _validated_add_domain(value: str) -> tuple[str, bool]:
    """Shared single/batch validation; offline IDN/PSL rules stay in one place."""
    try:
        normalized = normalize_domain(value)
    except (idna.IDNAError, ValueError, UnicodeError):
        return "", False
    return normalized, is_valid_domain(normalized)
