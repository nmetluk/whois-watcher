---
id: TASK-0114
title: Единый выпуск backend, миграций и WebApp
status: open
milestone: service-core
adr: ""
area: code
depends_on: [TASK-0104]
branch: ""
owner: ""
session: ""
pr: ""
created: 2026-12-08
---

# TASK-0114 — Единый выпуск backend, миграций и WebApp

## Цель и контекст

После примирения PR 62–65 организовать воспроизводимый выпуск одного Git SHA: image + frontend manifest + migrations + backup gate + rollback. Оформить ADR/deployment contract до реализации.

Рекомендация принята владельцем 2026-12-08. Общий план и границы:
`PLAN_service_development.md`. Перед началом — свежий main и текущий код;
существующие API/подсистемы переиспользовать, заглушки не выдавать за успех.

## Файлы и критерии приёмки

scripts/deploy.sh; scripts/deploy_webapp.py; Dockerfile; .github/workflows/; docs/deployment.md

До любого изменения production свежий pg_dump с проверкой. Выкатка не стирает DB volumes/старые assets, сверяет схему и релиз; прежние runtime hotfixes учтены в main. Запрещены слепые копии поверх live dist; rollback проверен на staging. Установка воспроизводима на Linux, управляющие операции кроссплатформенные.

## Проверки и выпуск

Тесты реальных контрактов, внутренние моки spec/autospec; минимум один
renderer-тест с настоящими локалями. Async I/O и БД только через репозитории.
При изменении схемы — миграция от актуального single head, round-trip на
Postgres; необходимость и схема фиксируются после чтения кода/ADR.
Ruff/Black/mypy, frontend build/test если затронут, полный CI, handoff validate.
Отчёт в docs/sessions; реальная проверка владельцем отдельно от автотестов.
Перед любым production deploy/migration — свежий проверенный ручной бекап,
снимок релиза и план отката. Один таск — одна ветка — один PR.
