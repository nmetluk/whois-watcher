---
id: TASK-0129
title: Аудит завершённого WebApp и выпуска
status: open
milestone: audit
adr: ""
area: audit
depends_on: [TASK-0104, TASK-0105, TASK-0106, TASK-0107, TASK-0108, TASK-0109, TASK-0110, TASK-0113, TASK-0114, TASK-0127, TASK-0128]
branch: ""
owner: ""
session: ""
pr: ""
created: 2026-12-08
---

# TASK-0129 — Аудит завершённого WebApp и выпуска

## Цель и контекст

Отдельной сессией провести security/architecture/performance/test/dependencies/cross-platform аудит базового этапа и real-world UX.

Рекомендация принята владельцем 2026-12-08. Общий план и границы:
`PLAN_service_development.md`. Перед началом — свежий main и текущий код;
существующие API/подсистемы переиспользовать, заглушки не выдавать за успех.

## Файлы и критерии приёмки

handoff/audits/; docs/sessions/; handoff/STATE.md

Отчёт с severity/evidence/remediation, проверка backup/release/ownership и портфеля большого размера. Блокеры исправлены отдельными задачами до закрытия этапа; архитектурные вопросы отражены в STATE.

## Проверки и выпуск

Тесты реальных контрактов, внутренние моки spec/autospec; минимум один
renderer-тест с настоящими локалями. Async I/O и БД только через репозитории.
При изменении схемы — миграция от актуального single head, round-trip на
Postgres; необходимость и схема фиксируются после чтения кода/ADR.
Ruff/Black/mypy, frontend build/test если затронут, полный CI, handoff validate.
Отчёт в docs/sessions; реальная проверка владельцем отдельно от автотестов.
Перед любым production deploy/migration — свежий проверенный ручной бекап,
снимок релиза и план отката. Один таск — одна ветка — один PR.


## Дополнительный вход аудита от TASK-0104

В отчёте `docs/sessions/2026-12-09_task-0104-webapp-add-domain-resume.md`
исполнитель зафиксировал 18 advisories в tooling graph при 0 runtime
advisories на момент его проверки. На аудите перепроверить актуальный
lockfile через npm audit, классифицировать production/build/CI exposure,
предложить безопасное обновление и проверить Vitest/jsdom/Node 22 и build.
Исторические числа не считать текущим результатом аудита; зависимости
не обновлять молча вне согласованного scope.
