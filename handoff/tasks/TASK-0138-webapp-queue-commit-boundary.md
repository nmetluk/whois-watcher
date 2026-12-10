---
id: TASK-0138
title: WebApp: согласовать DB и queue commit boundary
status: open
milestone: webapp-audit-followup
adr: ""
area: code
depends_on: [TASK-0134]
branch: ""
owner: ""
session: ""
pr: ""
created: 2026-12-10
---

# TASK-0138 — WebApp: согласовать DB и queue commit boundary

**Severity:** medium. **Основание:** [F04 в аудите](../audits/AUDIT-2026-12-10-webapp-0104-0110.md).

## Контекст и scope

DomainService и WebAppWishlistService ставят check_domain в Redis до
выхода get_session(), который коммитит после yield. В import из двух записей
первый enqueue успешен, второй падает: DB rollback происходит, уже состоявшийся
Redis side effect не отменяется. Рабочая гонка/ложная доставка не доказаны.

Сначала согласовать с архитектором гарантию DB↔queue/recovery (ADR при новой
схеме). TASK-0107 исключал новый outbox; аудит не назначает его молча.
Простой перенос enqueue после commit без recovery нарушает прежний rollback
контракт при queue failure. Решение должно охватить add/import/Wishlist и
повторный запуск, сохраняя canonical parent, idempotency и обычный ARQ None.

## Проверки и DoD

Реальные PostgreSQL+Redis: enqueue/commit ordering, DB commit failure,
queue failure после первого успешного enqueue, retry/dedup и recovery
согласованного механизма. Обычные deterministic regression tests; worker
не должен зависеть от незакоммиченных rows. Сверить всех callers.

- Зелёные Ruff/Black/mypy, релевантные backend/frontend tests/build и полный
  PostgreSQL/Redis CI точного head; handoff validate и отдельный session.
- Сохранены принятые 0104–0110/auth/ownership/PSL/CSV контракты.
- Один task/branch/PR; claim только после назначения архитектором и свежего
  main. Новые задачи остаются open, аудит их не реализует.
- Миграция сейчас не назначена. Если решение требует схемы — сначала ADR/
  согласование, затем миграция от актуального head и PostgreSQL round-trip.
- Production/deploy не входит; любые будущие deploy/migration требуют свежего
  проверенного ручного бекапа. Секреты/production данные в git не включать.
