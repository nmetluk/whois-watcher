# TASK-0114 — submitted implementation; final status-head CI pending

Дата:2026-12-12 Europe/Moscow. Existing PR114 is ready for architect review;
CLI submit completed against full-green code head
**5efaa31df923760e940b7cca79520a1b08ced6d1** (validated_head_sha remains this code
head). Task now in_review. This status/session commit requires its own full CI;
final exact SHA/results are recorded in [canonical Issue evidence](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7641799307)
without another submit/status-hash loop. No merge/done/deploy/production/next task.
ADR049 remains accepted-design, implementation awaiting independent acceptance.

## Result and verification

Sealed paired backend OCI/frontend/schema release, stdlib control/private Linux
agent, explicit fresh manual backup gate, durable journal/unknown recovery,
coordinated maintenance/all-writer stop/cutover and compatible app rollback are
implemented. Native image-owned resident diagnostics use fresh observations and
strict IPC/identity/lock/cancellation rules; existing ADR047/048 and all protected
auth/admission/SDK/runtime guards remain. Q1–Q12 approvals/design/history linked
below; production bootstrap/adoption and release are not authorized.

Genuine local A **d6c5ba9a8c73bccfcc268143c8a6d359e06fbc01** → B/code head
**5efaa31df923760e940b7cca79520a1b08ced6d1** pushed together. Both include approved
resident probe/lazy charts/Q11 and Q12 hard60/work55/live Python capture. Every
smaller deadline/resource/transport/ARQ connection policy/Settings/trust unchanged.
Current [CI48916036943](https://github.com/nmetluk/whois-watcher/actions/runs/48916036943)
SUCCESS, all7exact-head check-runs SUCCESS:

- Backend actual Linux/PG/Redis/migrations/Ruff/Black/mypy: **2632passed,
  23dedicated-native skips537.71s**. All15real Linux entry/pidfd cases and actual
  live-marker-before-parent-gate/expected RuntimeError/exit1 test PASS.
- WebApp: **417tests**, lint0/types/build/icons green; actual CI Node22.
- Handoff48916037007 and VDS48916036935 green.
- [Native retry150450360394](https://github.com/nmetluk/whois-watcher/actions/runs/48916036943/job/150450360394):
  **23passed2596.33s**, all20pre-app ownership/signal/pidfd/live controls, genuine
  A/B build/seal/OCI exact load+independent readback/Compose/Nginx real topology,
  existing PostgreSQL baseline migration/down/roundtrip. Real profile invokes
  lost-static-ack→read-only recover→ROLLED_BACK/old roles/strict smoke/SQL continuity;
  lost-schema-ack→read-only recover→resume ACTIVE/no repeated schema child/original
  backup preserved/new role proofs/SQL continuity. Then actual publisher/worker
  completes epoch7 receipt/cache/freshness, stale6 delivery ignored with unchanged
  snapshot; typed Verification matches source/artifact and round-trips real reader.
  Test path: tests/release/test_native_profile.py → verify_artifact →
  OwnedSandbox.rollback_after_lost_static_ack/cutover_after_lost_schema_ack.
- Cold first actual existing ARQ chart: **31302ms/60000**, cold=true,1complete/
  0failed/1expected controlled Bot.send_photo, normal decoded **1428×918 PNG,
  57096bytes**, SHA25603e86f953287510568f6364cac72d970520344de1efa236b6c0fdca4120a9986.
  Actual helper0.25CPU/402653184bytes/Pids128; acknowledged stopped/exact ID removed
  before normal roles. No prepared cache/prewarm. Actual roles bot/worker/scheduler
  each0.40CPU/402653184bytes/Pids128; separate helpers0.25. Existing backup overlap
  configured2.15CPU is not a host-wide2CPU hard ceiling. Exec shares role quota.
  Baseline worker+scheduler renewed91395ms; bot INITIAL83072ms, not bot renewal.
- Actual observed engine29.10.1/API1.57/min1.40/build54cd494/containerd snapshotter/
  linux-amd64/rootless; metadata alone not image proof. Direct sealed platform
  manifest adapter and full independent manifest/config/layer graph checks remain.

Native UTC lifecycle: jobsetup02:16:48; work02:17:04.557500; no work deadline or
cancellation signal; cleanup03:00:37.395264;4pidfd exits03:00:46.019086;
controllerexit03:00:46.630453; jobcomplete03:00:53 beforehard03:16:48. Observed
margin15m55s in this successful run, not guaranteed/minimum5min/SLA. Work includes
all bootstrap/download/build/test. Owned normal reconcile returned without error,
not an independent daemon-wide leak absence/GitHub cancellation certificate.

First native attempt150443149001 on SAME SHA failed at outer120s chart helper
wait despite captured return/proof line and Running=true inspect. Current fresh
retry succeeded under identical source/pins/120/60/caps/policy; no claimed sole
cause/fix of old uncertainty. This does not reclassify that first operation or
old db6a/253d75f cancellation UNKNOWNs; all retained separately in Issue/history.

## Checks, risks and handoff limits

Frozen local3.12/3.11 current narrow29passed/15Linux skips each; ONLYcapture-removal
mutation fails intended STAGE_WAS_NOT_LIVE, restored and positive rechecked.
Linux pre-app same helper PASS in actual native run. All-files hooks/CLIvalidate146/
links/diff pass. Source/local/kernel boundaries and all earlier mutations/evidence
remain dated below; no old Linux/native proof silently transferred.

Synthetic owned two-candidate rehearsal is not production adoption/old-production
rollback, full independent restore0127/e2e0128/audit0129/mobile/Windows/live Telegram
proof. No production/user data/external load probes. Historical cancellation
UNKNOWNs remain separate, not fixed by later normal cleanup; no guessed historical
repair/foreign cleanup/zero-leak/SIGKILL promise. Python tee-sys observation is not
arbitrary fd/grandchild/lossless logging or durable journal/receipt authority.
Full code CI was necessary for submit; final status-head full CI remains mandatory.
No self-merge/done/deploy/production migration/next task; architect reviews result.

## Earlier dated implementation/checkpoints (history; current result above)

# TASK-0114 — Q114-12 revised genuine pair, full CI pending

Дата:2026-12-12 Europe/Moscow. Same claimed/draft PR114, original owner/claim
and session history preserved. [Explicit approval7641711659](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7641711659)
main224fa058d0d95cbd20c6e5392dc53ecf23eb70ae integrated ordinary merge5c435e1.
Genuine A(code) **d6c5ba9a8c73bccfcc268143c8a6d359e06fbc01** → B(this docs head)
prepared locally and pushed together; BOTH snapshots contain approved60/55 and
same-pytest live/unbuffered reporting plus full resident probe/lazy charts/Q11.
This is not code/native acceptance: no ready/submit/validated SHA/done/merge/
deploy/production/next task. [Q12 detailed evidence/history](2026-12-12_task-0114-ci-window-q12.md).

Only Release contract hard50→60/work default45→55 changed; every smaller bound,
resource/ARQ connection policy/Settings/trust unchanged. Same child adds -u and
--capture=tee-sys, preserving all scenarios, strict warnings, failure reports and
exit status. Shared actual main/budget→real tiny pytest control proves live stage
BEFORE parent gate/completion then SAME expected RuntimeError/report/exit1. Frozen
3.12:29passed/15Linux skips3.68s;3.11:29passed/15skips3.30s. ONLY capture removal
mutant red at STAGE_WAS_NOT_LIVE; restored positive1passed0.28s. All-files hooks/
CLI validate146/diff green. Cheap SAME helper now in native pre-app control group;
all15actual Linux entry/pidfd cases retained. Local Mac skips not Linux proof.

Python sys-stream observation is not arbitrary fd/grandchild/lossless logging or
durable journal/schema/receipt/backup/Verification/source/artifact evidence. Full
unchanged native BOTH losses/recovery/rollback/047/048/roles/strict smoke/continuity/
actualcaps/coldchart/OCI/readback/Compose/Nginx/IPC and full current-head CI pending.
60−55 NOMINAL5min, not minimum reserve or fit guarantee; actual lifecycle evidence
required. e01 reached real45min cutoff; its unfinished native phase unknown, no
nearly-done/Redis repair claim. Historical db6a/253d75f cancellation UNKNOWNs stay
separate. Baseline e01 backend2631/22 skips and frontend417 were green, not proof
of this new pair. Exact run/results will be linked in canonical Issue113.

## Prior Q114-11 implementation and dated checkpoints (history)

# TASK-0114 — Q114-11 consumer and cancellation implementation

Дата:2026-12-12 Europe/Moscow. Исполнитель codex, прежний claim8610726/branch
`task/0114-unified-release`/[draft PR114](https://github.com/nmetluk/whois-watcher/pull/114).
[Approval7637552254](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7637552254)
main e80ea867f0c87124cb9c828e7787c799752f375b integrated ordinary merge d4e4cce;
claim/owner/session history сохранены, INDEX CLI. ADR049 accepted-design; код
не принят, task claimed, no submit/validated SHA/done/merge/deploy/production.
[Предыдущий implementation checkpoint](2026-12-11_task-0114-resident-checkpoint.md),
[Q11 source/evidence history](2026-12-12_task-0114-continuity-import-question.md).

## Narrow implementation

SAME `check_domain` import deferred in actual consumer AFTER existing real SQL
claim/commit and None return, immediately before unchanged awaited original
call(ctx,receipt.domain,receipt=receipt). UUID/epoch/Receipt identity/parent_busy/
exceptions/cancellation/publisher/CAS/job/cron/WorkerSettings registration unchanged.
Fresh process with no consumer/check_domain/WorkerSettings/aiogram preloaded
executes invalid inputs then genuine valid UUID/nonnegative epoch6 stale SQL None
claim with spec/autospec boundaries. Guard RED exactly UNUSED_LOOKUP_GRAPH before
fix; typed positive Receipt/exact original callable/ctx/domain/receipt, normal
parent_busy/None/lookup exception/same CancelledError controls green. Real PG/ARQ
and native actual seed7→publisher→worker→SQL completion/cache→stale6 snapshot
remain required; fixture source/consume30s/nested20s not changed.

CI-only entry owns SIGINT AND SIGTERM, restores exact previous handlers. First
cancel raises through original cancellation/owned cleanup; repeated cancellation
in cleanup records request without interrupting cleanup. First cancel during
normal cleanup is deferred but raises after cleanup, never success. Existing
main process stop/wait/escalation/pidfd/namespace/exact resource helpers, timer
SIGUSR1/restore/0.03s behavior, tracking ID,50/45/all caps unchanged. Narrow owner
passed to existing plugin/builder, marks actual owned cleanup phases; no detached
work/automatic replay/new timer framework/if-always bypass/scan/repair scope.

## Component evidence before app builds

- Fresh default/IGN/custom actual main/work_budget/plugin boundary controls RED
  SIGINT_NOT_OWNED before fix; exact SIGINT/SIGTERM/SIGUSR1 handler restore green.
- Actual delivered SIGINT/SIGTERM/deadline, real tiny owned child and second
  SIGTERM during finally; default direct Python/custom shell/IGN shell→uv→Python
  chains. External bootstrap payload only doubled; actual entry/real budget/
  signal path/child join/previous handler restoration run. First signal during
  normal cleanup has separate no-false-success positive control.
- Frozen3.12 current narrow consumer/entry/bootstrap/continuity **29passed/15Linux
  skips2.98s**, frozen3.11 same **29passed/15skips2.75s**. Later restored mutation
  validation repeated same green. No network/DB/Docker/live cancellation experiment.
- Full frozen3.12 unit suite as collected before last extra normal-cleanup guard:
  **2409passed/22Linux-only skips145.70s**. Extra guard passed targeted afterwards.
  Mypy201 source files green, Ruff/Black/hooks green. Previous full3.11 unchanged
  base2392/7 and current narrow3.11 proof are distinct, not new full3.11 suite.
- Fifteen actual Linux full-entry/Popen/pidfd controls (default/IGN/custom ×
  INT/TERM/deadline/normal/first-normal-cleanup cancel) are Linux-only unit cases.
  Same tiny controls run in native child-ownership stage BEFORE OCI/app builds,
  including shell/uv chain; external build payload/Docker tiny boundary doubles
  only. Real controller main, fresh real child, pidfd stop/wait/finally/restore
  remain actual. Mac does not prove Linux kernel behavior; these cases must pass
  on Linux before heavy app stage (fail-fast native runner), not skip/mock proof.
- Mutations individually restore ONLY eager import/SIGINT omission/repeated
  cleanup interruption/deferred-cancel false success/handler restore omission.
  Each intended test fails, including fresh sentinel/exact state guards. Finally
  restore source and clear only affected own module pyc; no mutants published.
- Global caller/patch target search: WorkerSettings separately registers original
  lookup and consumer; actual PG tests patch original lookup module, preserved.
  No arbitrary Any/SQL/auth/rate/schema/dependency/workflow changes.

## Prior exact native evidence and UNKNOWNs

[9bc native150329132131](https://github.com/nmetluk/whois-watcher/actions/runs/48881182845/job/150329132131):
1failed/4passed2554.97s, existing30s consume cold exec timeout before consume_ready,
NOT45min work timer. First static loss recovery/ROLLED_BACK/strict no-store/old
roles+SQL snapshot and second schema loss read-only recover/resume ACTIVE/no
repeated schema child/all role+SQL snapshots passed, receipt/stale proof not reached.
Cold actual chart29.316s/60s/.25CPU/normal decoded PNG+expected photo; WG renewed
86.230s, bot INITIAL70.849s (not renewal). Runtime.40/helper.25 actual, unchanged.
Normal cleanup4pidfd exits/controller exit22:32:29/jobcomplete22:32:35 beforehard50.
That normal run does NOT close either independent cancellation UNKNOWN below.

- Historical db6a docs run48805604380/native150054990879 remains UNKNOWN.
- [253d75f cancellation](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7637370828),
  docs run48890673056/native150356061587 cancelled AFTER Owned start. Work
  22:38:12.740871UTC;4child TESTS pass, not4pidfd exits; cancellation22:39:22.424319,
  runner orphan termination22:39:24/jobcomplete22:39:27. NO final controller
  cleanup/exit/pidfd receipt. Separately UNKNOWN, no confirmed leak/absence/success.
  No guessed historical repair/adoption/foreign scan/cleanup performed.

Bounded fresh source controls confirm inherited SIGINT=IGN gap; actual runner
inherited disposition/propagation/sole cause and complete GitHub cancellation
fix NOT established. No deliberate heavy active-cancel rerun. SIGKILL cannot be
caught; component success not GitHub cleanup certificate/zero-leak guarantee.
No docs-only active-cancel loop. Any started/uncertain run allowed bounded finish.

## Remaining gates

Prepare genuine local A(code)/B(docs), push together; no skip-ci/path filters/gate
weakening. Both revised image-owned candidates, full native OCI/load/readback/
Compose/Nginx/schema/047/048/BOTH losses/recovery/rollback/roles/strict smoke/
continuity completion+stale receipt/actual caps/cold chart unchanged. CI full
PG/Redis/migrations/backend/frontend/lint/types/build/icons/handoff still required.
No full native success claimed at this local source checkpoint. Full green code
CI→ready/CLI submit with THIS session→separate status commit→all final-SHA checks;
validated_head_sha remains code head. No self merge/done/deploy/next task.
Actual setup/work/signal-or-no-signal/cleanup/exit/job completion to be recorded;
50−45 nominal5min gap not minimum/guaranteed fit/global host resource ceiling.
Windows/mobile/Telegram-network/production release/restore not tested or claimed.

## Genuine revised pair publication

Local A(code) **d73f30525afab7a41934c03a4dac8c1116bd13ef** followed by immediate B(docs/evidence),
pushed together without an intermediate docs-only cancellation cycle. Both
candidates contain the same revised consumer/entry/tests; no source replacement
mount in old product image. Automatic full current-head CI and actual Linux
entry controls before app builds remain pending at publication. Final links and
actual outcomes will be recorded in [Issue113](https://github.com/nmetluk/whois-watcher/issues/113).
No validated_head_sha/ready/submit until full green code CI.

## Exact67a component/native result and delivery-ack fixture fix

[Backend150369484959](https://github.com/nmetluk/whois-watcher/actions/runs/48894536363/job/150369484959)
SUCCESS **2627passed/22dedicated-native skips531.19s**, including ALL15 actual
Linux main/Popen/pidfd cases, real PG/Redis/ARQ regressions and actual tiny shell/
uv bootstrap controls. These15 were NOT skipped; backend22skips are separate
native-suite cases (original7+new15pre-app). WebApp150369484465 SUCCESS417/lint0/
types/build/icons. First native150369485266 failed existing120s pinned Buildx
download BEFORE builder/app/tests, normal controller exit; same-SHA retry only
after workflow completion, no source/pin/timeout/cache/resource change.

[Retry150375471902](https://github.com/nmetluk/whois-watcher/actions/runs/48894536363/job/150375471902):
**17passed/1failed11.33s**, fail-fast BEFORE OCI/app builds. All first INT/TERM/
deadline/normal and cleanup-default controls passed; cleanup-ignored via uv failed
CANCELLATION_FALSE_SUCCESS after OWN_CHILD_EXITED/work controller exited. Old
harness sent SIGINT to entry chain then immediately sent continue to Python's
cleanup, without establishing delivery to actual Python handler. Thus this result
does not independently establish a shipping handler false success: actual signal
delivery versus permission-to-leave-cleanup was not ordered. UV propagation sole
causality NOT established; do not infer actual GitHub cleanup certification.

Routine test-only fix: forwarding autospec spy calls SAME original Cancellation
handler for EVERY invocation, then records actual delivery. Driver waits bounded
for required real handler calls before SIGNAL_OBSERVED; parent sends continue
only after that acknowledgement. No fake/no-op handler or modified shipping
signal logic. Separate uninstrumented direct-entry ownership/restoration and
deferred-no-success controls retained. Deadline still uses actual budget handler;
observer sees only subsequent cleanup cancellation. Real Popen/pidfd/child join/
finally/exceptions and exact previous handlers remain actual, not replaced by
spy output. This distinguishes missing delivery from real handler violation.

Only tests/release/entry_signals.py and unit entry harness changed; scripts/src/
shipping source unchanged. Both frozen3.12 and3.11 narrow suites **29passed/15Linux
skips3.67s/3.41s**, later restored3.12 repeat29/15 in3.26s. Five source guard
mutations again fail intended controls and are restored. New Linux combined
uv/full-entry delivery-ack cases and full native matrix still required.

Actual natural failure lifecycle UTC: job23:15:29/work23:15:55.049539/failure
23:17:32.493659/cleanup23:17:32.596538/4pidfd exits23:17:33.389275/controller exit
23:17:33.984790/jobcomplete23:17:38. No budget/cancellation signal to real heavy
controller; no active-heavy cancel experiment. Normal cleanup not independent
post-job daemon absence proof and closes NEITHER historical cancellation UNKNOWN.
Next local genuine A(test code)/B(docs) pushed together, no redundant docs CI cancel.

Revised delivery-ack A(test code) **41a62555cabb8e1a912a8041fa678e7237a54e70** → immediate B(docs),
pushed together. Same shipping source, both actual images retain approved Q11.
Full current-head CI and combined Linux uv/pidfd control outcomes pending;
no ready/submit/validated SHA or full release acceptance inferred.

## Exact501f768 full native attempts and bounded fixture observations

[Backend150379104834](https://github.com/nmetluk/whois-watcher/actions/runs/48897322007/job/150379104834)
SUCCESS2627passed/22dedicated-native skips555.00s, ALL15 current Linux pidfd/entry
cases actually pass; WebApp150379104898 SUCCESS. Neither is transferred from67a.

First [native150379104517](https://github.com/nmetluk/whois-watcher/actions/runs/48897322007/job/150379104517):
19pre-build controls pass,1failed/19passed1264.32s. Genuine41a6255→501f768 builds,
early real Nginx/OCI load+readback/baseline PG round-trip reached. Existing120s
outer chart_first helper observation returns native_outcome_unknown; captured
helper metadata Running=true/OOMKilled=false/.25CPU/384MiB/Pids128, no final
CHART proof/error. NOT established60s ARQ job timeout or completed PNG/send.
Controller work23:23:09.045791UTC/test-failure log23:45:30.726083/cleanup
23:45:30.862373/4pidfd exits23:45:37.768648/exit23:45:38.387494/jobcomplete23:45:43.
Captured pytest output timestamp is not an exact helper cutoff/observation clock.

One unchanged same-SHA fresh-allocation [retry150391415559](https://github.com/nmetluk/whois-watcher/actions/runs/48897322007/job/150391415559):
**1failed/19passed1502.21s**. Actual first cold ARQ chart passed **27597ms/60000**,
1completed/0failed/1expected photo, decoded normal PNG1428x918/57096bytes, hash
sha256:03e86f953287510568f6364cac72d970520344de1efa236b6c0fdca4120a9986.
Exact helper .25CPU/384MiB/Pids128 retained, normal helper acknowledged stopped
then removed before normal roles. Old unknown helper outcome NOT replayed/adopted.

Next failure is bootstrap worker process ExitCode1/OOMfalse after real
ARQ main→poll_iteration→heart_beat→run_cron→enqueue_job→Redis pipeline.WATCH→
get_connection→ensure_connection→Connection.connect→TimeoutError. It is NOT
initial create_pool failure as an earlier preliminary description suggested.
Readiness subsequently times out at original120s: worker10starting/0success,
scheduler9starting/1success, both0busy/0managed_probe/0timeout. No complete first
frame/renewal proof. Scheduler was still running real cron/health; bot/second
cutover/receipt/whole matrix not reached. Runtime worker/scheduler .40CPU/384MiB/
Pids128 actual. No evidence of sole DNS/TCP/CPU/rootless/Redis cause or OOM.

Pinned local installed ARQ0.28.0 RedisSettings.conn_timeout defaults1s, mapped
by create_pool to redis socket_connect_timeout. Source get_redis_settings passes
host/port/database, leaves that default; no new timeout/retry/pool policy proposed
or applied. A larger readiness window cannot revive the already exited worker.
Retry work23:48:59.901391UTC/test-failure log00:14:42.897990/cleanup00:14:43.022/
4pidfd exits00:14:50.988176/exit00:14:51.565113/jobcomplete00:14:57. No global
work-budget signal/active-heavy cancellation. Own reconciliation returned without
exception, not independent post-job daemon absence/remote previous-job completion
proof. Both historical cancellation UNKNOWNs unchanged.

Routine observation-only next diff: offline fixture adds a bounded nonsecret
exception note after actual runpy entry failure. SAME exception/class/object/
cancellation propagates; note has role/mainElapsedMs/processCpuMs/configured
ARQ connect timeout only. mainElapsed excludes imports before main, process CPU
is total, neither is individual Redis connect latency. No new transport calls/
clients/retries/connection instrumentation/warnings suppression. Notes follow
traceback within existing30-line owned log tail; SIGKILL need not emit a note.
Chart fixture emits only fixed stage tokens for driver/worker/enqueue/job/photo/
return. Host reads only known fixed tokens from existing capped helper stdout
on failure; arbitrary stage/payload ignored. Stages alone cannot satisfy ChartProof.
No helper/60s job/120s outer/50-45/role CPU/memory/Pids/probe/counter/TTL changes.

Both frozen3.12/3.11 observation+consumer/entry/bootstrap suites **52passed/15Linux
skips9.46s/9.89s**. Tests keep actual exception/cancel identity, reject private
text/unknown stage output and stages-only fake success with existing valid oracle
positive. Mutants enabling arbitrary stage output or swallowing original failure
fail intended controls; finally restored source/own module pyc. This adds evidence,
NOT a claimed fix for the runtime Redis failure or larger scope permission. Next
genuine A(observation code)/B(docs) together, full unchanged CI/matrix required;
any material transport/resource/deadline departure needs precise prior decision.

Observation output is capped at16 known chart stage messages; repeated/unknown
stage text cannot cause unbounded diagnostic printing. Role failure note is one
small fixed-field JSON attached to original exception, no transport interposition.
Latest frozen3.12/3.11 targeted controls52/15 in9.54s/9.61s, mutation guards again
sensitive/restored, targeted hooks/CLI146/diff pass. No timeout/retry/CPU/cron
change and no claimed fix for observed Redis failure.

Genuine observation-only A(code) **392854294a81f985a0ff8a10b36fb2d343be1aea** → immediate B(docs),
pushed together. Product src/CI entry/workflows/dependency locks unchanged from
501f768. Next full current-head Linux/native/matrix outcomes pending, no source
policy expansion or submit/ready/validated SHA/acceptance claim.
