---
id: TASK-0137
title: WebApp: единая валидация диапазона domain ID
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

# TASK-0137 — WebApp: единая валидация диапазона domain ID

**Severity:** medium. **Основание:** [F03 в аудите](../audits/AUDIT-2026-12-10-webapp-0104-0110.md).

## Контекст и scope

Legacy GET/DELETE /domain/{id} вызывают int(), но не проверяют bigint
диапазон и обращаются к ORM прямо в handler. В отличие от settings/groups,
ID=9223372036854775808 приводит к asyncpg bind failure и HTTP 500.

Использовать общий valid_id/scoped repository для всех domain ID paths;
контролируемый 400/404 до SQL для невалидного диапазона. Сохранить отсутствие
различий foreign/missing и существующие DTO; raw SQL из handlers убрать.

## Проверки и DoD

GET/DELETE/settings/toggle/groups/bulk: ноль, bigint границы, больше max,
malformed типы и собственный/чужой/missing ID. Ordinary HTTP tests на обоих
entry paths; настоящий PostgreSQL для bind range и committed deletion.

- Зелёные Ruff/Black/mypy, релевантные backend/frontend tests/build и полный
  PostgreSQL/Redis CI точного head; handoff validate и отдельный session.
- Сохранены принятые 0104–0110/auth/ownership/PSL/CSV контракты.
- Один task/branch/PR; claim только после назначения архитектором и свежего
  main. Новые задачи остаются open, аудит их не реализует.
- Миграция сейчас не назначена. Если решение требует схемы — сначала ADR/
  согласование, затем миграция от актуального head и PostgreSQL round-trip.
- Production/deploy не входит; любые будущие deploy/migration требуют свежего
  проверенного ручного бекапа. Секреты/production данные в git не включать.
