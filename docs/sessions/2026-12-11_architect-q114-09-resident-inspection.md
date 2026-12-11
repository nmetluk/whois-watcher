# Q114-09 — private resident inspection decision

Дата:2026-12-11 (Europe/Moscow). Роль:архитектор. TASK-0114/Issue113/PR114.
[Question](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7629885536),
[proposal07fde46](https://github.com/nmetluk/whois-watcher/blob/07fde4607d399abc80a5b4cf25f83e76fcb64740/docs/sessions/2026-12-11_task-0114-resident-inspector-question.md).
Published source c169f15e28042ca0a7d1a48ccaf6a146db4c4a3d inspected. Actual
[native150160878581](https://github.com/nmetluk/whois-watcher/actions/runs/48833064395/job/150160878581)
API/logs1failed/4passed1354.78s, original120s bootstrap timeout. Final joined locals
EACH11starting/4busy/3charged timeouts/0positive; no first frame/renewal/fourth.
Runtime worker/scheduler actual400000000/402653184/Pids128,40.75/40.77% CPU,
187.8/196.6MiB, recorded throttling/OOM0. Remaining inspector processes runnable;
role main ep_poll/markers/ARQ health exists, not readiness or isolated causality.
Baseline/chart helpers actual250000000, later bot/backup/reset caps not reached.
Actual cold chart29503ms/60s/1completed/0failed/1real normal PNG/photo1428x918/
57038bytes. Cleanup4pidfd exits,17:22:30.350346UTC work/17:45:34.312703cleanup/
17:45:42.828740exit. Historical db6a UNKNOWN not replaced by this separate run.
Docs CI48842411146 native150185694529 cancelled setup-uv; uv sync/owned step skipped
(API verified), not runtime cancellation experiment/green code evidence.

Source read: current stdlib CLI obtains flock then imports full async inspection
per process; services.release_probe.inspect_result wraps full inspect which
always disposes engine, _inspect uses fresh Manifest/Marker/repository/get_session/
Redis/HTTP. release_diagnostics.start/stop publishes/removes marker, exact bot and
ARQ lifecycle callers searched. db.session caches one AsyncEngine/sessionmaker per
process; cannot dispose that shared engine after each new resident request.
Author's local import timings not independently repeated and not native CPU proof.
No unpublished prototype/source changed/run by reviewer; no Docker/production action.

Approve role-owned Unix listener and fresh inspection body, same external CLI,
explicit Q6 authoritative FD handoff amendment. Full bindings in
[canonical task](../../handoff/tasks/TASK-0114-unified-release.md#q114-09--approved-private-resident-inspection-2026-12-11).
New refinements: closed wire v1/requestId/absolute same-clock deadline (not renewed
relative budget on each phase), real2slot admission before handler task creation,
no queued FULL. Client cheap lock releases before IPC; SERVER independently owns
same fd from before FULL through actual work/result/cleanup. No SCM_RIGHTS/stale
PID lock stealing. Peer credentials+marker/process start+nonce+source bindings,
private filesystem socket inode distinct from socket FD inode. Bind before marker,
no FULL before publication; typed owner rollback/shutdown/inode-safe cleanup.

Each FULL gets NEW session on existing role engine, unchanged repository/DSN/SQL/
fingerprint/transaction predicates; no per-probe dispose/cache clear. Current
owned ephemeral Redis/HTTP cleanup preserved, no extra resident pools. Explicit
managed client stdlib-only; existing Settings/dotenv resolution allowed only when
explicit config incomplete, never an alternate .env parser/direct cold FULL.
Schema/reset/dump standalone unchanged. No proactive validation/healthy cache/new
process/container/cgroup/resource/timeout/cron/job/public endpoint or topology.

Cancellation/disconnect is not actual completion: retain owned futures/FD through
cleanup including already running to_thread; narrow private join orchestration
allowed, no shared session/parser rewrite/pool. No late positive, no new FULL if
cleanup live/uncertain. Shutdown must report UNKNOWN rather than false complete
when it cannot join; original deadlines/predicate strictness remain. A mere async
semaphore after Task scheduling is not bounded connection admission. Overflow/
malformed frames cannot obtain cheap busy refund or enqueue observation.

Primary references read:
[Python3.11 Unix streams](https://docs.python.org/3.11/library/asyncio-stream.html#asyncio.start_unix_server)
automatically schedule coroutine connection callbacks; own2slot admission required,
no3.13 cleanup_socket API. [time.monotonic](https://docs.python.org/3.11/library/time.html#time.monotonic)
is used for local absolute deadline, shared Linux container clock only, not UTC or
cross-host assumption. [asyncio cancellation/timeouts](https://docs.python.org/3.11/library/asyncio-task.html#asyncio.wait_for)
can outlast requested timeout while cancellation settles; not a hard completion
proof. [Linux unix(7)](https://man7.org/linux/man-pages/man7/unix.7.html) defines
pathname socket length/peer credentials; request/reply binding is not new same-UID
security boundary. All protocol work read-only, strict original stdout exits.

Before native: real Linux socket/client/server, shared codecs and actual producer
identity/body, PostgreSQL/Redis freshness/pool ownership, async+thread cancellation/
disconnect/EOF/FD and slots guards, meaningful mutations, exact bot+both ARQ real
lifecycle/autospec callers and unmanaged Settings behavior. Both genuine revised
source versions implement resident lifecycle/protocol, full unchanged native/
artifact/schema/Nginx/047/048/recovery/rollback/actualcaps/cold-chart0.25/60s/code/
final CI/review still required. Current2517backend/417frontend guards preserved.
Private IPC proof is not full release/old production rollback acceptance.
Same claim/branch/draft PR114; main docs/task approval only, no implementation/
submit/validated SHA/done/merge/deploy/next task. Hooks/CLI146/links/diff before
publication; all prior Q1–Q8/40-35min/120+10+20+3full protections remain.
