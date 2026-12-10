---
id: TASK-0148
title: Settings: использовать активные Limits приложения
status: done
milestone: webapp-audit-followup
adr: ""
area: code
depends_on: [TASK-0105, TASK-0146]
branch: task/0148-settings-active-limits
owner: codex
session: docs/sessions/2026-12-11_task-0148-settings-active-limits.md
pr: https://github.com/nmetluk/whois-watcher/pull/108
created: 2026-12-11
issue: https://github.com/nmetluk/whois-watcher/issues/107
validated_head_sha: d8153c479d4c7114d88bf7ae83f761588bd6aa2d
merge_commit: 105dcc454fd00c8f8707e88ecaba50e2adaccc27
---

# TASK-0148 — активные Limits в settings

## Назначение и основание

2026-12-11 назначена после приёмки TASK-0146 / PR #106, merge
`b1dadc31a535b1b3082b2eeb992d5333ac04cb1f`.
[A146-01 low](../audits/AUDIT-2026-12-11-webapp-remediation.md#a146-01--settings-теряет-активные-limits-приложения-low)
подтверждён отдельно архитектором. Единственное назначение — эта задача / [Issue #107](https://github.com/nmetluk/whois-watcher/issues/107).
Clean отдельная копия от свежего main/hooks/frozen dependencies/CLI claim
--owner codex; одна ветка `task/0148-settings-active-limits`, один PR.
Старые/чужие checkout сохранить. TASK-0149/143/147 и другие задачи не брать.

## Цель и воспроизведение

Settings DTO и валидация используют активные Limits того приложения, которое
обрабатывает запрос, одинаково на standalone и mounted production factories.
Сейчас `_settings_operation` в src/bot/webapp/api.py создаёт
WebAppSettingsService с глобальным get_limits(), игнорируя WEBAPP_LIMITS.
При active max_subdomain_check_interval_days=3/global100 оба PATCH
`/settings {subdomainIntervalDays:4}` и `/domain/23/settings
{subdomain_check_interval_override:4}` дают200 и DTO limit100 вместо400/limit3.
При обратном различии policy ошибочно запрещает разрешённое значение.
Сервис корректно применяет уже переданные ему Limits; менять policy не нужно.

## Scope

- Выбор Limits из request.config_dict/WEBAPP_LIMITS с **ленивым** get_limits()
  fallback только при отсутствии активного конфига. Использовать текущий
  repository/service/DI pattern, без переопределения env/global cache/констант.
- Все операции общего settings пути получают один active Limits: user/domain
  GET/PATCH/POST aliases/legacy toggle и limits/effective defaults DTO. Не
  размножать независимые источники policy. Минимальный общий typed helper
  допустим, если нужен для ясности; массовый рефакторинг остальных endpoints
  не входит. Если обнаружен новый существенный дефект — evidence/вопрос в Issue.
- Обновить тесты, которые сегодня меняют только global getter, чтобы они
  проверяли public factory limits=, а не случайный fallback. Прямые service
  tests с явно переданными Limits остаются полезны.

## Инварианты и тесты

- Подлинные standalone create_webapp_app(limits=...) и mounted webhook root
  create_app(limits=...) с signed auth/admission, ORM values/spec-autospec.
  Active Limits передаются до создания app; не подменять глобальный getter
  после factory и считать это app policy. Авторизация/ownership/rate admission
  и прежний JSON/status/error contract сохраняются.
- Оба направления: active3/global100 отвергает4 до user/domain update и audit;
  active100/global3 принимает4. GET user/domain и mutation response показывают
  именно active max; обычное допустимое значение и предел проверены. Если
  saved value больше нового max, GET не переписывает данные молча.
- При active конфиге global getter не вызывается вообще, в том числе как eager
  default в dict.get; отдельная проверка с raising getter после factory.
  Для app без WEBAPP_LIMITS fallback действительно работает и вызывается лениво.
- Domain null override/effective user default, false/omitted fields, legacy
  aliases/toggle, saved RU/EN language и atomic partial patch остаются прежними.
  Foreign/missing domain404, invalid payload400 и no-write guards сохранены.
- Сначала meaningful regression, воспроизводящий A146-01; после fix зелёный.
  Один только mock вызова get_limits не является доказательством HTTP behavior.
  Полный PG/Redis CI и прежние settings/ID/bulk/DTO/admission guards сохранить.

## Границы и сдача

Python API/релевантные tests, per-session отчёт, свой task/INDEX. Миграция не
требуется; schema/ORM fields/worker/outbox/queue/auth/HMAC/TTL/CORS/rate policy,
frontend/product UX/workflows/VDS/fork routing/assets/lockfiles/override143/cap147
не менять. Production/пользовательские данные/external/load/Telegram network/
deploy/production migrations не входят. При необходимости расширить scope —
точный вопрос с evidence в Issue до такой правки, независимую работу продолжать.

Frozen Python3.11/3.12 relevant settings/auth regressions, strict warnings как
в baseline; Ruff/Black/mypy/hooks/handoff/links/diff, полный current-head CI
PostgreSQL/Redis/backend/frontend lint0/test/build/icon. Session описывает
baseline/fix/actual tests и ограничения без claims мобильного production smoke.
Full code CI → non-draft PR/CLI submit → status commit → full final-SHA CI →
архитектурное review. validated_head_sha остаётся на code head, submit ради
status SHA не повторять. Не self-merge/done/deploy/следующая задача. A146-01
остаётся open до приёмки/merge, TASK-0149 open/unassigned. План19рекомендаций/
TASK-0111…0131/общий0129 и verified backup gate будущего production сохранены.
