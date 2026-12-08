---
id: TASK-0101
title: DNS: фильтр смены IP при прежних NS и достоверные уведомления
status: done
milestone: operations
adr: ""
area: code
depends_on: []
branch: task/0101-dns-stable-ns
owner: Codex
session: docs/sessions/2026-12-06_task-0101-dns-stable-ns.md
pr: https://github.com/nmetluk/whois-watcher/pull/63
created: 2026-12-06
merge_commit: 72d12e3eeda8db1d8126a7414ebab536d99b7769
---

# TASK-0101 — Уведомления о смене IP при неизменных NS

## Цель

Пользователь может выключить A/AAAA-уведомления только для проверок с
подтверждённо прежними NS. В остальных случаях уведомления сохраняются.
Оставшиеся IP-уведомления показывают прежние NS, когда это подтверждено.

## Реализация

- Per-domain mute_ip_same_ns, NOT NULL boolean default false, reversible migration.
- Новый toggle в /whois → Уведомления; восстановлены существующие DNS и
  subdomain toggle'ы, отсутствовавшие в разрешённом списке обработчика.
- Нормализация NS: регистр, конечная точка, порядок, дубликаты.
- Только два непустых равных набора подтверждают неизменность NS.
- ARQ-задача переносит снимок IP/NS из исходной проверки. Sender проверяет
  свежую настройку пользователя, не выводит неизменность из нового кэша.
- Старые queued jobs без контекста сохраняют доставку без утверждения о NS.
- Локали RU/EN, HTML escaping всех NS.

## Проверки

Тесты сравнения NS, матрица фильтра A/AAAA и RU/EN, formatter через настоящий
`t()`, callback toggle, согласованность ORM/кнопок/whitelist, entrypoint
очереди со spec/autospec. Полные проверки и migration round-trip — CI.

## Миграция

20261206_mute_ip_same_ns, down_revision от текущего единственного head
20260610_domain_group. Default false сохраняет прежнее поведение.

## Приёмка

Код и тесты проходят CI. Production и реальный Telegram тест фиксируются
отдельно, если выполнены; наличие PR не означает обновление production.
