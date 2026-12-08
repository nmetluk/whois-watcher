---
id: TASK-0113
title: Свежесть данных отдельно для WHOIS/DNS/SSL/email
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

# TASK-0113 — Свежесть данных отдельно для WHOIS/DNS/SSL/email

## Цель и контекст

В карточке домена показывать last successful check, last attempted check, next check и ошибку обновления отдельно по подсистемам.

Рекомендация принята владельцем 2026-12-08. Общий план и границы:
`PLAN_service_development.md`. Перед началом — свежий main и текущий код;
существующие API/подсистемы переиспользовать, заглушки не выдавать за успех.

## Файлы и критерии приёмки

src/db/repositories/; src/services/formatters.py; src/bot/webapp/api.py; webapp/src/screens/DomainScreen.tsx; src/locales/

Cached данные не подписаны как только что проверенные. Отсутствие публичного expiry (например .de) отличается от ошибки/нет кэша. Часовой пояс и RU/EN, отсутствие лишних сетевых запросов при открытии карточки.

## Проверки и выпуск

Тесты реальных контрактов, внутренние моки spec/autospec; минимум один
renderer-тест с настоящими локалями. Async I/O и БД только через репозитории.
При изменении схемы — миграция от актуального single head, round-trip на
Postgres; необходимость и схема фиксируются после чтения кода/ADR.
Ruff/Black/mypy, frontend build/test если затронут, полный CI, handoff validate.
Отчёт в docs/sessions; реальная проверка владельцем отдельно от автотестов.
Перед любым production deploy/migration — свежий проверенный ручной бекап,
снимок релиза и план отката. Один таск — одна ветка — один PR.
