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


## Архитектурное решение по budgets/policy — 2026-12-10

Согласованы следующие начальные HTTP API defaults, все через Limits/env:

| Класс | Budget | Единица |
|---|---|---|
| Authenticated WebApp GET | 120 за 60 секунд | запрос |
| WebApp business mutations | 30 за 60 секунд | запрос |
| POST /add и POST /wishlist, общий узкий budget | max_add_per_hour (сейчас 100/час) | попытка запроса |
| POST /import | max_downloads_per_day (сейчас 5/сутки) | файл/запрос, не число строк |
| GET /export, дополнительный budget | 5 за 60 секунд | запрос экспорта |

Batch import не расходует 100 единиц /add на каждую строку: отдельные
file/count/body/portfolio caps сохраняются. Bulk расходует общий write budget,
размер списка ограничивает TASK-0136; mutations групп/настроек/delete тоже
расходуют write budget. Все одновременно применимые budgets проверяются
атомарно; отказ по одному не должен частично списывать остальные. Валидный
authenticated запрос учитывается как попытка, в том числе повтор/invalid
business payload; отказ limiter до чтения большого body/дорогого query и
business write/enqueue. Authentication/user lookup остаётся до user limiter.

Shared Redis, атомарные операции/TTL для нескольких процессов; нельзя заменять
per-user лимит памятью одного процесса, клиентскими headers или CORS.
Ключи API отделены от bot general limiter; пользователь определяется только
проверенной auth identity. Ограничения bot commands здесь не переделываются.
Методы OPTIONS preflight, static/health и Telegram webhook — вне этого
WebApp user middleware. Неверный auth — обычный 401, без запуска business logic.

Превышение — 429, стабильный rate_limited, Retry-After (секунды до допуска
по всем применимым budget), RU/EN понятный retry с сохранением ввода/файла.
Redis limiter unavailable — **503 rate_limit_unavailable, fail closed** для
API business reads/writes; не выдавать 429 и не отключать лимит молча.
Небольшой Retry-After configurable (default5s), raw Redis error не раскрывать.
Health/static/webhook не получают этот отказ. Это требование limiter к допуску
запроса, отдельное от восстановления committed intent publisher в TASK-0138.

Проверки с очень малыми test budgets/контролируемым временем, Redis/restart/
несколько app instances, независимые users/classes, TTL/Retry-After и atomic
multi-budget accounting, отсутствие business side effects при 429/503.
Не нужны нагрузочные сценарии или внешние probes. Перед реализацией уточнить
полный список методов/routes по актуальному main; новые поля Limits/тексты
задокументировать, ADR 043 дополнить этим решением в task PR. Пока TASK-0142
open и не назначен, изменения кода/policy production не выполняются.
