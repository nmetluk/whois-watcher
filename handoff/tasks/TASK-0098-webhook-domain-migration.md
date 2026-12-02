---
id: TASK-0098
title: Перенос webhook и WebApp на новый домен
status: blocked
milestone: operations
adr: ""
area: infra
depends_on: []
branch: task/0098-webhook-domain-migration
owner: Codex
session: docs/sessions/2026-12-02_task-0098-webhook-domain-migration.md
pr: https://github.com/nmetluk/whois-watcher/pull/60
created: 2026-12-02
blocked_reason: Production migration complete; report PR #60 CI blocked by inherited Ruff errors in unchanged src/bot/webapp/api.py and tests/integration/test_groups_integration.py
---

# TASK-0098 — Перенос webhook и WebApp на новый домен

## Цель

По прямому запросу владельца диагностировать недоставку команд Telegram,
дождаться новой DNS-записи и перенести публичный endpoint на выбранный домен.
Адреса, секреты и подробные операционные данные остаются в приватном runbook.

## Выполнено

- Установлена причина: DNS старого webhook указывает на посторонний сервер.
- После подтверждения новой записи авторитетными DNS снят и проверен ручной
  бекап БД; сохранены исходные конфиги.
- Настроены nginx, TLS с автопродлением, webhook и ссылки WebApp.
- Контейнеры приложения пересозданы на прежнем образе; БД и Redis сохранены.
- Мониторинг проверяет публичный HTTPS endpoint, включая DNS и TLS.
- Проверены внешняя доступность, Telegram webhook, меню WebApp и зависимости.

## Проверки и ограничения

См. per-session отчёт. Миграций и изменений Python/TypeScript-кода нет.
Владелец выполняет финальную проверку команд и mini-app в своём Telegram.

## Definition of Done

- Публичный HTTPS и WebApp доступны; webhook зарегистрирован на новом адресе.
- Telegram не сообщает ошибок доставки; контейнеры и мониторинг исправны.
- Приватный runbook обновлён; публичный отчёт опубликован через отдельный PR.
