---
id: TASK-0104
title: План развития и рабочее добавление домена в WebApp
status: done
milestone: service-core
adr: ""
area: code
depends_on: []
branch: task/0104-webapp-add-domain
owner: Codex
session: docs/sessions/2026-12-09_task-0104-webapp-add-domain-resume.md
pr: https://github.com/nmetluk/whois-watcher/pull/66
created: 2026-12-08
issue: https://github.com/nmetluk/whois-watcher/issues/70
validated_head_sha: cc19f29e3813c33983267c3b8e38ce48a756a959
merge_commit: 89807bbca245b6896a646c1da3c33830ccb43203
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

## Возобновление после приёмки handoff — 2026-12-09

Назначение: [Issue #70](https://github.com/nmetluk/whois-watcher/issues/70),
продолжение существующего [PR #66](https://github.com/nmetluk/whois-watcher/pull/66)
в `task/0104-webapp-add-domain`. TASK-0133 уже принят в main через PR #69.
Не создавать повторный claim, новую ветку или новый PR для этой реализации.

1. В чистой рабочей копии fetch origin, открыть существующую task-ветку и
   объединить свежий origin/main обычным merge без force push/rebase чужой
   истории. Разрешить конфликты с сохранением всех принятых изменений.
2. Сохранить VDS runs-on/переключатель, permissions, timeouts, случайные
   localhost-порты и tmpfs PostgreSQL/Redis, новую CLI-логику/тесты handoff.
   Frontend tests должны остаться в WebApp CI вместе с build.
3. План и TASK-0104…0131 теперь опубликованы архитектором в main как
   документация. Не перезаписывать STATE/ACTIVE устаревшей копией PR,
   не терять TASK-0132/0133 и их done/merge evidence. INDEX пересобрать CLI.
4. Через `status TASK-0104 claimed` обозначить доработку; проверить исходные
   критерии feature и frontend/backend контракты на новой базе, исправить
   выявленные дефекты внутри scope. Следующие фичи не реализовывать.
5. Создать новый session-отчёт с фактической проверкой интеграции, сохранить
   старый отчёт как историю, запушить и получить полный зелёный CI.
   Сдать текущий head через новый submit; после коммита статуса проверить
   CI финального SHA и вернуть PR архитектору без самостоятельного merge.

Если публикация workflow блокируется credential scope, не удалять CI-тесты
и не публиковать секреты: зафиксировать конкретную причину в Issue/отчёте.
Production deploy в это назначение не входит.

## Миграции и границы текущего инкремента

Миграций не требуется. Импорт исправлен на уровне общего backend контракта
AddStatus/ARQ; экран импорта/экспорта остаётся отдельной задачей TASK-0108.
Новые настройки/группы/Wishlist/статистика не объявляются реализованными
в этом инкременте. Ветка стартовала от main после слияния PR #62–65.
