"""ARQ-задача ``check_domain``: одиночная проверка домена.

Зовётся из:

- ``scheduler_tick`` (cron каждые 5 мин)
- ``WhoisFacade.enqueue_check`` (когда пользователь добавил неизвестный домен)

Что делает:

1. Берёт Redis-флаг ``check_in_progress:<domain>`` (TTL 60с). Если уже стоит —
   другой воркер уже занят этим доменом, выходим.
2. ``lookup_domain``.
3. На ``WhoisError`` — ``update_fail``, пересчитываем ``next_check_at`` через
   ``calculate_retry_after_failure``; при ``fail_count >= порога`` и старом
   ``last_successful_fetch_at`` — enqueue ``send_problem_notice``.
4. На ``WhoisData`` — UPSERT в ``whois_cache`` всех новых полей + ``fail_count=0``,
   ``next_check_at`` через ``calculate_next_check``. Сравниваем со старыми
   через ``compute_diff`` и enqueue ``send_change_notice`` подписчикам.
5. После успешной записи — если в Redis есть ``pending_add_followup:<domain>``
   с original hints, проверяем текущую subscription и шлём followup (это путь после ``/add`` нового
   домена).
6. В ``finally`` снимаем флаг ``check_in_progress``.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from aiogram import Bot
from redis.asyncio import Redis as AsyncRedis

from src.config.limits import Limits, get_limits
from src.config.settings import Settings
from src.db.models import UserDomain, WhoisCache
from src.db.repositories import DomainRepository, UserRepository, WhoisCacheRepository
from src.db.repositories.domain_history import DomainHistoryRepository
from src.db.repositories.observations import ObservationRepository
from src.db.repositories.whois_intents import Receipt, WhoisIntentRepository
from src.db.session import get_session
from src.domain_history.order import ObservationToken
from src.domain_history.whois import drafts as whois_history_drafts
from src.locales import t
from src.observability import bind_log_context, clear_log_context
from src.services.domain_history_publish import publish_history
from src.services.formatters import format_whois_response
from src.services.pending_followups import followup_key, parse_hint
from src.services.whois_facade import _cache_to_data
from src.utils.domains import registrable_domain
from src.utils.idn import from_punycode
from src.whois.client import lookup_domain
from src.whois.diff import WhoisDiff, compute_diff
from src.whois.scheduler import calculate_next_check, calculate_retry_after_failure
from src.whois.types import WhoisContact, WhoisData, WhoisError


def _serialize_contacts(contacts: list[WhoisContact]) -> list[dict[str, Any]]:
    """Сериализует ``WhoisContact[]`` в JSON-совместимый список для JSONB-колонки.

    Формат — стабильный (один к одному с полями ``WhoisContact``); при чтении
    из БД восстанавливается через ``_cache_to_data`` в whois_facade.
    """
    return [
        {
            "role": c.role,
            "name": c.name,
            "organization": c.organization,
            "email": c.email,
            "phone": c.phone,
            "country": c.country,
            "is_redacted": bool(c.is_redacted),
        }
        for c in contacts
    ]


logger = logging.getLogger(__name__)


# TTL Redis-флага «эта проверка уже идёт». На случай зависания соседнего
# воркера он автоматически отвалится через минуту.
_IN_PROGRESS_TTL_SECONDS = 60
# Сколько времени (после успешного ``/add`` нового домена) держим pending-followup'ы.
_PENDING_FOLLOWUP_TTL_SECONDS = 600


def _in_progress_key(domain: str) -> str:
    return f"check_in_progress:{domain}"


def _pending_followup_key(domain: str) -> str:
    return followup_key(domain)


async def check_domain(ctx: dict[str, Any], domain: str, *, receipt: Receipt | None = None) -> None:
    """ARQ-задача: проверить один домен и обновить кэш."""
    redis: AsyncRedis[str] = ctx["sync_redis"]
    bot: Bot = ctx["bot"]

    # Контекст для логов: имя домена попадёт во все структуры внутри таски,
    # включая «глубокие» logger.exception() из вложенных функций.
    bind_log_context(domain=domain)
    try:
        # 1. Защита от параллельных проверок одного домена.
        lock_token = uuid4().hex
        acquired = await redis.set(
            _in_progress_key(domain), lock_token, ex=_IN_PROGRESS_TTL_SECONDS, nx=True
        )
        if not acquired:
            logger.debug("check_domain skipped (already in progress): %s", domain)
            return

        try:
            async with get_session() as session:
                token = await ObservationRepository(session).reserve("whois", domain)
            # 2. Live-lookup.
            result = await lookup_domain(domain)

            if isinstance(result, WhoisError):
                await _handle_failure(domain, result, ctx, receipt=receipt, token=token)
                return

            await _handle_success(domain, result, ctx, bot, receipt=receipt, token=token)
        finally:
            await redis.eval(  # type: ignore[no-untyped-call]
                "if redis.call('GET',KEYS[1])==ARGV[1] then return redis.call('DEL',KEYS[1]) else return 0 end",
                1,
                _in_progress_key(domain),
                lock_token,
            )
    finally:
        clear_log_context()


# ---------------------------------------------------------------------------
# Ветка успеха
# ---------------------------------------------------------------------------


async def _handle_success(
    domain: str,
    new_data: WhoisData,
    ctx: dict[str, Any],
    bot: Bot,
    *,
    receipt: Receipt | None = None,
    token: ObservationToken,
) -> None:
    """UPSERT в кэш, diff, постановка уведомлений, followup, wishlist-trigger."""
    now = datetime.now(tz=UTC)

    # Прочитаем подписчиков: нужны для diff-рассылки и для определения TTL.
    # После ADR 039 подписчики разделяются на tracking (user_domains) и wishlist.
    async with get_session() as session:
        from src.db.repositories import WishlistRepository

        domain_repo = DomainRepository(session)
        wishlist_repo = WishlistRepository(session)

        subscribers = await domain_repo.get_subscribers_for_domain(domain)
        wishlist_subscribers = await wishlist_repo.get_subscribers_for_domain(domain)

    # Если есть только wishlist-подписчики (без tracking) → 24h TTL.
    # Иначе — adaptive TTL по expires_at (tracking имеет приоритет).
    only_wishlist = bool(wishlist_subscribers) and not bool(subscribers)
    next_check = calculate_next_check(
        new_data.expires_at,
        now=now,
        is_wishlist=only_wishlist,
    )

    registrant = new_data.registrant
    fields: dict[str, Any] = {
        "expires_at": new_data.expires_at,
        "created_at_registrar": new_data.created_at,
        "updated_at_registrar": new_data.updated_at,
        "registrar": new_data.registrar,
        "status": new_data.status or None,
        "name_servers": new_data.name_servers or None,
        "raw_data": new_data.raw_data or None,
        "registrant_name": registrant.name if registrant else None,
        "registrant_org": registrant.organization if registrant else None,
        "registrant_country": registrant.country if registrant else None,
        "registrant_email": registrant.email if registrant else None,
        "registrant_is_redacted": bool(registrant.is_redacted) if registrant else False,
        "contacts_data": _serialize_contacts(new_data.contacts) if new_data.contacts else None,
        "fetched_at": now,
        "last_successful_fetch_at": now,
        "last_result_code": "ok",
        "next_check_at": next_check,
        "fail_count": 0,
        "last_error": None,
    }

    settings: Settings | None = ctx.get("settings")
    limits: Limits = ctx.get("limits") or get_limits()
    enabled = settings is not None and settings.domain_history_enabled
    pending = []
    async with get_session() as session:
        history = DomainHistoryRepository(session)
        history_subscriptions = await history.lock_subscriptions(token) if enabled else []
        cache_repo = WhoisCacheRepository(session)
        intents = WhoisIntentRepository(session)
        current = await intents.lock_receipt(receipt) if receipt is not None else None
        if receipt is not None and current is None:
            return
        order = ObservationRepository(session)
        existing = await order.lock_current(token)
        if existing is None:
            return
        if not isinstance(existing, WhoisCache):
            raise ValueError("whois_observation_cache")
        old_data = _cache_to_data(existing, domain)
        diff = compute_diff(old_data if old_data.is_registered else None, new_data)
        drafts = whois_history_drafts(existing, new_data, diff, limits) if enabled else []
        order.mark_accepted(existing, token)
        await cache_repo.upsert(domain, **fields)
        if enabled:
            pending = await history.stage(
                token, history_subscriptions, drafts, detected_at=now, source=new_data.source
            )
        if current is not None:
            await intents.complete(current, success=True)
    if enabled:
        await publish_history(ctx.get("redis"), pending)

    # old_data.is_registered=False означает, что в кэше была placeholder-запись
    # (создана через ``DomainService.add_for_user`` при ``/add`` до первого
    # успешного fetch'а), а не настоящие данные. В этом случае не считаем
    # переход NULL → реальные значения «изменением» — иначе сразу после /add
    # пользователь получает фейковые «registrar changed»/«expires_at changed».
    if not enabled and diff.has_any_changes and old_data.is_registered:
        await _enqueue_change_notices(domain, diff, ctx)

    # Wishlist (Этап 9): зарегистрированный → освободился → уведомить.
    # Триггер только при явном переходе (old.is_registered=True → new=False),
    # чтобы при добавлении в wishlist уже свободного домена не было ложного
    # «домен освободился».
    if old_data is not None and old_data.is_registered and not new_data.is_registered:
        await _enqueue_wishlist_notices(domain, ctx, subscribers)

    # Followup для тех, кто только что сделал /add и ждёт первого ответа.
    await _flush_pending_followups(domain, new_data, ctx, bot, fetched_at=now)


async def _enqueue_wishlist_notices(
    domain: str,
    ctx: dict[str, Any],
    subscribers: Iterable[UserDomain],
) -> None:
    """Шлём ``send_wishlist_available_notice`` всем wishlist-подписчикам.

    Сам task удаляет wishlist-запись после успешной отправки — так
    реализована «одноразовость» уведомления.
    """
    from arq import ArqRedis

    arq_redis: ArqRedis = ctx["redis"]

    # Берём wishlist-подписчиков из отдельной таблицы (ADR 039)
    async with get_session() as session:
        from src.db.repositories import WishlistRepository

        wishlist_subscribers = await WishlistRepository(session).get_subscribers_for_domain(domain)

    for sub in wishlist_subscribers:
        await arq_redis.enqueue_job("send_wishlist_available_notice", sub.user_id, sub.domain)


async def _enqueue_change_notices(
    domain: str,
    diff: WhoisDiff,
    ctx: dict[str, Any],
) -> None:
    """Подбор подписчиков и постановка ``send_change_notice`` по типам diff'а."""
    from arq import ArqRedis

    arq_redis: ArqRedis = ctx["redis"]
    async with get_session() as session:
        domain_repo = DomainRepository(session)
        subscribers = await domain_repo.get_subscribers_for_domain(domain)

    pairs: list[tuple[str, bool, object, object]] = []
    if diff.expires_at_changed:
        pairs.append(
            (
                "expires_at",
                True,
                diff.old_values.get("expires_at"),
                diff.new_values.get("expires_at"),
            )
        )
    if diff.registrar_changed:
        pairs.append(
            ("registrar", True, diff.old_values.get("registrar"), diff.new_values.get("registrar"))
        )
    if diff.name_servers_changed:
        pairs.append(
            ("ns", True, diff.old_values.get("name_servers"), diff.new_values.get("name_servers"))
        )
    if diff.status_changed:
        pairs.append(("status", True, diff.old_values.get("status"), diff.new_values.get("status")))
    if diff.registrant_changed:
        pairs.append(
            (
                "registrant",
                True,
                diff.old_values.get("registrant_org"),
                diff.new_values.get("registrant_org"),
            )
        )
    if diff.registrant_privacy_changed:
        # Old → new: если old был publicly-known, а new скрыт → privacy_hidden.
        # Если old скрыт, а new — конкретное лицо/организация → privacy_revealed.
        # Сигнал берём из соответствия old/new значениям registrant_org:
        # пустое после ранее непустого = скрыли, наоборот = раскрыли.
        old_val = diff.old_values.get("registrant_org")
        new_val = diff.new_values.get("registrant_org")
        if old_val and not new_val:
            change_type = "registrant_privacy_hidden"
        elif new_val and not old_val:
            change_type = "registrant_privacy_revealed"
        else:
            change_type = "registrant"  # неоднозначно — общий шаблон
        pairs.append((change_type, True, old_val, new_val))

    for sub in subscribers:
        for change_type, flag_default, old_val, new_val in pairs:
            if not _is_user_subscribed_to(sub, change_type, flag_default):
                continue
            await arq_redis.enqueue_job(
                "send_change_notice",
                sub.user_id,
                domain,
                change_type,
                old_val,
                new_val,
            )


