---
id: TASK-0111
title: История домена: было → стало
status: claimed
milestone: notification-clarity
adr: "051"
area: code
depends_on: [TASK-0104]
branch: task/0111-domain-change-history
owner: codex
session: docs/sessions/2026-12-14_executor-task-0111-implementation.md
pr: https://github.com/nmetluk/whois-watcher/pull/132
created: 2026-12-08
issue: https://github.com/nmetluk/whois-watcher/issues/131
---

# TASK-0111 — История домена: было → стало

## Цель и контекст

Добавить сохраняемую пользовательскую историю WHOIS/DNS/SSL/email изменений со снимками old/new, временем обнаружения, источником и состоянием доставки. Перед реализацией оформить ADR схемы/retention.

Рекомендация принята владельцем 2026-12-08. Общий план и границы:
`PLAN_service_development.md`. Перед началом — свежий main и текущий код;
существующие API/подсистемы переиспользовать, заглушки не выдавать за успех.

## Проект до реализации

В первом draft PR описать хранение изменений на примере реальных путей WHOIS, DNS, SSL и email. Предложить привязку к владельцу и подписке, разрешённые поля снимка, срок хранения, правила повторной обработки, состояния доставки и контракт чтения и экспорта. Для DNS разобрать ротацию IP при прежних NS, для email — повторное наблюдение тех же DKIM-селекторов. Отдельно разобрать историю после удаления и повторного добавления домена. Исполнитель передаёт проект в [Issue #131](https://github.com/nmetluk/whois-watcher/issues/131) и продолжает реализацию в той же задаче после согласования ADR.

## Пакет первой фазы — предложен 2026-12-14

[Конкретный проект](../../docs/domain-history-design.md) и
[proposed ADR051](../../docs/decisions.md#051-история-изменений-домена-task-0111)
выносят D1–D6 на решение архитектора; source inventory и проверки —
[session](../../docs/sessions/2026-12-14_executor-task-0111-design.md).
[Первое review](https://github.com/nmetluk/whois-watcher/pull/132#pullrequestreview-6325465038)
потребовало R111-01 (stale observation/receipt) и R111-02 (old consumer rollback
fence); revision в design описывает протокол/последовательности/будущие controls.
До письменного approval: claimed / draft PR / proposed ADR, только документы.
Проект не разрешает реализацию, DDL, миграцию или production. Не submit,
in_review/done/validated_head_sha; продолжение после решения в этой же ветке/PR.

## Файлы и критерии приёмки

src/db/models.py; migrations/versions/; src/db/repositories/; src/tasks/check_*.py; src/tasks/notify_*.py; webapp/src/screens/DomainScreen.tsx

First fetch не событие изменения. Очередь не подменяет snapshot поздним кэшем. Нет хранения контактов WHOIS/секретов в истории. Пагинация, ownership, retention и экспорт пользовательской истории; реальные локали RU/EN для было/стало.

## Проверки и выпуск

Тесты реальных контрактов, внутренние моки spec/autospec; минимум один
renderer-тест с настоящими локалями. Async I/O и БД только через репозитории.
При изменении схемы — миграция от актуального single head, round-trip на
Postgres; необходимость и схема фиксируются после чтения кода/ADR.
Ruff/Black/mypy, frontend build/test если затронут, полный CI, handoff validate.
Отчёт в docs/sessions; реальная проверка владельцем отдельно от автотестов.
Перед любым production deploy/migration — свежий проверенный ручной бекап,
снимок релиза и план отката. Один таск — одна ветка — один PR.

## Решение архитектора по первой фазе

14 декабря 2026 года принят проект ADR051 на коммите `f87f836`. Реализация ведётся в действующем PR #132. Критерии проверки поздних результатов, повторной подписки, чтения и экспорта зафиксированы в решении и принятой редакции проекта. [Решение](https://github.com/nmetluk/whois-watcher/issues/131#issuecomment-7689840498) · [Проект](https://github.com/nmetluk/whois-watcher/blob/f87f8360402fe3267e7e7f94b8b3a568359f63fb/docs/domain-history-design.md).
