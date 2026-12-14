"""Versioned history transport identity and bounded retention; never delegates legacy senders."""

import asyncio
from contextlib import suppress
from typing import Any
from uuid import UUID

import structlog
from aiogram import Bot
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import Message

from src.config.limits import Limits, get_limits
from src.db.repositories.domain_history import DomainHistoryRepository, SendAttempt
from src.db.repositories.notifications import NotificationRepository
from src.db.repositories.users import UserRepository
from src.db.session import get_session
from src.domain_history.vocabulary import HISTORY_JOB_PREFIX
from src.services.formatters_history import format_history_notice

log = structlog.get_logger(__name__)


def notification_type(attempt: SendAttempt) -> str:
    event = attempt.item.event
    if event.subsystem == "whois":
        return {
            "expires_at": "expiry_change",
            "registrar": "registrar_change",
            "ns": "ns_change",
            "status": "status_change",
            "registrant_changed": "registrant_change",
            "privacy_changed": "registrant_change",
        }[event.kind]
    if event.subsystem == "ssl":
        if event.kind == "certificate_changed":
            changed = attempt.payload.context.values.changed_keys
            if not changed or len(set(changed)) != len(changed):
                raise ValueError("history_ssl_change_identity")
            return "ssl_issuer_change" if "issuer" in changed else "ssl_not_after_change"
        return "ssl_unreachable" if event.kind == "became_unreachable" else "ssl_reachable"
    suffix = {
        "a_changed": "a_change",
        "aaaa_changed": "aaaa_change",
        "ns_changed": "ns_change",
        "ns_mismatch_detected": "ns_mismatch_detected",
        "ns_mismatch_resolved": "ns_mismatch_resolved",
        "mx_changed": "mx_change",
        "spf_changed": "spf_change",
        "dmarc_changed": "dmarc_change",
        "dkim_changed": "dkim_change",
        "became_unreachable": "unreachable",
        "became_reachable": "reachable",
    }[event.kind]
    return event.subsystem + "_" + suffix


async def _unknown(attempt: SendAttempt, code: str) -> None:
    async with get_session() as session:
        await DomainHistoryRepository(session).finish_send(
            attempt.item.recipient.id, attempt.attempt_token, unknown=code
        )


async def send_domain_history_notice_v1(ctx: dict[str, Any], recipient_id: str) -> None:
    """One stable recipient ID; retries after an ambiguous send never replay the wire."""
    if not isinstance(recipient_id, str):
        raise ValueError("history_job_identity")
    try:
        identity = UUID(recipient_id)
    except ValueError:
        raise ValueError("history_job_identity") from None
    if str(identity) != recipient_id or ctx.get("job_id") != HISTORY_JOB_PREFIX + recipient_id:
        raise ValueError("history_job_identity")
    async with get_session() as session:
        attempt = await DomainHistoryRepository(session).begin_send(identity)
    # The preceding context COMMIT must be confirmed before a Bot call.
    if attempt is None:
        return
    try:
        notice_type = notification_type(attempt)
        body = format_history_notice(
            attempt.item.original_domain,
            attempt.item.event.target_domain,
            attempt.item.event.subsystem,
            attempt.item.event.kind,
            attempt.payload,
            attempt.item.event.detected_at,
            lang=attempt.user.language,
            timezone=attempt.user.timezone,
        )
        from src.bot.keyboards import history_notification

        keyboard = history_notification(attempt.item.original_domain, lang=attempt.user.language)
    except asyncio.CancelledError:
        with suppress(BaseException):
            await _unknown(attempt, "cancelled")
        raise
    except Exception:
        with suppress(BaseException):
            await _unknown(attempt, "local_render_error")
        raise
    bot: Bot = ctx["bot"]
    try:
        message = await bot.send_message(
            chat_id=attempt.user.telegram_id,
            text=body,
            reply_markup=keyboard,
            parse_mode=ParseMode.HTML,
        )
        if not isinstance(message, Message):
            raise ValueError("history_message_response")
    except (TelegramForbiddenError, TelegramBadRequest) as exc:
        code = (
            "provider_forbidden"
            if isinstance(exc, TelegramForbiddenError)
            else "provider_bad_request"
        )
        try:
            async with get_session() as session:
                if isinstance(exc, TelegramForbiddenError):
                    await UserRepository(session).update_settings(attempt.user.id, is_blocked=True)
                await DomainHistoryRepository(session).finish_send(
                    identity, attempt.attempt_token, rejected=code
                )
        except BaseException:
            # Evidence/cleanup must not replace the original wire failure.
            raise exc from None
        return
    except asyncio.CancelledError:
        with suppress(BaseException):
            await _unknown(attempt, "cancelled")
        raise
    except Exception:
        with suppress(BaseException):
            await _unknown(attempt, "network_unknown")
        raise
    # A failure here leaves the committed pre-wire UNKNOWN. No fake acceptance.
    async with get_session() as session:
        accepted = await DomainHistoryRepository(session).finish_send(
            identity, attempt.attempt_token, message_id=message.message_id
        )
        if accepted:
            await NotificationRepository(session).record_sent(
                user_id=attempt.user.id,
                domain=attempt.item.original_domain,
                notification_type=notice_type,
            )


async def cleanup_domain_history(ctx: dict[str, Any]) -> None:
    limits: Limits = ctx.get("limits") or get_limits()
    async with get_session() as session:
        recipients, events = await DomainHistoryRepository(session).cleanup(limits)
    with suppress(Exception):
        async with get_session() as session:
            count, oldest_age = await DomainHistoryRepository(session).retention_backlog(limits)
        log.info(
            "history_retention_progress",
            recipients=recipients,
            events=events,
            expired_recipients=count,
            oldest_expired_age_seconds=oldest_age,
        )
