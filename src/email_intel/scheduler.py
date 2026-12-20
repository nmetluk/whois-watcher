"""Adaptive TTL для email-intel проверок (TASK-0016, ADR 036).

Чистая функция без I/O — легко тестируется. Email/policy записи
проверяются не реже раза в сутки для соблюдения свежести MX:

| Состояние                  | Интервал |
|----------------------------|----------|
| Нет DMARC/SPF             | 1 день   |
| Есть данные               | 1 день   |
| fail_count ≥ 10           | 1 день   |

Философия: MX/SPF/DMARC меняются редко, но при первой настройке
компании часто добавляют/изменяют записи — поэтому все базовые снимки проверяем не реже раза в день.
"""

from __future__ import annotations

from datetime import UTC, datetime

from src.email_intel.freshness import MX_MAX_AGE


def calculate_next_email_check(
    has_dmarc: bool,
    has_spf: bool,
    *,
    fail_count: int = 0,
    now: datetime | None = None,
) -> datetime:
    """Возвращает момент следующей плановой email-intel проверки.

    Args:
        has_dmarc: Есть ли DMARC-запись
        has_spf: Есть ли SPF-запись
        fail_count: Количество последовательных неудач
        now: Текущий момент (для тестов)

    Returns:
        Момент следующей проверки (timezone-aware UTC)
    """
    moment = now or datetime.now(tz=UTC)
    if moment.tzinfo is None:
        raise ValueError("now must be timezone-aware")

    # Keep the existing public signature; SPF/DMARC presence cannot extend
    # the lifetime of the MX observation carried by the same basic snapshot.
    return moment + MX_MAX_AGE


__all__ = ["calculate_next_email_check"]
