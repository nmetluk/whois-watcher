---
id: TASK-0100
title: WebApp: восстановить запуск и безопасное обновление статики
status: done
milestone: operations
adr: ""
area: code
depends_on: []
branch: task/0100-webapp-launch
owner: Codex
session: docs/sessions/2026-12-05_task-0100-webapp-launch.md
pr: https://github.com/nmetluk/whois-watcher/pull/62
created: 2026-12-05
merge_commit: fa308d69e785ddd3ef84cdea4a4350ec17641849
---

# TASK-0100 — Восстановление запуска WebApp

## Цель

Устранить обнаруженные дефекты раздачи WebApp и сделать последующие
обновления статики безопасными для открытых Telegram-клиентов.

## Контекст

Пользователь сообщает о белом экране на телефоне. На сервере обнаружены
устаревшая сборка с демонстрационными данными, отсутствие управления кэшем
HTML, SPA fallback вместо 404 для отсутствующего JavaScript и запрет
Telegram Web во frame-ancestors. Последний дефект относится к веб-клиенту
и сам по себе не доказывает причину белого экрана на телефоне.
Адрес Main Mini App в BotFather управляется отдельно от меню Bot API.

## Изменения

- Frontend: понятная ошибка авторизации, React error boundary, target ES2020.
- CI: обязательная сборка WebApp на Node 22.
- Nginx runbook: no-cache для entrypoint, no-store для API,
  отдельная раздача assets с 404, разрешение Telegram Web.
- Stdlib deploy script: проверка свежего бекапа, отдельная сборка,
  сохранение старых assets, атомарное переключение index.html.

## Миграции БД

Не требуются.

## Инварианты и проверки

- Неполная сборка не заменяет работающий HTML.
- Старые content-hashed assets сохраняются и не перезаписываются.
- Отсутствующий, пустой или устаревший бекап блокирует деплой.
- npm build, pytest, Ruff/Black, handoff validate и GitHub CI.

## Критерии приёмки

- [x] Исправления реализованы и проверены на сервере.
- [x] Добавлены тесты безопасного обновления.
- [x] Создан отчёт с ограничениями проверки и инцидентом ранней сборки.
- [ ] Владелец подтверждает запуск на телефоне; при необходимости меняет
  Main Mini App URL в BotFather.
- [ ] PR проходит CI и ревью.
