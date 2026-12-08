---
id: TASK-0110
title: WebApp: реальные счётчики и статистика
status: open
milestone: service-core
adr: ""
area: code
depends_on: [TASK-0109]
branch: ""
owner: ""
session: ""
pr: ""
created: 2026-12-08
---

# TASK-0110 — WebApp: реальные счётчики и статистика

## Цель и контекст

Подключить StatsScreen и раздел Ещё к агрегатам портфеля; сверить dashboard/calendar/alerts со схемами API и обработкой ошибок.

Рекомендация принята владельцем 2026-12-08. Общий план и границы:
`PLAN_service_development.md`. Перед началом — свежий main и текущий код;
существующие API/подсистемы переиспользовать, заглушки не выдавать за успех.

## Файлы и критерии приёмки

webapp/src/screens/MoreScreen.tsx; webapp/src/screens/DashboardScreen.tsx; src/bot/webapp/api.py; src/db/repositories/domains.py

Нет hardcoded имени/числа доменов/успешной пустоты при ошибке. UI различает loading/error/empty. Счётчики после добавления/удаления и Wishlist совпадают с БД, включая портфель >50 доменов.

## Проверки и выпуск

Тесты реальных контрактов, внутренние моки spec/autospec; минимум один
renderer-тест с настоящими локалями. Async I/O и БД только через репозитории.
При изменении схемы — миграция от актуального single head, round-trip на
Postgres; необходимость и схема фиксируются после чтения кода/ADR.
Ruff/Black/mypy, frontend build/test если затронут, полный CI, handoff validate.
Отчёт в docs/sessions; реальная проверка владельцем отдельно от автотестов.
Перед любым production deploy/migration — свежий проверенный ручной бекап,
снимок релиза и план отката. Один таск — одна ветка — один PR.
