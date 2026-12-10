---
id: TASK-0139
title: WebApp: runtime contract портфеля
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

# TASK-0139 — WebApp: runtime contract портфеля

**Severity:** medium. **Основание:** [F05 в аудите](../audits/AUDIT-2026-12-10-webapp-0104-0110.md).

## Контекст и scope

fetchPortfolio возвращает loose JSON; ListScreen использует res.items||[]
и res.total??0. App с HTTP 200 {} показывает empty portfolio без role=alert.
Это скрывает backend/proxy contract failure как отсутствие данных.

Ввести runtime portfolio validator и явные типы tracked/Wishlist DTO,
согласованные с настоящими endpoint responses; проверять items/total/limit/
offset/query и обязательные item поля. Malformed response идёт в error/retry,
не в пустую выборку и не в fake zero counts. Сохранить state/scroll/generation
и отрицательные Wishlist IDs, не требовать несуществующих cache fields.

## Проверки и DoD

App с настоящим fetch boundary: {}, null, неверный items/total/page,
невалидный item и валидный empty; RU/EN/saved language, error/retry,
late/unmount guards, back/page/scroll и counters после mutation. Проверить
канонические DTO с обоих реальных server portfolio modes.

- Зелёные Ruff/Black/mypy, релевантные backend/frontend tests/build и полный
  PostgreSQL/Redis CI точного head; handoff validate и отдельный session.
- Сохранены принятые 0104–0110/auth/ownership/PSL/CSV контракты.
- Один task/branch/PR; claim только после назначения архитектором и свежего
  main. Новые задачи остаются open, аудит их не реализует.
- Миграция сейчас не назначена. Если решение требует схемы — сначала ADR/
  согласование, затем миграция от актуального head и PostgreSQL round-trip.
- Production/deploy не входит; любые будущие deploy/migration требуют свежего
  проверенного ручного бекапа. Секреты/production данные в git не включать.
