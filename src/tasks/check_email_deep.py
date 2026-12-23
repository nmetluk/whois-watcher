"""ARQ-задача ``check_email_deep``: on-demand углублённый почтовый разбор (ADR 040).

По нажатию кнопки «Глубокий e-mail» (TASK-0041) ставится эта задача.
- Redis-guard ``email_deep_in_progress:<domain>`` — один воркер на домен.
- Вызывает коллекторы из TASK-0038 (fetch_deep_email).
- Успех → UPSERT в ``email_deep_cache`` с коротким TTL.
- Ошибка → update_fail + сохранённое «недоступно».
- Возвращает статус для хэндлера (чтобы ответить пользователю).

Короткий TTL (10 минут) защищает от повторных тяжёлых DNS/HTTP запросов
при быстром повторном нажатии кнопки.
"""

from __future__ import annotations

import logging
from contextlib import suppress
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from aiogram import Bot
from redis.asyncio import Redis as AsyncRedis
from redis.exceptions import RedisError

from src.config.settings import Settings  # for passing dns_nameservers override (TASK-0079)
from src.db.repositories import EmailDeepCacheRepository, EmailIntelCacheRepository
from src.db.session import get_session
from src.email_intel.deep_client import fetch_deep_email
from src.email_intel.deep_types import DeepEmailError, DeepEmailResult
from src.observability import bind_log_context, clear_log_context
from src.services.audit import audit
from src.services.email_mx import ensure_fresh_mx
from src.services.formatters import format_email_deep
from src.services.mx_source import current_mx_source, deep_report_is_fresh
from src.tasks._ondemand import deliver_ondemand_failure
from src.utils.mx_freshness import DEEP_REPORT_MAX_AGE, MX_MAX_AGE, MX_SOURCE_KEY

logger = logging.getLogger(__name__)

