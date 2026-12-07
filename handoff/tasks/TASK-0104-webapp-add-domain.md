---
id: TASK-0104
title: План развития и рабочее добавление домена в WebApp
status: in_review
milestone: service-core
adr: ""
area: code
depends_on: []
branch: task/0104-webapp-add-domain
owner: Codex
session: docs/sessions/2026-12-08_task-0104-webapp-add-domain.md
pr: https://github.com/nmetluk/whois-watcher/pull/66
created: 2026-12-08
---

# TASK-0104 — План развития и рабочее добавление домена в WebApp

## Цель и контекст

Форма добавления из списка и меню; реальные статусы added/added_pending/already_tracked; очередь ARQ через DI; повторное открытие списка после успеха. Зафиксировать все 19 принятых рекомендаций в PLAN_service_development.md и задачи 105–131.

Рекомендация принята владельцем 2026-12-08. Общий план и границы:
`PLAN_service_development.md`. Перед началом — свежий main и текущий код;
существующие API/подсистемы переиспользовать, заглушки не выдавать за успех.

## Файлы и критерии приёмки

src/bot/webapp/api.py; src/bot/webhook.py; webapp/src/screens/AddScreen.tsx; webapp/src/lib/api.ts; webapp/src/locales/; webapp/src/App.tsx

Сохранённый домен не показывается как ошибка. Холодный кэш ставит check_domain через настоящий контракт ArqRedis, без None. В отсутствие очереди — 503 до записи. Ошибка сохраняет введённый текст; повторный submit блокируется. Успех возвращает в список. Backend import разделяет тот же корректный контракт добавления; UI импорта — отдельная задача 108.

## Проверки и выпуск

Тесты реальных контрактов, внутренние моки spec/autospec; минимум один
renderer-тест с настоящими локалями. Async I/O и БД только через репозитории.
При изменении схемы — миграция от актуального single head, round-trip на
Postgres; необходимость и схема фиксируются после чтения кода/ADR.
Ruff/Black/mypy, frontend build/test если затронут, полный CI, handoff validate.
Отчёт в docs/sessions; реальная проверка владельцем отдельно от автотестов.
Перед любым production deploy/migration — свежий проверенный ручной бекап,
снимок релиза и план отката. Один таск — одна ветка — один PR.

## Миграции и границы текущего инкремента

Миграций не требуется. Импорт исправлен на уровне общего backend контракта
AddStatus/ARQ; экран импорта/экспорта остаётся отдельной задачей TASK-0108.
Новые настройки/группы/Wishlist/статистика не объявляются реализованными
в этом инкременте. Ветка стартовала от main после слияния PR #62–65.
