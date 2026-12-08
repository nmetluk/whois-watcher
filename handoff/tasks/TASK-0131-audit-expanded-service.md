---
id: TASK-0131
title: Аудит новых мониторингов и интеграций
status: open
milestone: audit
adr: ""
area: audit
depends_on: [TASK-0120, TASK-0121, TASK-0122, TASK-0123, TASK-0124, TASK-0125, TASK-0126]
branch: ""
owner: ""
session: ""
pr: ""
created: 2026-12-08
---

# TASK-0131 — Аудит новых мониторингов и интеграций

## Цель и контекст

Отдельной сессией проверить нагрузку, SSRF/egress, RBAC, CT limits, токены/API/webhooks/ICS и регрессию бесплатного сервиса.

Рекомендация принята владельцем 2026-12-08. Общий план и границы:
`PLAN_service_development.md`. Перед началом — свежий main и текущий код;
существующие API/подсистемы переиспользовать, заглушки не выдавать за успех.

## Файлы и критерии приёмки

handoff/audits/; docs/decisions.md; tests/

Cross-tenant negative tests, IPv4/IPv6/rebinding/redirect матрицы, подпись/replay/retry и retention. Все high/critical findings закрыты перед релизом, согласованы runbook/rollback и границы мониторинга.

## Проверки и выпуск

Тесты реальных контрактов, внутренние моки spec/autospec; минимум один
renderer-тест с настоящими локалями. Async I/O и БД только через репозитории.
При изменении схемы — миграция от актуального single head, round-trip на
Postgres; необходимость и схема фиксируются после чтения кода/ADR.
Ruff/Black/mypy, frontend build/test если затронут, полный CI, handoff validate.
Отчёт в docs/sessions; реальная проверка владельцем отдельно от автотестов.
Перед любым production deploy/migration — свежий проверенный ручной бекап,
снимок релиза и план отката. Один таск — одна ветка — один PR.