def _is_user_subscribed_to(sub: UserDomain, change_type: str, _default: bool) -> bool:
    """Маппинг типа diff'а на ``UserDomain.notify_*`` флаги (ADR 029).

    Этап 11: ``is_muted`` — kill-switch, гасит всё; registrant получил
    собственный toggle ``notify_registrant_change`` (раньше шёл через
    ``notify_registrar_change``).
    """
    if sub.is_muted:
        return False
    if change_type == "expires_at":
        return bool(sub.notify_expiry)
    if change_type == "ns":
        return bool(sub.notify_ns_change)
    if change_type == "registrar":
        return bool(sub.notify_registrar_change)
    if change_type == "status":
        return bool(sub.notify_status_change)
    if change_type in (
        "registrant",
        "registrant_privacy_revealed",
        "registrant_privacy_hidden",
    ):
        return bool(sub.notify_registrant_change)
    return False


async def _flush_pending_followups(
    domain: str,
    data: WhoisData,
    ctx: dict[str, Any],
    bot: Bot,
    *,
    fetched_at: datetime | None = None,
) -> None:
    """Drain transient original hints; recheck current ownership before each send.

    Legacy integer members identify only the key's domain, never guessed children.
    Existing direct original-domain keys remain readable when that domain is flushed.
    """
    redis: AsyncRedis[str] = ctx["sync_redis"]
    key = _pending_followup_key(domain)
    try:
        members = await redis.smembers(key)
        if not members:
            return
        # Remove exactly this snapshot: concurrent later SADDs are not deleted wholesale.
        await redis.srem(key, *members)
        hints = {hint for raw in members if (hint := parse_hint(raw, domain)) is not None}
        async with get_session() as session:
            users = {
                u.id: u
                for u in await UserRepository(session).get_by_ids(
                    sorted({hint.user_id for hint in hints})
                )
            }
        for hint in sorted(hints, key=lambda value: (value.user_id, value.original)):
            user = users.get(hint.user_id)
            if user is None:
                continue
            async with get_session() as session:
                subscription = await DomainRepository(session).get_for_user(
                    hint.user_id, hint.original
                )
            if subscription is None or subscription.registrable_domain != registrable_domain(
                domain
            ):
                continue
            try:
                body = format_whois_response(
                    data,
                    lang=user.language,
                    fetched_at=fetched_at,
                    show_source=fetched_at is not None,
                )
                if hint.original != data.domain:
                    body = (
                        t(
                            "commands.whois.subdomain_banner",
                            user.language,
                            subdomain=from_punycode(hint.original),
                            parent=from_punycode(data.domain),
                        )
                        + "\n\n"
                        + body
                    )
                await bot.send_message(chat_id=user.telegram_id, text=body)
            except Exception:
                logger.warning("optional_followup_delivery_unavailable")
    except Exception:
        logger.warning("optional_followup_unavailable")


