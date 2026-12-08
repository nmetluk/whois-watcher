---
id: TASK-0128
title: Автотесты пользовательских сценариев WebApp
status: open
milestone: service-core
adr: ""
area: code
depends_on: [TASK-0104, TASK-0105, TASK-0106, TASK-0107, TASK-0108, TASK-0109]
branch: ""
owner: ""
session: ""
pr: ""
created: 2026-12-08
---

# TASK-0128 — Автотесты пользовательских сценариев WebApp

## Цель и контекст

Автоматизировать add/settings/import/group/wishlist flows на тестовом окружении с синтетическими аккаунтами. Дополнить smoke HTML/assets/auth, не отключая production initData validation.

Рекомендация принята владельцем 2026-12-08. Общий план и границы:
`PLAN_service_development.md`. Перед началом — свежий main и текущий код;
существующие API/подсистемы переиспользовать, заглушки не выдавать за успех.

## Файлы и критерии приёмки

webapp/; tests/integration/; .github/workflows/; docs/

Тесты проходят через настоящий frontend и API/БД; fixtures не попадают в production bundle. Есть негативные auth/ownership/expired initData/retry случаи. Реальная проверка владельцем Android/iPhone записывается отдельно, не симулируется под реального пользователя.

## Проверки и выпуск

Тесты реальных контрактов, внутренние моки spec/autospec; минимум один
renderer-тест с настоящими локалями. Async I/O и БД только через репозитории.
При изменении схемы — миграция от актуального single head, round-trip на
Postgres; необходимость и схема фиксируются после чтения кода/ADR.
Ruff/Black/mypy, frontend build/test если затронут, полный CI, handoff validate.
Отчёт в docs/sessions; реальная проверка владельцем отдельно от автотестов.
Перед любым production deploy/migration — свежий проверенный ручной бекап,
снимок релиза и план отката. Один таск — одна ветка — один PR.
