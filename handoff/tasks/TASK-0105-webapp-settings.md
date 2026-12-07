---
id: TASK-0105
title: WebApp: реальные настройки и профиль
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

# TASK-0105 — WebApp: реальные настройки и профиль

## Цель и контекст

Подключить SettingsScreen к read/write API. Показывать настоящие настройки, сохранять язык, timezone, час рассылки и дни WHOIS/SSL с серверной валидацией.

Рекомендация принята владельцем 2026-12-08. Общий план и границы:
`PLAN_service_development.md`. Перед началом — свежий main и текущий код;
существующие API/подсистемы переиспользовать, заглушки не выдавать за успех.

## Файлы и критерии приёмки

src/bot/webapp/api.py; src/db/repositories/users.py; webapp/src/screens/MoreScreen.tsx; webapp/src/locales/

Неверные timezone/дни/типы дают 400, а не невалидную запись. Поле language соответствует ORM, без default_language drift. Перезагрузка сохраняет выбор. Данные профиля и счётчики не заменяются фиктивными значениями при ошибке.

## Проверки и выпуск

Тесты реальных контрактов, внутренние моки spec/autospec; минимум один
renderer-тест с настоящими локалями. Async I/O и БД только через репозитории.
При изменении схемы — миграция от актуального single head, round-trip на
Postgres; необходимость и схема фиксируются после чтения кода/ADR.
Ruff/Black/mypy, frontend build/test если затронут, полный CI, handoff validate.
Отчёт в docs/sessions; реальная проверка владельцем отдельно от автотестов.
Перед любым production deploy/migration — свежий проверенный ручной бекап,
снимок релиза и план отката. Один таск — одна ветка — один PR.

## Паритет с существующими настройками бота

В карточке домена завершить доступ к уже существующим WHOIS/SSL/DNS/email/
subdomain toggle'ам и overrides, включая mute_ip_same_ns. Использовать
явный серверный whitelist и репозитории; неизвестное поле не принимается
молча и не создаёт фиктивный success. Partial patch сохраняет остальные
настройки. Выбранный пользователем язык приоритетнее языка устройства;
Telegram language используется только как начальный fallback.
