"""Тесты ARQ-задачи ``email_intel_scheduler_tick``.

Параллельно ``test_ssl_scheduler_task`` / ``test_dns_scheduler_task``.
Моки на БД-сессию и Redis, проверяем три ветки:

- bootstrap отрабатывает (raw SQL → INSERT … ON CONFLICT DO NOTHING)
- enqueue для каждого due-домена
- skip если ничего не due
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.db.models import EmailIntelCache


@asynccontextmanager
async def _fake_session(session_mock):  # type: ignore[no-untyped-def]
    yield session_mock


def _make_due_entry(domain: str) -> EmailIntelCache:
    stamp = datetime(2026, 12, 20, tzinfo=UTC)
    return EmailIntelCache(domain=domain, next_check_at=stamp, last_successful_check_at=stamp)


class TestBootstrap:
    async def test_bootstrap_sql_executed(self, monkeypatch: pytest.MonkeyPatch) -> None:
        arq_redis = AsyncMock()
        ctx = {"redis": arq_redis}

        session_mock = AsyncMock()
        # session.execute возвращает объект с rowcount — это результат
        # raw SQL bootstrap-инсерта.
        result_mock = MagicMock()
        result_mock.rowcount = 3
        session_mock.execute.return_value = result_mock

        cache_repo = AsyncMock()
        cache_repo.get_due_for_check.return_value = []

        @asynccontextmanager
        async def session_cm(*_args, **_kwargs):  # type: ignore[no-untyped-def]
            yield session_mock

        monkeypatch.setattr("src.tasks.email_intel_scheduler.get_session", session_cm)
        monkeypatch.setattr(
            "src.tasks.email_intel_scheduler.EmailIntelCacheRepository", lambda _s: cache_repo
        )

        from src.tasks.email_intel_scheduler import email_intel_scheduler_tick

        await email_intel_scheduler_tick(ctx)

        # Bootstrap SQL должен быть выполнен.
        session_mock.execute.assert_awaited_once()
        # Без due-доменов очередь не наполняем.
        arq_redis.enqueue_job.assert_not_called()


class TestEnqueueDue:
    async def test_enqueues_each_due_domain(self, monkeypatch: pytest.MonkeyPatch) -> None:
        arq_redis = AsyncMock()
        ctx = {"redis": arq_redis}

        session_mock = AsyncMock()
        result_mock = MagicMock()
        result_mock.rowcount = 0
        session_mock.execute.return_value = result_mock

        due = [_make_due_entry("a.example.com"), _make_due_entry("b.example.com")]
        cache_repo = AsyncMock()
        cache_repo.get_due_for_check.return_value = due

        @asynccontextmanager
        async def session_cm(*_args, **_kwargs):  # type: ignore[no-untyped-def]
            yield session_mock

        monkeypatch.setattr("src.tasks.email_intel_scheduler.get_session", session_cm)
        monkeypatch.setattr(
            "src.tasks.email_intel_scheduler.EmailIntelCacheRepository", lambda _s: cache_repo
        )

        from src.tasks.email_intel_scheduler import email_intel_scheduler_tick

        await email_intel_scheduler_tick(ctx)

        calls = arq_redis.enqueue_job.await_args_list
        assert len(calls) == 2
        assert calls[0].args == ("check_email_intel", "a.example.com")
        assert calls[1].args == ("check_email_intel", "b.example.com")


class TestNothingDue:
    async def test_skips_when_nothing_due(self, monkeypatch: pytest.MonkeyPatch) -> None:
        arq_redis = AsyncMock()
        ctx = {"redis": arq_redis}

        session_mock = AsyncMock()
        result_mock = MagicMock()
        result_mock.rowcount = 0
        session_mock.execute.return_value = result_mock

        cache_repo = AsyncMock()
        cache_repo.get_due_for_check.return_value = []

        @asynccontextmanager
        async def session_cm(*_args, **_kwargs):  # type: ignore[no-untyped-def]
            yield session_mock

        monkeypatch.setattr("src.tasks.email_intel_scheduler.get_session", session_cm)
        monkeypatch.setattr(
            "src.tasks.email_intel_scheduler.EmailIntelCacheRepository", lambda _s: cache_repo
        )

        from src.tasks.email_intel_scheduler import email_intel_scheduler_tick

        await email_intel_scheduler_tick(ctx)

        arq_redis.enqueue_job.assert_not_called()
