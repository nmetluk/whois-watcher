---
id: TASK-0145
title: Node dev tooling: security refresh и compatibility
status: done
milestone: webapp-audit-followup
adr: ""
area: infra
depends_on: [TASK-0135, TASK-0141, TASK-0144]
branch: task/0145-node-dev-tooling-security-refresh
owner: codex
session: docs/sessions/2026-12-11_task-0145-node-dev-tooling-security-refresh.md
pr: https://github.com/nmetluk/whois-watcher/pull/104
created: 2026-12-10
issue: https://github.com/nmetluk/whois-watcher/issues/103
validated_head_sha: f4e547c0ecaddddee370f5a9daa7555cdd377b8f
merge_commit: 1073f1e8a5037ce6e57376760b02ca271deace23
---

# TASK-0145 — Node dev tooling security refresh

## Основание и статус

TASK-0135 сохранил Node inventory18 affected dev nodes при omit-dev0; primary
matrix/evidence в [dependency triage](../../docs/sessions/2026-12-10_task-0135-dependency-triage.md).
Это исторический inventory, не утверждение текущей уязвимости/инцидента или
безопасности. TASK-0141 исправляет ESLint code/CI gate и не скрывает этот долг.
Отдельный follow-up создан CLI после сверки GitHub. 2026-12-10 назначен
после принятой0144/PR #102: [Issue #103](https://github.com/nmetluk/whois-watcher/issues/103).
Ниже — конкретное назначение; clean main/hooks/CLI claim, другие задачи не брать.

## Scope и инварианты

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


## Конкретное назначение после TASK-0144 — 2026-12-10

TASK-0144 принят, merge `88389d8f3e7adc14bb636242f02c286ace1a00b5`.
Fresh clean main/frozen dependencies/hooks/CLI claim --owner codex, одна ветка
`task/0145-node-dev-tooling-security-refresh`, один PR. Старую ветку144/чужие
checkout сохранить. Dependencies0135/0141/0144 должны быть done. Единственное
назначение — эта145/Issue103; audit146/conditional143/147 не брать.

### Baseline / решение / разрешённые изменения

- Fresh npm ci от current package-lock, npm audit --json и --omit=dev с raw
  records/unique GHSA/affected packages/dependency nodes/paths. Исторические18
  affected dev nodes и omit-dev0 из0135 не текущий результат и не incidents.
  Изучить npm explain/primary GHSA/upstream release/metadata/patch ranges,
  prerequisites/reachability для dev server/build/CI vs deployed static bundle.
  Не объявлять dev-only принципиально unreachable или omit-dev0 нулевым риском.
- Подобрать patched stable поддерживаемый graph dev/build/tooling: Vite/Vitest/
  ESLint/TS/plugins/jsdom и нужные транзитивные зависимости. **Обоснованные dev
  major upgrades разрешены в рамках совместимости** — конкретные версии по
  первичным источникам, before/after resolver/engine/peer matrix в session/Issue,
  не blind npm audit fix --force/новые advisory ignores/удаление tools/tests.
- Current CI Node22, reviewer local26. Сохранить поддерживаемый CI22 и явно
  проверить engine/peer ranges + npm ci/lint0/test/build на нём. Local26 не
  доказательство поддержки22. Новый Node CI major/minimum или повышение browser
  target сначала обоснованным вопросом в Issue; до него продолжать независимую
  triage/совместимые fixes. Не скрывать EBADENGINE/peer warnings или unsupported
  overrides успешным exit code/--force. Прямые runtime React/ReactDOM/fonts/
  icons и Python graph/override143/pytest cap147 не менять молча.
- Разрешены package.json dev constraints/package-lock, минимальные build/test/
  lint config и необходимые typed fixture/source compatibility adaptations.
  Нет product UX redesign/новых API/реконструкции UI. Runtime DTO/validation/
  locales/hooks behavior должны сохраняться. Существенный runtime graph/engine/
  peer/override/schema departure или отсутствие patched supported решения —
  precise question с primary/resolver evidence в Issue до такой правки.
- Lint0/rules/severity/full source-test coverage не снижать, existing380 tests
  и icon checks не удалять/skip. Hooks pending/input/File/manual retry/query/
  filter/group/sort/page/scroll/card-back/late/unmount/StrictMode и current saved
  RU/EN, DENIC unknown/SSL whitespace/CSV framing/DTO guards сохраняются.
- Workflow изменения только необходимые согласованной compat, без смены VDS/
  fork routing/permissions/timeouts/concurrency/random ports/tmpfs/cache trust;
  Python backend/DB/models/migrations/ADR047/import SQL/auth/rate policy не
  менять. Новых production/external/load/Telegram-network probes/PoC нет.

### Проверки и результат

Fresh baseline/final matrix: точный Node/npm/interpreters, pinned graph/paths/
engine+peer support, raw/alias/GHSA/ranges/primary sources/fix/reachability/
resolved/deferred. Audit0 только scoped known feed/date, не отсутствие рисков;
не скрывать unresolved records и не удалять packages ради красивого счётчика.
Если fix невозможен без неподдерживаемой пары, вынести конкретный вопрос,
продолжая independent triage. Бизнес-код не менять ради новых defaults tools.

Frozen npm ci + lint0/test/build/tsc/icon, existing и meaningful compatibility
regressions затронутых tool paths, реальный CI Node22. Полный PG/Redis/migrations/
Ruff/Black/mypy/backend2123+ suite и Handoff/mandatory hooks/links/diff сохраняются.
Новые tests объяснить, старые counts/guards не ослаблять. Session/PR body/Issue
с before/after evidence, code CI→non-draft/CLI submit→отдельный status commit→
full final-SHA CI→архитектурное review. Самостоятельно done/merge/production/
deploy/schema migrations и следующие задачи не выполнять. Future production
по-прежнему потребует отдельного поручения и свежего verified pg_dump.
