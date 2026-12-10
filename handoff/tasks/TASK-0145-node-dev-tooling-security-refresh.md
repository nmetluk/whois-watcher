---
id: TASK-0145
title: Node dev tooling: security refresh и compatibility
status: open
milestone: webapp-audit-followup
adr: ""
area: infra
depends_on: [TASK-0135, TASK-0141]
branch: ""
owner: ""
session: ""
pr: ""
created: 2026-12-10
---

# TASK-0145 — Node dev tooling security refresh

## Основание и статус

TASK-0135 сохранил Node inventory18 affected dev nodes при omit-dev0; primary
matrix/evidence в [dependency triage](../../docs/sessions/2026-12-10_task-0135-dependency-triage.md).
Это исторический inventory, не утверждение текущей уязвимости/инцидента или
безопасности. TASK-0141 исправляет ESLint code/CI gate и не скрывает этот долг.
Отдельный follow-up создан CLI после сверки GitHub, остаётся open/unassigned:
claim/fixes сейчас не разрешены. Текущее назначение — только0141.

## При будущем назначении

Fresh main/отдельная ветка task/0145-node-dev-tooling-security-refresh/один PR.
Получить актуальные npm audit full/omit-dev и первичные GHSA/upstream release
metadata; различать affected packages/dependency nodes/records, runtime vs
build/dev, условия применимости и reachable tooling paths. Без эксплуатационных,
внешних/нагрузочных probes. Не считать omit-dev0 доказательством отсутствия риска.

Подобрать совместимые исправленные Node dev/build/tooling versions/constraints,
обосновать package-lock diff и Node engine/ESLint/TS/Vite/Vitest/React hook
совместимость. Existing lint0/test/build/icon gate и VDS/forks CI сохранить.
Без blanket advisory ignore/подавления warnings/tests/линт правил. Нужные
major migrations или существенный source adaptation сначала вынести в Issue
после конкретного resolver/release evidence; не смешивать product redesign.

Baseline/final matrix с advisory primary sources/fix/reachability/deferred и
runtime/build разграничением, frozen npm ci, lint/test/build/full backend+
frontend PG/Redis CI, hooks/handoff/session. Не трогать Python dev0144/runtime
metadata exception0143/DB schema/production. Любые будущие deploy требуют
отдельного поручения и свежего verified pg_dump. Сдача через CLI submit после
зелёного code CI, отдельный status commit/final SHA CI/review, без self-merge.
