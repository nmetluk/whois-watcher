---
id: TASK-0103
title: WebApp: контроль загрузки и компактные иконки
status: done
milestone: operations
adr: ""
area: code
depends_on: []
branch: task/0103-webapp-reliability
owner: Codex
session: docs/sessions/2026-12-06_task-0103-webapp-reliability.md
pr: https://github.com/nmetluk/whois-watcher/pull/65
created: 2026-12-06
merge_commit: 1a7bf178a213d6766b8d8f0004fbf54929fb90c1
---

# TASK-0103 — Контроль загрузки и компактные иконки WebApp

## Цель

Обнаруживать дефекты выдачи WebApp, невидимые обычному health endpoint,
и сократить загрузку на телефонах без изменения набора иконок.

## Реализация

- Opt-in ARQ cron раз в пять минут: HTML/root/module/styles, same-origin
  непустые JS/CSS правильного MIME, 401 JSON на API без авторизации.
- Ограничены размер HTML, число assets, таймауты запросов; нет редиректов.
- Существующий AlertService и Redis dedup; без ответов API в логах/алертах.
- Material Symbols subset: 74 используемые иконки, сохранены variable axes
  и Apache license, 5.35 MB → 96.7 kB.
- Генератор и npm prebuild защищают от отсутствующих новых иконок.

## Проверки

13 тестов HTTP smoke/cron, включая 200 HTML вместо JS, 404, cross-origin,
неожиданный API response, oversized HTML и opt-in. Моки spec/autospec.
TypeScript/Vite build, проверка всех 74 ligatures, Ruff/Black/mypy/pytest.

## Миграции и границы

Не требуются. Полный authenticated Telegram flow не имитируется. Production
и включение cron отражаются в отчёте отдельно. Frontend CI из PR #62
сохраняется при объединении; изменения main.tsx совместимы по смыслу.
