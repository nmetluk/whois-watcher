---
id: TASK-0141
title: WebApp: восстановить ESLint gate
status: open
milestone: webapp-audit-followup
adr: ""
area: infra
depends_on: [TASK-0134]
branch: ""
owner: ""
session: ""
pr: ""
created: 2026-12-10
---

# TASK-0141 — WebApp: восстановить ESLint gate

**Severity:** low. **Основание:** [F07 в аудите](../audits/AUDIT-2026-12-10-webapp-0104-0110.md).

## Контекст и scope

npm run lint сейчас завершается с 31 errors/13 warnings; CI WebApp job
запускает только test/build. Зелёный CI не доказывает frontend lint.

Разобрать типизацию/hooks/current ESLint errors без глобального отключения
правил, добавить npm run lint в существующий WebApp CI. Сохранить tests/build,
VDS routing/fork policy/permissions/timeouts. Не расширять до UX redesign;
исправления hooks должны сохранять current-state/late/unmount поведение.

## Проверки и DoD

npm run lint/test/build зелёные; App regression для затронутых hooks и
реальные RU/EN. Полный CI точного head и status commit; не снижать проверки
и не заменять rule failures blanket eslint-disable.

- Зелёные Ruff/Black/mypy, релевантные backend/frontend tests/build и полный
  PostgreSQL/Redis CI точного head; handoff validate и отдельный session.
- Сохранены принятые 0104–0110/auth/ownership/PSL/CSV контракты.
- Один task/branch/PR; claim только после назначения архитектором и свежего
  main. Новые задачи остаются open, аудит их не реализует.
- Миграция сейчас не назначена. Если решение требует схемы — сначала ADR/
  согласование, затем миграция от актуального head и PostgreSQL round-trip.
- Production/deploy не входит; любые будущие deploy/migration требуют свежего
  проверенного ручного бекапа. Секреты/production данные в git не включать.
