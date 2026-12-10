---
id: TASK-0140
title: WebApp import: пакетные SQL операции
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

# TASK-0140 — WebApp import: пакетные SQL операции

**Severity:** low. **Основание:** [F06 в аудите](../audits/AUDIT-2026-12-10-webapp-0104-0110.md).

## Контекст и scope

import_portfolio вызывает add_for_user последовательно на каждую запись.
Cold import 10 уникальных доменов даёт 60 SQL statements, из них 40 SELECT
(без pool SELECT 1). Для штатного batch число SQL растёт по числу записей;
импорт не использует уже существующие bulk repository primitives.
Это performance debt, отказ в обслуживании/production latency не доказаны.

Пакетно читать existing/count/cache, вставлять/ensure bounded batches без
N отдельных SELECT/refresh/count. Сохранить отдельные summary statuses,
duplicate-before-limit, whole-batch DB rollback и parent cache semantics.
Согласовать гарантию очереди с TASK-0138; не менять её молча ради скорости.

## Проверки и DoD

Query-count tests на небольших synthetic batches разной длины, без
fragile wall-clock thresholds. Real PostgreSQL commit/retry/limit/duplicate,
CSV framing/formula/ownership regression. Не выполнять нагрузочные probes;
сохранить общую DomainService семантику bot/add/import.

- Зелёные Ruff/Black/mypy, релевантные backend/frontend tests/build и полный
  PostgreSQL/Redis CI точного head; handoff validate и отдельный session.
- Сохранены принятые 0104–0110/auth/ownership/PSL/CSV контракты.
- Один task/branch/PR; claim только после назначения архитектором и свежего
  main. Новые задачи остаются open, аудит их не реализует.
- Миграция сейчас не назначена. Если решение требует схемы — сначала ADR/
  согласование, затем миграция от актуального head и PostgreSQL round-trip.
- Production/deploy не входит; любые будущие deploy/migration требуют свежего
  проверенного ручного бекапа. Секреты/production данные в git не включать.