# ---------------------------------------------------------------------------
# Ветка ошибки
# ---------------------------------------------------------------------------


async def _handle_failure(
    domain: str,
    error: WhoisError,
    ctx: dict[str, Any],
    *,
    receipt: Receipt | None = None,
    token: ObservationToken,
) -> None:
    """UPDATE fail_count + next_check_at; при долгих проблемах — notify."""
    from arq import ArqRedis

    arq_redis: ArqRedis = ctx["redis"]
    now = datetime.now(tz=UTC)

    settings: Settings | None = ctx.get("settings")
    limits: Limits = ctx.get("limits") or get_limits()
    enabled = settings is not None and settings.domain_history_enabled
    async with get_session() as session:
        if enabled:
            # Keep the same UD→batch→intent→cache order for failed observations too.
            await DomainHistoryRepository(session).lock_subscriptions(token)
        cache_repo = WhoisCacheRepository(session)
        intents = WhoisIntentRepository(session)
        current = await intents.lock_receipt(receipt) if receipt is not None else None
        if receipt is not None and current is None:
            return
        order = ObservationRepository(session)
        existing = await order.lock_current(token)
        if existing is None:
            return
        if not isinstance(existing, WhoisCache):
            raise ValueError("whois_observation_cache")
        order.mark_accepted(existing, token)
        fail_count = (existing.fail_count if existing is not None else 0) + 1
        next_check = calculate_retry_after_failure(fail_count, now=now)
        await cache_repo.update_fail(
            domain,
            error.message,
            next_check_at=next_check,
            result_code=error.error_type,
            attempted_at=now,
        )
        if current is not None:
            await intents.complete(current, success=False)

    if existing is not None and _should_notify_problem(existing, fail_count, now, limits):
        async with get_session() as session:
            domain_repo = DomainRepository(session)
            subscribers = await domain_repo.get_subscribers_for_domain(domain)
        for sub in subscribers:
            await arq_redis.enqueue_job("send_problem_notice", sub.user_id, domain)


def _should_notify_problem(
    cache: WhoisCache,
    fail_count: int,
    now: datetime,
    limits: Any,
) -> bool:
    """True, если порог провалов превышен и последний успех был давно."""
    threshold = int(getattr(limits, "fail_threshold_for_user_notice", 5))
    cooldown_days = int(getattr(limits, "problem_notify_cooldown_days", 7))
    if fail_count < threshold:
        return False
    last_ok = cache.last_successful_fetch_at
    if last_ok is None:
        return False
    return now - last_ok >= timedelta(days=cooldown_days)


__all__ = ["check_domain"]
