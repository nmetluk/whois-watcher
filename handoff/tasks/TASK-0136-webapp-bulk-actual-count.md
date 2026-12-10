---
id: TASK-0136
title: WebApp bulk: фактический count и строгий payload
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

# TASK-0136 — WebApp bulk: фактический count и строгий payload

**Severity:** medium. **Основание:** [F02 в аудите](../audits/AUDIT-2026-12-10-webapp-0104-0110.md).

## Контекст и scope

В api.bulk_actions выражение getattr(res, "rowcount", len(ids)) or len(ids)
заменяет ноль удалений длиной входа. На двух отсутствующих для владельца ID
получается processed=2 при фактическом нуле, ownership при этом сохранён.

Перенести bulk SQL в scoped repository; возвращать фактическое число
удалённых строк без fallback. Валидировать object/action/list/positive bigint,
строки/bool/float/duplicates/пустой список по явному контракту; определить
конфигурируемый batch cap. Malformed JSON и неверный тип должны давать
контролируемый отказ до SQL. Не возвращать str(DB exception) в errors;
ошибка транзакции не маскируется success. Сохранить действующий bulk UI.

## Проверки и DoD

HTTP+PostgreSQL: missing/foreign/repeated/mixed/duplicates, ноль удалений,
фактический результат после commit в новом AsyncSession; ownership обоих
концов add_to_group, invalid payload и controlled errors. Проверить оба
entry paths root/subapp; внутренние моки только spec/autospec.

- Зелёные Ruff/Black/mypy, релевантные backend/frontend tests/build и полный
  PostgreSQL/Redis CI точного head; handoff validate и отдельный session.
- Сохранены принятые 0104–0110/auth/ownership/PSL/CSV контракты.
- Один task/branch/PR; claim только после назначения архитектором и свежего
  main. Новые задачи остаются open, аудит их не реализует.
- Миграция сейчас не назначена. Если решение требует схемы — сначала ADR/
  согласование, затем миграция от актуального head и PostgreSQL round-trip.
- Production/deploy не входит; любые будущие deploy/migration требуют свежего
  проверенного ручного бекапа. Секреты/production данные в git не включать.