_IN_PROGRESS_TTL_SECONDS = 90  # чуть дольше, чем типичный сбор deep (MTA-STS + per-MX DANE)
DEEP_EMAIL_TTL_SECONDS = int(DEEP_REPORT_MAX_AGE.total_seconds())
_RELEASE_LOCK = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
"""


def _in_progress_key(domain: str) -> str:
    return f"email_deep_in_progress:{domain}"


def _serialize_deep_result(result: DeepEmailResult) -> dict[str, Any]:
    """Сериализует DeepEmailResult в JSONB-совместимый dict."""
    return {
        "spf": asdict(result.spf) if result.spf else None,
        "mta_sts": asdict(result.mta_sts) if result.mta_sts else None,
        "tls_rpt": asdict(result.tls_rpt) if result.tls_rpt else None,
        "dane": asdict(result.dane) if result.dane else None,
        "bimi": asdict(result.bimi) if result.bimi else None,
        "is_reachable": result.is_reachable,
    }


async def check_email_deep(
    ctx: dict[str, Any],
    domain: str,
    deliver_chat_id: int | None = None,
    deliver_lang: str | None = None,
) -> dict[str, Any]:
    """ARQ-задача: выполнить deep email сбор для домена (on-demand).

    Args:
        ...
        deliver_chat_id / deliver_lang: TASK-0075 — дослать результат в чат по готовности.
    """
    redis: AsyncRedis[str] = ctx["sync_redis"]

    key = _in_progress_key(domain)
    token = uuid4().hex
    acquired: bool | None = None
    bind_log_context(domain=domain, subsystem="email_deep")
    try:
        # Redis-guard: не запускаем параллельно для одного домена
        acquired = await redis.set(
            key,
            token,
            ex=_IN_PROGRESS_TTL_SECONDS,
            nx=True,
        )
        if not acquired:
            logger.info("Deep email check already in progress for %s", domain)
            return {"status": "already_in_progress", "domain": domain}

        logger.info("Starting deep email collection for %s", domain)

        intel = await ensure_fresh_mx(ctx, domain)
        source = current_mx_source(intel, now=datetime.now(UTC))
        if source is None:
            await deliver_ondemand_failure(
                ctx, deliver_chat_id, deliver_lang, kind="email_mx", domain=domain
            )
            return {"status": "mx_unavailable", "domain": domain}
        # [] is a successful empty observation; None must never trigger DANE
        # against an unknown/stale source.
        mx_hosts = [record.host for record in source.records]

        # TASK-0077: диагностика — какие mx_hosts пришли (пусто → DANE пустой)
        logger.info("check_email_deep mx_hosts=%s for %s", mx_hosts, domain)

        # Передаём mx_hosts → DANE будет работать (закрыт долг из 0039)
        settings: Settings | None = ctx.get("settings")
        result = await fetch_deep_email(domain, mx_hosts=mx_hosts, settings=settings)

        async with get_session() as session:
            repo = EmailDeepCacheRepository(session)
            now = datetime.now(tz=UTC)
            next_check_at = now + timedelta(seconds=DEEP_EMAIL_TTL_SECONDS)

            if isinstance(result, DeepEmailError):
                logger.warning("Deep email collection failed for %s: %s", domain, result.message)
                await repo.update_fail(
                    domain=domain,
                    error=result.message,
                    next_check_at=next_check_at,
                )
                # TASK-0086: on-demand (с кнопки) — сообщить о фейле, а не молчать
                await deliver_ondemand_failure(
                    ctx, deliver_chat_id, deliver_lang, kind="email_deep", domain=domain
                )
                return {
                    "status": "error",
                    "domain": domain,
                    "error_type": result.error_type,
                    "message": result.message,
                }

            # Успех — сериализуем и upsert
            data = _serialize_deep_result(result)
            current = await EmailIntelCacheRepository(session).get_for_update(domain)
            accepted = current_mx_source(current, now=now)
            if (
                accepted is None
                or source.canonical_records() != accepted.canonical_records()
                or not source.observed_at <= now < source.observed_at + MX_MAX_AGE
            ):
                await deliver_ondemand_failure(
                    ctx, deliver_chat_id, deliver_lang, kind="email_mx", domain=domain
                )
                return {"status": "mx_unavailable", "domain": domain}
            data["dane"] = {**(data["dane"] or {}), MX_SOURCE_KEY: source.model_dump(mode="json")}
            await repo.upsert(
                domain,
                spf=data["spf"],
                mta_sts=data["mta_sts"],
                tls_rpt=data["tls_rpt"],
                dane=data["dane"],
                bimi=data["bimi"],
                fetched_at=now,
                next_check_at=next_check_at,
                is_reachable=True,
                fail_count=0,
                last_error=None,
            )

            logger.info(
                "Deep email collection completed for %s (spf=%s, mta_sts=%s, bimi=%s)",
                domain,
                "ok" if data["spf"] else "none",
                "ok" if data["mta_sts"] else "none",
                "ok" if data["bimi"] else "none",
            )

            # TASK-0075: доставка результата on-demand (кнопка с карточки /whois)
            if deliver_chat_id:
                bot: Bot = ctx.get("bot")  # type: ignore[assignment]
                if bot:
                    try:
                        async with get_session() as session:
                            repo = EmailDeepCacheRepository(session)
                            cache = await repo.get(domain)
                        if deep_report_is_fresh(cache, current, now=datetime.now(UTC)):
                            assert cache is not None
                            text = format_email_deep(cache, lang=deliver_lang or "ru")
                            await bot.send_message(deliver_chat_id, text)
                            logger.info(
                                "Delivered on-demand deep-email result to chat %s for %s",
                                deliver_chat_id,
                                domain,
                            )
                    except Exception as deliver_exc:
                        logger.warning(
                            "Failed to deliver deep-email result to %s: %s",
                            deliver_chat_id,
                            deliver_exc,
                        )

            return {
                "status": "success",
                "domain": domain,
                "fetched_at": now.isoformat(),
                "next_check_at": next_check_at.isoformat(),
            }

    except Exception as exc:
        logger.exception("Unexpected error in check_email_deep for %s", domain)
        with suppress(Exception):  # pragma: no cover
            await audit(
                level="error",
                category="task_failure",
                message="check_email_deep failed",
                actor="system",
                context={
                    "task": "check_email_deep",
                    "domain": domain,
                    "error": str(exc),
                },
            )
        # TASK-0086: и при неожиданном падении тоже сообщаем кликнувшему
        await deliver_ondemand_failure(
            ctx, deliver_chat_id, deliver_lang, kind="email_deep", domain=domain
        )
        return {
            "status": "internal_error",
            "domain": domain,
            "error": str(exc),
        }
    finally:
        try:
            if acquired:
                # The lease may have expired while collecting. Release only this invocation's key.
                await redis.eval(  # type: ignore[no-untyped-call]  # redis-py Lua API is untyped.
                    _RELEASE_LOCK, 1, key, token
                )
        except RedisError:
            # Keep the task's original outcome. Redis still expires the lease.
            logger.warning("Failed to release deep email lock for %s", domain)
        finally:
            clear_log_context()


__all__ = ["DEEP_EMAIL_TTL_SECONDS", "check_email_deep"]
