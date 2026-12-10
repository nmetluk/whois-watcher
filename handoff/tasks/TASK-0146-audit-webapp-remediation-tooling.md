---
id: TASK-0146
title: Audit WebApp remediation and tooling
status: done
milestone: webapp-audit-followup
adr: ""
area: audit
depends_on: [TASK-0134, TASK-0144, TASK-0145]
branch: task/0146-audit-webapp-remediation-tooling
owner: codex
session: docs/sessions/2026-12-11_task-0146-audit-webapp-remediation.md
pr: https://github.com/nmetluk/whois-watcher/pull/106
created: 2026-12-10
issue: https://github.com/nmetluk/whois-watcher/issues/105
validated_head_sha: 9335ee2dd42ea28663271154deda10898ceaff5a
merge_commit: b1dadc31a535b1b3082b2eeb992d5333ac04cb1f
---

# TASK-0146 — комплексный аудит remediation/tooling

## Основание и статус

AGENTS.md требует отдельный комплексный аудит после крупного раздела. После
принятых F01…F08 fixes и dev refresh0144/0145 нужна независимая проверка всего
изменённого слоя. 2026-12-11 назначена
новой отдельной аудиторской сессии: [Issue #105](https://github.com/nmetluk/whois-watcher/issues/105).
Зависимости0134/0144/0145 done. PR #104 принят, merge
`1073f1e8a5037ce6e57376760b02ca271deace23`; actual audited main SHA после
собственного fetch зафиксировать отдельно. Авторы реализаций не берут этот claim.
Статус open до CLI claim новой сессии; fixes/другие задачи не назначены.

## Конкретное назначение — 2026-12-11

Clean отдельный clone от актуального origin/main, frozen dependencies/hooks/
CLI claim TASK-0146 --owner codex, одна ветка
`task/0146-audit-webapp-remediation-tooling`, один PR. Прежние/чужие checkout
сохранить. Зафиксировать audited SHA,
прочитать исходный audit0134 и remediation135–142/ADR047/tooling144–145/reviews/
CI evidence, не переносить их статус автоматически в вывод нового аудита.
Независимо проверить безопасность/архитектуру/performance/test quality/
dependencies/cross-platform handoff/CI по исходникам, ordinary bounded synthetic
PG/Redis/HTTP/frontend regressions и primary dependency metadata. Без production,
внешних/нагрузочных/Telegram-network probes, PoC или старых experimental scripts.

Особое внимание: ownership/ID bounds/bulk actual counts, portfolio runtime DTO/
SQL paging/aggregate predicates, API admission/active Limits/429-503/fail-closed,
T-C-I atomicity/SQL receipt/epoch-token fencing/download initial eligibility,
unknown COMMIT/source cancellation, transient original followups/ops diagnostics,
import chunks/quotas/order/rollback, query/CSV framing/control chars, React
StrictMode/late/unmount/pending/scroll/manual retry и реальный lint0 CI.
Проверить что tests падают при потере существенных guards, не маскируют drift.

Сверить dev/runtime inventories после144/145 и известные conditional metadata
исключение143 и pytest/AnyIO cap147, не скрывать остатки/не снимать override или cap без их отдельного gate.
VDS/fork permissions/timeouts/ports/tmpfs и Python3.11/3.12/стандартный CLI
workflow проверяются по коду/CI; отсутствие настоящего Windows/mobile/production
run записать как limitation, не имитировать успешный real-world smoke.

## Проверяемое основание

- Исходный audit0134: [AUDIT-2026-12-10](../audits/AUDIT-2026-12-10-webapp-0104-0110.md).
  Review/merge доказательства каждого исправления — STATE/ACTIVE и session reports.
- Финальные tooling reviews: [Python PR102](https://github.com/nmetluk/whois-watcher/pull/102#pullrequestreview-6287895926),
  [Node PR104](https://github.com/nmetluk/whois-watcher/pull/104#pullrequestreview-6288690431).
  Latest exact-head CI2123 backend/380 frontend — evidence, а не новый audit result.
- Локально reviewer Node26, actual CI22.23.5/npm10.9.9, executor22.24.0;
  Python3.11/3.12. Fresh inventories явно отделять от исторических counts,
  build/dev от runtime, records/affected nodes/unique IDs от incidents.
- ADR047 accepted implementation — docs/outbox-design.md, migration
  20261210_whois_intents; source/cache+receipt/fencing/commit semantics проверять
  независимо, не обещать exactly-once Telegram delivery или historical backfill.

## Результат и границы

Только audit/docs/свой task metadata+INDEX/session, product/schema/workflows/
locks не менять. Report в handoff/audits/AUDIT-YYYY-MM-DD-webapp-remediation.md,
severity/evidence/source paths/ordinary regression/impact/fix direction, чёткие
limits и fix-then-go/go decision. Findings не реализовывать в том же audit PR;
последующие назначения/Issue/task creation и merge остаются за архитектором.

Session/ссылки/diff/hooks/handoff/full current-head CI→CLI submit→status commit
→final-SHA CI→review, не done/self-merge/deploy. Аудит не заменяет общий release
TASK-0129 или обязательный verified pg_dump перед будущим production. Остальной
принятый план19рекомендаций/TASK-0111…0131 сохраняется.
