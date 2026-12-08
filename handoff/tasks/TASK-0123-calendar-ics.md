---
id: TASK-0123
title: Личный ICS календарь доменов и сертификатов
status: open
milestone: portfolio-tools
adr: ""
area: code
depends_on: [TASK-0113]
branch: ""
owner: ""
session: ""
pr: ""
created: 2026-12-08
---

# TASK-0123 — Личный ICS календарь доменов и сертификатов

## Цель и контекст

Экспортировать WHOIS/SSL сроки в ICS с часовыми поясами и стабильными UID. Сначала ADR для модели доступа к подписке и отзыва секретных ссылок.

Рекомендация принята владельцем 2026-12-08. Общий план и границы:
`PLAN_service_development.md`. Перед началом — свежий main и текущий код;
существующие API/подсистемы переиспользовать, заглушки не выдавать за успех.

## Файлы и критерии приёмки

src/bot/webapp/api.py; src/services/; src/db/repositories/; webapp/src/screens/CalendarScreen.tsx

Только свои домены, отзыв доступа работает. Непубличные сроки не выдумываются; продление обновляет тот же event UID. Escape/line folding/UTF-8 и тесты реального ICS parser; snapshot-download без публичной ссылки допустим первым этапом.

## Проверки и выпуск

Тесты реальных контрактов, внутренние моки spec/autospec; минимум один
renderer-тест с настоящими локалями. Async I/O и БД только через репозитории.
При изменении схемы — миграция от актуального single head, round-trip на
Postgres; необходимость и схема фиксируются после чтения кода/ADR.
Ruff/Black/mypy, frontend build/test если затронут, полный CI, handoff validate.
Отчёт в docs/sessions; реальная проверка владельцем отдельно от автотестов.
Перед любым production deploy/migration — свежий проверенный ручной бекап,
снимок релиза и план отката. Один таск — одна ветка — один PR.
