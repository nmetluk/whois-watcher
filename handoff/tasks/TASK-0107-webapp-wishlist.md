---
id: TASK-0107
title: WebApp: рабочий независимый Wishlist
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

# TASK-0107 — WebApp: рабочий независимый Wishlist

## Цель и контекст

Реализовать read/add/remove Wishlist поверх существующей отдельной таблицы и репозитория. Добавление должно записывать данные, а не только audit-событие.

Рекомендация принята владельцем 2026-12-08. Общий план и границы:
`PLAN_service_development.md`. Перед началом — свежий main и текущий код;
существующие API/подсистемы переиспользовать, заглушки не выдавать за успех.

## Файлы и критерии приёмки

src/db/repositories/wishlist.py; src/bot/webapp/api.py; webapp/src/screens/MoreScreen.tsx

Wishlist и tracked независимы (ADR 039); duplicate идемпотентен. После перезагрузки записи остаются. Валидация IDN/PSL и лимиты через существующие компоненты. Ownership и реальные repo-вызовы защищены autospec-тестами.

## Проверки и выпуск

Тесты реальных контрактов, внутренние моки spec/autospec; минимум один
renderer-тест с настоящими локалями. Async I/O и БД только через репозитории.
При изменении схемы — миграция от актуального single head, round-trip на
Postgres; необходимость и схема фиксируются после чтения кода/ADR.
Ruff/Black/mypy, frontend build/test если затронут, полный CI, handoff validate.
Отчёт в docs/sessions; реальная проверка владельцем отдельно от автотестов.
Перед любым production deploy/migration — свежий проверенный ручной бекап,
снимок релиза и план отката. Один таск — одна ветка — один PR.
