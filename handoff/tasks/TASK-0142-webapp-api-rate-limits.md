---
id: TASK-0142
title: WebApp API: серверные rate limits по ADR 043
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

# TASK-0142 — WebApp API: серверные rate limits по ADR 043

**Severity:** medium. **Основание:** [F08 в аудите](../audits/AUDIT-2026-12-10-webapp-0104-0110.md).

## Контекст и scope

ADR 043 и TASK-0066 требуют API rate-limit с Limits. В create_webapp_app
только auth/CORS; bot throttling middleware к HTTP API не применяется.
max_domains_per_user — общая квота, не rate budget; upload byte cap — также
отдельное ограничение. Отсутствие API throttle подтверждено кодом, нагрузка
и production perimeter не проверялись.

Согласовать с архитектором read/write/import budgets и единицы batch budget;
затем реализовать server-side per-user API throttling через shared Redis с
Limits, контролируемым 429/Retry-After и понятным UI retry. Не доверять
клиентскому pending, не подменять rate-limit CORS/HMAC/квотой. Сохранить
легитимный import и согласованное поведение при отказе Redis.

## Проверки и DoD

Обычные deterministic unit/HTTP tests с малыми budgets/контролируемым
временем: 429 без DB/queue side effect, разные users, shared workers,
read/write/import accounting и Redis failure policy; UI error/retry RU/EN.
Никаких сценариев истощения ресурсов или внешних probes.

- Зелёные Ruff/Black/mypy, релевантные backend/frontend tests/build и полный
  PostgreSQL/Redis CI точного head; handoff validate и отдельный session.
- Сохранены принятые 0104–0110/auth/ownership/PSL/CSV контракты.
- Один task/branch/PR; claim только после назначения архитектором и свежего
  main. Новые задачи остаются open, аудит их не реализует.
- Миграция сейчас не назначена. Если решение требует схемы — сначала ADR/
  согласование, затем миграция от актуального head и PostgreSQL round-trip.
- Production/deploy не входит; любые будущие deploy/migration требуют свежего
  проверенного ручного бекапа. Секреты/production данные в git не включать.
