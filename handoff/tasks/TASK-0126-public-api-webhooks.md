---
id: TASK-0126
title: API и исходящие подписанные webhooks
status: open
milestone: collaboration
adr: ""
area: code
depends_on: [TASK-0111, TASK-0114]
branch: ""
owner: ""
session: ""
pr: ""
created: 2026-12-08
---

# TASK-0126 — API и исходящие подписанные webhooks

## Цель и контекст

Личный read API и opt-in доставка событий в системы пользователя. Перед реализацией ADR token scopes/rotation, quotas, SSRF, подпись, retries и event versioning.

Рекомендация принята владельцем 2026-12-08. Общий план и границы:
`PLAN_service_development.md`. Перед началом — свежий main и текущий код;
существующие API/подсистемы переиспользовать, заглушки не выдавать за успех.

## Файлы и критерии приёмки

src/bot/webapp/; src/services/; src/tasks/; src/db/repositories/; docs/

API не раскрывает чужие портфели; tokens отзываются и ограничиваются scope. Webhook подписан, имеет event id, bounded retry/backoff и idempotency; запрет private адресов/redirect rebinding. Без хранения raw initData/секретов в логах. Бесплатность и справедливые лимиты сохраняются.

## Проверки и выпуск

Тесты реальных контрактов, внутренние моки spec/autospec; минимум один
renderer-тест с настоящими локалями. Async I/O и БД только через репозитории.
При изменении схемы — миграция от актуального single head, round-trip на
Postgres; необходимость и схема фиксируются после чтения кода/ADR.
Ruff/Black/mypy, frontend build/test если затронут, полный CI, handoff validate.
Отчёт в docs/sessions; реальная проверка владельцем отдельно от автотестов.
Перед любым production deploy/migration — свежий проверенный ручной бекап,
снимок релиза и план отката. Один таск — одна ветка — один PR.
