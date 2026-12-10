---
id: TASK-0146
title: Audit WebApp remediation and tooling
status: open
milestone: webapp-audit-followup
adr: ""
area: audit
depends_on: [TASK-0134, TASK-0144, TASK-0145]
branch: ""
owner: ""
session: ""
pr: ""
created: 2026-12-10
---

# TASK-0146 — комплексный аудит remediation/tooling

## Основание и статус

AGENTS.md требует отдельный комплексный аудит после крупного раздела. После
принятых F01…F08 fixes и dev refresh0144/0145 нужна независимая проверка всего
изменённого слоя. Сейчас task **open/unassigned**, claim/audit/fixes не назначены.
Зависимости0134/0144/0145 должны быть done; назначаться будет новой отдельной
сессии после авторов реализаций. Текущее назначение — только0144.

## При будущем назначении

Clean актуальный main/hooks/одна audit ветка/PR, зафиксировать audited SHA,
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
