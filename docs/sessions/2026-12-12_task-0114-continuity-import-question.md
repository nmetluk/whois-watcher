# TASK-0114 — Q114-11: bounded continuity consumer cold import

Исторический вопрос; [явно одобрен7637552254](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7637552254).
Текущая [implementation/session](2026-12-12_task-0114-consumer-signals.md);
ниже сохранены исходное evidence/предложение до approval. Та же claimed
ветка/draft [PR114](https://github.com/nmetluk/whois-watcher/pull/114), без submit,
validated SHA, merge/done/deploy. Production/внешние runtime probes не запускались.

## Exact evidence

Genuine A(code) f9f7ea217368409bd67f7087b5b9411a38833e59 → B(docs)
9bc9ca228a00b34b9d84f56dc2a56bc4c9147313. [CI48881182845](https://github.com/nmetluk/whois-watcher/actions/runs/48881182845):
backend2594passed/7dedicated-native skips522.79s; WebApp417/lint0/types/build/icons
SUCCESS. Initial native150322859106 failed BEFORE builds on the unchanged120s
BuildKit download deadline. Only that job was rerun on the same immutable SHA;
no larger limit/cache/fallback/source change.

[Actual repeat150329132131](https://github.com/nmetluk/whois-watcher/actions/runs/48881182845/job/150329132131):
**1failed/4passed2554.97s**. Failure is existing30s `docker exec <owned-bot>
python /controlled/continuity.py consume`, NOT45min controller timeout. Last fixed
stderr stages: imports_ready CPU3999ms; dispatch and consume_imports at
wallAfterImports82ms/CPU4000ms. No consume_ready. These establish failure before
consumer imports completed; wallAfterImports starts AFTER initial imports, not
whole-process wall time. CPU/OOM/network sole causality is NOT established.
Host subprocess timeout/CLI termination does not prove remote exec already dead.
No extra FULL/cold runtime diagnostic was run after failure.

Reached: early real Nginx two-loopback-binding static/private404 control; both
actual image-owned revised OCI builds/load/readback; baseline real PG migration
round-trip; cold actual ARQ chart29316ms/60000,1expected photo, decoded normal
PNG1428x918/57038bytes; worker+scheduler renewed readiness86230ms, bot INITIAL
70849ms (not bot renewal). Trace reaches second cutover after `rollback_after_lost_static_ack`
returned: first lost-static ack/read-only recovery/ROLLED_BACK/current-old-role
proof/strict public no-store smoke and continuity snapshot assertions passed.
Second lost-schema ack/read-only recovery/resume ACTIVE/no repeated schema child,
image and all role proofs and continuity snapshot passed BEFORE consume. Actual
post-restart publication/SQL completion/stale-delivery proof still NOT reached;
final verification receipt not produced. No full release acceptance.

Actual runtime bot/worker/scheduler400000000NanoCpus/402653184memory/Pids128;
separate observed helpers250000000/same memory/Pids. Exec shares role quota.
Backup helper overlap is configured2.15CPU, not global host2CPU proof. No cap
changes. Cold chart remains under its original60s/.25CPU/384MiB/Pids128.

Lifecycle UTC: job setup21:49:06; controller work21:49:30.018518; natural fixture
failure22:32:20.933112; cleanup22:32:21.254571;4pidfd-bound descendants exited
22:32:28.734913; controller exit22:32:29.312578; job complete22:32:35. No work-budget
signal observed; cleanup before original hard50. Owned reconciliation returned
without cleanup exception, no independent post-job daemon absence probe. Historical
db6a UNKNOWN remains separate; this run does not close it. Nominal5min gap is not
an actual minimum guarantee.

## Source-backed recommended narrow adaptation — needs touch-list approval

[Fixture consume](https://github.com/nmetluk/whois-watcher/blob/9bc9ca228a00b34b9d84f56dc2a56bc4c9147313/tests/release/continuity.py)
imports actual `src.tasks.whois_intents.check_domain_intent` before any work.
[Consumer](https://github.com/nmetluk/whois-watcher/blob/9bc9ca228a00b34b9d84f56dc2a56bc4c9147313/src/tasks/whois_intents.py)
imports `src.tasks.check_domain.check_domain` eagerly at module scope. That graph
includes aiogram/Bot, formatter/facade/WHOIS client even when stale SQL receipt
returns None. Existing WorkerSettings already imports check_domain separately
in its ordinary function registration; no cold-worker preload/cache is proposed.

Bounded offline local frozen3.12 importtime (no network/DB/production) measured
src.tasks.whois_intents cumulative1.446482s, check_domain0.979033s. This is local
uncapped import evidence, not proof of runner30s causality or future latency.

Recommend ONE localized product touch beyond Q9 list: in
`src/tasks/whois_intents.py` remove module-scope check_domain import and import
that SAME function only after `claim_processing` returned a non-None Receipt,
immediately before its existing awaited invocation. No task/cron/function
registration, publisher/reconcile/receipt/CAS/transaction/retry/delivery policy,
API, SQL, resource, timeout, settings, dependencies or cache changes. Real valid
job still calls original check_domain with original ctx/domain/receipt; stale
job still executes actual validation + SQL claim and returns without lookup.
Fixture retains actual publisher and actual stale consumer, not a mock/new job
or diagnostics RPC. This avoids collecting an unused lookup graph in fixture;
it is not a claim that imports alone explain the native timeout.

Approval requested because Q9 exact product touch list does not include this
consumer module; Q7 explicitly excludes general cold-import cleanup. No source
change or cap expansion applied pending decision. Alternative architecture or
further timeout/resource increase is NOT requested.

## Meaningful controls after approval

Fresh-process MetaPathFinder forbids aiogram/check_domain/WHOIS graph while
importing real consumer and executing its real stale/invalid-epoch path with
spec/autospec repository/session boundary. Red at eager import, green with narrow
change, plus real positive Receipt → original lookup call with exact ctx/domain/
receipt and parent_busy path. Global grep/adjust autospec patch targets and retain
actual PG/new-session + ARQ/receipt/stale epoch regressions. Mutation restoring
only eager import must fail the fresh-process guard; restore before publish.
No warning suppression, test skip or weaker predicate.

Then source/components BEFORE heavy, genuine revised A(code)/B(docs), unchanged
full OCI/Compose/Nginx/schema/047/048/recovery/rollback/readiness/continuity/native
matrix under existing50/45,30s consume exec and all smaller bounds. Full green
code CI required before ready/CLI submit/status/final-SHA CI/review. Until then
same claimed/draft, no next task or production action.
