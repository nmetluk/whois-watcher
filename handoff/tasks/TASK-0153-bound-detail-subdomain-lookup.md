---
id: TASK-0153
title: Ограничить запрос подписок отображаемыми поддоменами карточки
status: done
milestone: service-core-remediation
adr: ""
area: code
depends_on: [TASK-0129]
branch: task/0153-bound-detail-subdomain-lookup
owner: codex
session: docs/sessions/2026-12-14_executor-task-0153.md
pr: https://github.com/nmetluk/whois-watcher/pull/130
created: 2026-12-13
issue: https://github.com/nmetluk/whois-watcher/issues/124
validated_head_sha: 6d8d3f8633ba1ee7918636c832202beb3495aa0a
merge_commit: fa48e659849b41db3c5ab02143959b17227dd5c0
---

# TASK-0153 — Ограничить запрос подписок отображаемыми поддоменами карточки

## A129-04 · P3

В `src/bot/webapp/api.py` обработчик `domain_detail` передаёт все имена CT-кэша в `DomainRepository.bulk_existing_for_user`, а показывает первые 100. Стоимость запроса растёт даже при неизменном размере ответа.

Отобрать отображаемые имена до запроса признака подписки. Сохранить порядок, исходный лимит, Unicode-представление, права владельца и форму ответа. Учесть пустой кеш и старые записи. В регрессии проверить пустой список, границу 100 и список длиннее границы. Сверить фактические аргументы запроса с именами, возвращёнными пользователю, и признаки для собственной подписки и чужого владельца. Зафиксировать размер запроса отдельно от размера ответа. Изменения хранилища и политики сбора CT в задачу не входят.

[Аудит TASK-0129](../audits/AUDIT-2026-12-13-service-core.md) · [Issue](https://github.com/nmetluk/whois-watcher/issues/124).
