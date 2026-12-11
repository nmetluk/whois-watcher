# Q114-11 — consumer import and separate cancellation gate

Дата:2026-12-12 (Europe/Moscow). Роль:архитектор. TASK-0114/Issue113/PR114.
[Question](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7637286893),
[proposal253d75f](https://github.com/nmetluk/whois-watcher/blob/253d75f56a0a49942ab7f0d8945950205db1f2c8/docs/sessions/2026-12-12_task-0114-continuity-import-question.md).
Inspected published source9bc9ca228a00b34b9d84f56dc2a56bc4c9147313, actual
[native150329132131](https://github.com/nmetluk/whois-watcher/actions/runs/48881182845/job/150329132131)
API/logs:1failed/4passed2554.97s, natural existing30s docker exec continuity consume
TimeoutExpired. Last fixed stderr consume_imports, not consume_ready; wallAfterImports
82ms starts after prior imports, not total process wall. CPU4000ms local process
counter not CI causal profile. NOT45min budget timeout/remote death proof. Other
six exact-head checks green, not full source/receipt/native acceptance.

Source trace reached consume after first lost-static ack recovery/ROLLED_BACK/
old-role strict smoke and SQL snapshot assertions and second lost-schema ack/
read-only recover/resume ACTIVE/no repeated child/all role+SQL snapshot assertions.
Final actual publication→completion receipt/cache→stale-delivery proof not reached.
Cold actual chart29.316s/60s/.25CPU/1normal PNG+expected photo; worker+scheduler
renewed86.230s, bot INITIAL70.849s. Actual runtime0.40/helper0.25, memory/Pids
unchanged. Work21:49:30.018518UTC/failure22:32:20.933112/cleanup22:32:21.254571/
4pidfd exits22:32:28.734913/controller exit22:32:29.312578/jobcomplete22:32:35.
Normal context cleanup without exception not independent post-job daemon absence
proof; db6a UNKNOWN remains separate. No reviewer runtime/production/native launch.

## Consumer import decision

Read src/tasks/whois_intents.py: module-scope check_domain import before consumer
UUID/epoch validation; real get_session/claim_processing commits before None guard,
then exact awaited check_domain(ctx,receipt.domain,receipt=receipt), then parent_busy.
Actual WorkerSettings separately imports/registers both entrypoints. Health/publisher
module imports do not directly import check_domain. Relevant caller/test patch
targets searched; integration paths use real consumer/check_domain/lookup boundary.
No unpublished/source adaptation inspected; author's importtime not independently
re-run and not native latency/sole-cause proof.

Approve ONLY relocation of SAME check_domain import after existing None return,
just before exact await. Public entry/arguments/validation/session/SQL commit/
Receipt/CAS/lease/parent_busy/exception/cancel/registry/publisher semantics remain.
No catch-and-return on deferred import failure, new queue/job/cron/retry/prewarm/
cache/general imports/repository/session/Any cleanup/API/schema/resources/timeouts.
[Canonical task](../../handoff/tasks/TASK-0114-unified-release.md#q114-11--approved-localized-intent-consumer-import-2026-12-12)
permits mechanical callers/patch-target tests only; actual valid lookup still runs.

Meaningful controls: fresh process forbids unused heavy lookup graph on actual
consumer import/invalid and valid nonnegative stale→None; no preloaded module
masking guard. Restoring ONLY eager import must fail intended sentinel, not unrelated
Settings/SQL fixture. Typed Receipt/autospec exact awaited original callable/domain/
ctx/receipt identity; no lookup on None; normal parent_busy and exception/cancel.
Existing real PostgreSQL new-session/ARQ receipt/nonce/lease/CAS paths retained.
Native fixture seeds epoch7 and calls stale6: preserve genuine SQL guard, not a
negative-epoch early return/nonexistent ID shortcut. Actual publish_one/default
worker→SQL completed/cache/freshness and unchanged snapshot after stale call must
really execute. Same whole consume30s/nested20s completion wait, no relaxed proof.

Source/components→both genuine revised A/B→full unchanged OCI/Compose/Nginx/schema/
047/048/BOTH loss/recovery/rollback/readiness/continuity/actualcaps/chart/receipt
matrix/code/final CI/review remain. Current50/45 and all per-operation/probe/HTTP/
TTL/job/CPU-helper bounds unchanged. No general source cleanup/new IPC/extra FULL.
Same claim/branch/draft PR114; no submit before full codeCI, then ready/CLI submit/
status/final-SHA CI/architect review; not merge/done/deploy/production/next task.
Architect only task/ACTIVE/STATE/docs; hooks/CLI146/links/diff before publication.

## Cancellation addendum253d75f — separate before-native gate

[Actual addendum](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7637370828)
and native150356061587/run48890673056 API/log inspected: cancelled Owned step,
work22:38:12.740871UTC,4child-ownership tests PASS, cancellation22:39:22.424319,
post-job then orphan termination22:39:24 of uv/python/rootlesskit/exe/python/
docker/docker-buildx, jobcomplete22:39:27. No Release owned cleanup started/work
controller exited/final pidfd receipt. **253d75f UNKNOWN separate from db6a**,
not confirmed leak/absence/success; normal9bc cleanup does not close either.
Passed four tests do not establish four descendants exited on cancellation.

Published ci_release.main explicitly handles SIGTERM, not SIGINT, starts pytest
in a new session. Independent reviewer bounded OFFLINE control copied exact
published stdlib source to temporary file,2fresh Python3.12.13 processes set SIGINT
python default vs SIG_IGN before actual main. Only plugin external-work boundary
replaced with contextmanager sentinel; real main/work_budget ran. Both saw SIGTERM
callable/SIGUSR1 restored; default remained default, inherited ignored remained
ignored. No Docker/DB/network/child build/mutations. This confirms entry gap,
not actual runner's inherited disposition/signal delivery or complete fix.

[GitHub cancellation reference](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-cancellation)
describes SIGINT to step entry then7.5s/SIGTERM then2.5s/tree kill; it is not proof
these signals reached this Python process. [Python3.11 signal docs](https://docs.python.org/3.11/library/signal.html)
explain default SIGINT depends on parent disposition and SIGKILL cannot be caught.
Do not infer runtime causality from missing log or promise finally on hard kill.

Approve bounded ordinary signal-ownership analysis AND narrow CI-only main entry
fix: explicit SIGINT/SIGTERM through existing cancellation/owned cleanup, restore
previous handlers; preserve SIGUSR1 deadline/control paths. Reentrancy-safe cleanup
for staged/repeated cancellation allowed without suppress-as-success/replay/new
framework/process/window/resource. Tiny actual fresh-process entry/owned child
controls default/IGN/custom, delivered SIGINT/SIGTERM/deadline/second cancel/
finally/handler restore, meaningful red→green/mutations required BEFORE heavy.
Use doubles only at external bootstrap/Docker/build payload boundaries, not a
replacement handler instead of actual flow. Exact PID/start/pidfd/resource/namespace/
tracking constraints remain. No runner/daemon/signal-group/if:always bypass/new
repair/heuristic scan/kill tracking evasion. New scope needs precise question.

Do not run another heavy active-cancel experiment or docs-only cancel loop. Batch
local source A/docs B before push where existing gates permit, no skip-ci/workflow
filter weakening; already started/uncertain run allowed bounded completion.
Queued-cancel intention can race with Owned start; actual outcome from steps/logs.
Source/component success is not actual GitHub cancellation cleanup proof. Unknown
historical resources retained, no cleanup permission implied. Full normal native/
receipt/finalCI/review still required after component controls pass.
