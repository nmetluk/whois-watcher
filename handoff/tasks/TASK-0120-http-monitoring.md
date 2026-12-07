---
id: TASK-0120
title: Мониторинг HTTP/HTTPS ответа сайта
status: open
milestone: new-monitoring
adr: ""
area: code
depends_on: [TASK-0114]
branch: ""
owner: ""
session: ""
pr: ""
created: 2026-12-08
---

# TASK-0120 — Мониторинг HTTP/HTTPS ответа сайта

## Цель и контекст

Опциональная проверка статуса, redirect chain и latency дополнительно к существующему SSL monitoring. Сначала ADR сети/SSRF/нагрузки и политика подтверждения сбоя.

Рекомендация принята владельцем 2026-12-08. Общий план и границы:
`PLAN_service_development.md`. Перед началом — свежий main и текущий код;
существующие API/подсистемы переиспользовать, заглушки не выдавать за успех.

## Файлы и критерии приёмки

src/config/; src/db/models.py; migrations/versions/; src/services/; src/tasks/; webapp/src/screens/DomainScreen.tsx

Opt-in; запрет private/link-local/metadata адресов и DNS-rebinding, проверка каждого redirect. Ограничены body/redirects/concurrency/timeouts. DNS error не выдаётся за HTTP 500, повторы/восстановление не спамят. Новая миграция и real Postgres тесты.

## Проверки и выпуск

Тесты реальных контрактов, внутренние моки spec/autospec; минимум один
renderer-тест с настоящими локалями. Async I/O и БД только через репозитории.
При изменении схемы — миграция от актуального single head, round-trip на
Postgres; необходимость и схема фиксируются после чтения кода/ADR.
Ruff/Black/mypy, frontend build/test если затронут, полный CI, handoff validate.
Отчёт в docs/sessions; реальная проверка владельцем отдельно от автотестов.
Перед любым production deploy/migration — свежий проверенный ручной бекап,
снимок релиза и план отката. Один таск — одна ветка — один PR.
