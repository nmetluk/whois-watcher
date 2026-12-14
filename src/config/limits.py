"""Конфигурируемые лимиты приложения.

Все значения можно переопределить env-переменными с тем же именем (case-insensitive),
например::

    MAX_DOMAINS_PER_USER=100000
    MAX_WHOIS_PER_MINUTE=30
    TTL_FAR_DAYS=14

Дефолты согласованы с ``docs/architecture.md`` (раздел "Адаптивный TTL")
и ``docs/decisions.md`` (ADR 007, 011).
"""

from __future__ import annotations

from functools import lru_cache
from typing import Self

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Limits(BaseSettings):
    """Лимиты: rate-limit, WHOIS-таймауты, адаптивный TTL, FSM-таймауты."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    restore_drill_max_archive_bytes: int = Field(67108864, ge=1, le=67108864)
    restore_drill_max_source_db_bytes: int = Field(134217728, ge=1, le=134217728)
    restore_drill_max_oracle_bytes: int = Field(134217728, ge=1, le=134217728)
    restore_drill_max_oracle_rows: int = Field(1000000, ge=1, le=1000000)
    restore_drill_max_row_bytes: int = Field(1048576, ge=1, le=1048576)
    restore_drill_max_metadata_bytes: int = Field(65536, ge=1, le=65536)
    restore_drill_max_diagnostic_bytes: int = Field(262144, ge=1, le=262144)
    restore_drill_source_max_age_seconds: int = Field(93600, ge=1, le=93600)
    restore_drill_clock_skew_seconds: int = Field(30, ge=1, le=30)
    restore_drill_receive_timeout_seconds: int = Field(120, ge=1, le=120)
    restore_drill_restore_timeout_seconds: int = Field(360, ge=1, le=360)
    restore_drill_inspect_timeout_seconds: int = Field(120, ge=1, le=120)
    restore_drill_total_timeout_seconds: int = Field(900, ge=1, le=900)
    restore_drill_cleanup_timeout_seconds: int = Field(60, ge=1, le=60)
    restore_drill_source_timeout_seconds: int = Field(600, ge=1, le=600)

    @model_validator(mode="after")
    def restore_budget(self) -> Self:
        if self.restore_drill_total_timeout_seconds <= self.restore_drill_cleanup_timeout_seconds:
            raise ValueError("restore_drill_cleanup_reserve")
        if self.restore_drill_max_row_bytes > self.restore_drill_max_oracle_bytes:
            raise ValueError("restore_drill_row_budget")
        return self

    history_retention_days: int = Field(90, ge=1, le=365)
    # v1 envelope + fixed control facts + explicit omission markers for every
    # current producer fit in 512 bytes. Smaller configurations cannot safely
    # represent all event kinds (SPF's minimum structure alone exceeds 400).
    history_snapshot_max_bytes: int = Field(65536, ge=512, le=65536)
    history_snapshot_array_items: int = Field(256, ge=1, le=256)
    history_snapshot_string_bytes: int = Field(1024, ge=1, le=1024)
    history_page_max: int = Field(100, ge=1, le=100)
    history_export_records: int = Field(10000, ge=1, le=10000)
    history_export_bytes: int = Field(16777216, ge=262144, le=16777216)
    history_cleanup_batch: int = Field(1000, ge=1, le=1000)
    history_cleanup_chunks: int = Field(4, ge=1, le=4)

    webapp_import_chunk_size: int = Field(200, ge=1, le=1000)

    whois_intent_diagnostics_seconds: int = Field(60, ge=1)
    whois_intent_health_repeat_seconds: int = Field(300, ge=1)
    whois_intent_health_failure_threshold: int = Field(10, ge=1)
    whois_intent_health_backlog_count: int = Field(1000, ge=1)
    whois_intent_health_backlog_age_seconds: int = Field(3600, ge=1)
    whois_intent_health_state_ttl_seconds: int = Field(86400, ge=600)
    whois_intent_batch_size: int = Field(20, ge=1, le=100)
    whois_intent_concurrency: int = Field(4, ge=1, le=20)
    whois_intent_operation_timeout_seconds: float = Field(2, gt=0, allow_inf_nan=False)
    whois_intent_publisher_lease_seconds: int = Field(30, ge=10)
    whois_intent_worker_lease_seconds: int = Field(120, ge=120)
    whois_intent_reconcile_seconds: int = Field(30, ge=1)
    whois_intent_retry_base_seconds: int = Field(5, ge=1)
    whois_intent_retry_max_seconds: int = Field(300, ge=1)
    whois_intent_download_lead_seconds: int = Field(1, ge=1)
    whois_intent_download_spacing_seconds: int = Field(1, ge=1)
    whois_intent_job_expiry_seconds: int = Field(600, ge=600)
    whois_intent_retention_days: int = Field(7, ge=1)
    whois_intent_cleanup_batch: int = Field(1000, ge=1, le=5000)
    whois_mutation_cleanup_timeout_seconds: float = Field(2, gt=0, allow_inf_nan=False)

    webapp_read_requests: int = Field(120, ge=1, le=2_147_483_647)
    webapp_read_window_seconds: int = Field(60, ge=1, le=2_147_483)
    webapp_write_requests: int = Field(30, ge=1, le=2_147_483_647)
    webapp_write_window_seconds: int = Field(60, ge=1, le=2_147_483)
    webapp_export_requests: int = Field(5, ge=1, le=2_147_483_647)
    webapp_export_window_seconds: int = Field(60, ge=1, le=2_147_483)
    webapp_rate_timeout_seconds: float = Field(1, gt=0, allow_inf_nan=False)
    webapp_rate_unavailable_retry_seconds: int = Field(5, ge=1)

    webapp_bulk_max_ids: int = Field(200, ge=1)

    webapp_search_max_chars: int = Field(512, ge=1)

    webapp_import_max_bytes: int = Field(5 * 1024 * 1024, ge=1)

    webapp_health_timeout_seconds: int = Field(15, ge=1, le=60)
    webapp_health_max_html_bytes: int = Field(262144, ge=1024)
    webapp_health_max_assets: int = Field(16, ge=1, le=100)

    # ------------------------------------------------------------------
    # Лимиты пользователя
    # ------------------------------------------------------------------
    max_domains_per_user: int = Field(
        50_000,
        ge=1,
        description="Максимум доменов в портфеле одного пользователя (ADR 011).",
    )
    max_add_per_hour: int = Field(
        100,
        ge=1,
        description="/add в час на пользователя.",
    )
    max_whois_per_minute: int = Field(
        20,
        ge=1,
        description="Запросов /whois в минуту на пользователя.",
    )
    max_downloads_per_day: int = Field(
        5,
        ge=1,
        description="/download в сутки на пользователя.",
    )
    max_domains_per_download: int = Field(
        5_000,
        ge=1,
        description="Максимум доменов в одном файле для /download.",
    )

    # ------------------------------------------------------------------
    # Force refresh
    # ------------------------------------------------------------------
    force_refresh_cooldown_hours: int = Field(
        24,
        ge=1,
        description="Cooldown для /check и кнопки 'Обновить' на пару (user, domain).",
    )

    # ------------------------------------------------------------------
    # WHOIS / RDAP
    # ------------------------------------------------------------------
    whois_timeout_seconds: int = Field(
        15,
        ge=1,
        description="Таймаут одного WHOIS/RDAP-запроса.",
    )
    max_concurrent_whois: int = Field(
        50,
        ge=1,
        description="Глобальный лимит конкурентных WHOIS-запросов воркеров.",
    )

    # ------------------------------------------------------------------
    # Адаптивный TTL (ADR 007, см. docs/architecture.md)
    # ------------------------------------------------------------------
    ttl_far_days: int = Field(30, ge=1, description="Интервал проверки при >90 дней до истечения.")
    ttl_mid_days: int = Field(7, ge=1, description="Интервал проверки при 30–90 дней.")
    ttl_near_days: int = Field(2, ge=1, description="Интервал проверки при 7–30 дней.")
    ttl_critical_days: int = Field(1, ge=1, description="Интервал проверки при <7 дней.")
    ttl_after_expiry_days: int = Field(
        45,
        ge=1,
        description="Сколько дней продолжать проверять домен после истечения.",
    )

    # ------------------------------------------------------------------
    # Свежесть кэша для синхронных команд (``/whois``, ``/add``)
    # ------------------------------------------------------------------
    whois_cache_fresh_hours: int = Field(
        6,
        ge=1,
        description="Сколько часов считаем кэш WHOIS «свежим» для интерактивных команд.",
    )
    whois_sync_lookup_timeout_seconds: int = Field(
        10,
        ge=1,
        description="Максимум, сколько ждём live-lookup, отвечая на /whois (UX-критично).",
    )

    # ------------------------------------------------------------------
    # Уведомления о проблемах
    # ------------------------------------------------------------------
    fail_threshold_for_user_notice: int = Field(
        5,
        ge=1,
        description="Сколько подряд неудач WHOIS до уведомления пользователя.",
    )
    problem_notify_cooldown_days: int = Field(
        7,
        ge=1,
        description="Не слать уведомление о проблеме чаще, чем раз в N дней.",
    )

    # ------------------------------------------------------------------
    # FSM-таймауты
    # ------------------------------------------------------------------
    download_state_timeout_minutes: int = Field(
        5,
        ge=1,
        description="Таймаут FSM-состояния /download (ожидание файла).",
    )
    delete_me_confirm_timeout_minutes: int = Field(
        5,
        ge=1,
        description="TTL Redis-флага delete_pending:* (ADR 017).",
    )

    # ------------------------------------------------------------------
    # Мониторинг поддоменов (ADR 038)
    # ------------------------------------------------------------------
    max_subdomain_check_interval_days: int = Field(
        365,
        ge=1,
        description="Максимальный интервал проверки поддоменов (дни), который пользователь может задать в FSM (верхний кап).",
    )

    # ------------------------------------------------------------------
    # Дедупликация алертов (ADR 019)
    # ------------------------------------------------------------------
    alert_dedup_ttl_minutes: int = Field(
        10,
        ge=1,
        description="Окно дедупликации алертов в админ-канал.",
    )


@lru_cache(maxsize=1)
def get_limits() -> Limits:
    """Возвращает синглтон лимитов. Кеш per-process."""
    return Limits()
