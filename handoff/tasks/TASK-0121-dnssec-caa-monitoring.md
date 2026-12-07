---
id: TASK-0121
title: Регулярный контроль DNSSEC и CAA
status: open
milestone: new-monitoring
adr: ""
area: code
depends_on: [TASK-0112]
branch: ""
owner: ""
session: ""
pr: ""
created: 2026-12-08
---

# TASK-0121 — Регулярный контроль DNSSEC и CAA

## Цель и контекст

Дополнить разовый DNS report периодическим контролем DS/DNSKEY/CAA и корректности DNSSEC; определить источники и методы в ADR.

Рекомендация принята владельцем 2026-12-08. Общий план и границы:
`PLAN_service_development.md`. Перед началом — свежий main и текущий код;
существующие API/подсистемы переиспользовать, заглушки не выдавать за успех.

## Файлы и критерии приёмки

src/dns_report/; src/dns_monitor/; src/tasks/; src/db/repositories/; src/locales/

Отсутствие DNSSEC/CAA не автоматически авария. Валидированное нарушение цепочки отличается от отсутствия/сбоя резолвера; учтён rollover. Baseline/confirmation/retention и opt-in протестированы, RU/EN объясняют наблюдение.

## Проверки и выпуск

Тесты реальных контрактов, внутренние моки spec/autospec; минимум один
renderer-тест с настоящими локалями. Async I/O и БД только через репозитории.
При изменении схемы — миграция от актуального single head, round-trip на
Postgres; необходимость и схема фиксируются после чтения кода/ADR.
Ruff/Black/mypy, frontend build/test если затронут, полный CI, handoff validate.
Отчёт в docs/sessions; реальная проверка владельцем отдельно от автотестов.
Перед любым production deploy/migration — свежий проверенный ручной бекап,
снимок релиза и план отката. Один таск — одна ветка — один PR.
