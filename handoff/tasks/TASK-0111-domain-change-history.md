---
id: TASK-0111
title: История домена: было → стало
status: open
milestone: notification-clarity
adr: ""
area: code
depends_on: [TASK-0104]
branch: ""
owner: ""
session: ""
pr: ""
created: 2026-12-08
---

# TASK-0111 — История домена: было → стало

## Цель и контекст

Добавить сохраняемую пользовательскую историю WHOIS/DNS/SSL/email изменений со снимками old/new, временем обнаружения, источником и состоянием доставки. Перед реализацией оформить ADR схемы/retention.

Рекомендация принята владельцем 2026-12-08. Общий план и границы:
`PLAN_service_development.md`. Перед началом — свежий main и текущий код;
существующие API/подсистемы переиспользовать, заглушки не выдавать за успех.

## Файлы и критерии приёмки

src/db/models.py; migrations/versions/; src/db/repositories/; src/tasks/check_*.py; src/tasks/notify_*.py; webapp/src/screens/DomainScreen.tsx

First fetch не событие изменения. Очередь не подменяет snapshot поздним кэшем. Нет хранения контактов WHOIS/секретов в истории. Пагинация, ownership, retention и экспорт пользовательской истории; реальные локали RU/EN для было/стало.

## Проверки и выпуск

Тесты реальных контрактов, внутренние моки spec/autospec; минимум один
renderer-тест с настоящими локалями. Async I/O и БД только через репозитории.
При изменении схемы — миграция от актуального single head, round-trip на
Postgres; необходимость и схема фиксируются после чтения кода/ADR.
Ruff/Black/mypy, frontend build/test если затронут, полный CI, handoff validate.
Отчёт в docs/sessions; реальная проверка владельцем отдельно от автотестов.
Перед любым production deploy/migration — свежий проверенный ручной бекап,
снимок релиза и план отката. Один таск — одна ветка — один PR.
