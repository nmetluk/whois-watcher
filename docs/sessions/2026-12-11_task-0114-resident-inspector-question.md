# TASK-0114 — Q114-09: fresh private inspection in the managed role

## Actual boundary after Q114-08

Inspected genuine code A `0a3c84b07356ca097023fc0774c120a679675704` and docs B
`c169f15e28042ca0a7d1a48ccaf6a146db4c4a3d`.
[Native150160878581 /CI48833064395 attempt2](https://github.com/nmetluk/whois-watcher/actions/runs/48833064395/job/150160878581)
finished **1failed/4passed1354.78s**, original120s bootstrap timeout on previous A.
First frame never completed; no renewal. Final joined locals EACH role:
11certified starting,4certified busy,3charged timeouts,0success. Earlier exception
note has scheduler timeout2 before its final increment; final locals contain3.
No fourth execution, direct core diagnostic, timeout refund or remote-death claim.

Actual Q8 allocation observed: worker/scheduler NanoCpus400000000 EACH,
Memory402653184/Pids128; baseline/migration/baseline_down/baseline_roundtrip and
chart helpers NanoCpus250000000/Memory402653184/Pids128. Native emits exact helper
and role IDs, timestamps, phase and post-completion overlap model. Baseline/chart
running data+proxy0.70 plus separate helper0.25 yields configured0.95CPU. This is
not instantaneous peak usage/global CPU proof. Bot startup and later backup/reset
paths were NOT reached; their source/unit coverage is not actual native cap proof.

Q7 cold existing chart repeated successfully at0.25: **29503ms/60000ms**, completed1/
failed0/photos1, real decoded PNG1428x918/57038bytes, digest
`be0f25dc50d8fb1ad8687ca7b845008f62f0fdcbe959da1611ec17e1efcfea26`.
Helper interval17:41:17.014722321–17:43:04.442735163UTC (job elapsed is a separate
29.503s measurement); acknowledged stopped helper removed before runtime roles.
Both genuine OCI builds/load/readback/early Q5/baseline migrations completed.
Full apply/recovery/rollback/047/048 and remaining native tests are not verified.

| Captured diagnostic | worker | scheduler |
|---|---:|---:|
| Running/ExitCode/OOMKilled |true/0/false|true/0/false|
| CPU/memory sample |40.75%/187.8MiB|40.77%/196.6MiB|
| main Python elapsed/CPU |122s/14s|124s/14s|
| cgroup usage_usec |50082370|51265774|
| throttled/total periods |1248/1255|1279/1286|
| oom/oom_kill |0/0|0/0|

Main processes are in ep_poll, markers exist, normal ARQ health logs run every5s;
this is not replacement readiness or an isolated causal profile. Cgroup includes
health/inspect children. Remaining Python inspector samples are runnable at9s/2CPU
and12s/3CPU seconds. CLI timeout does not establish remote exec termination.
Q8 did not establish a successful full observation; no further CPU increase is
proposed or implemented. Work17:22:30.350346UTC/cleanup17:45:34.312703/
exit17:45:42.828740; normal4pidfd-bound exit proof. Historical db6a UNKNOWN remains.

Current ordinary CI: **2517backend/7dedicated-native skips575.60s,417frontend**,
Ruff/Black/mypy198/lint/types/build/icons/PG/Redis/migrations, Handoff48833064412
and3VDSsmokes48833064688 green. Attempt1 Buildx120s download timeout preceded any
builder/test; same-SHA retry only after whole workflow completion. Attempt2 above
is the runtime result. Same claim/draft PR114, no submit/validated SHA/done/deploy.

## Source/local evidence and why a new decision is needed

Every FULL CLI starts a new Python process and imports
src/services/release_probe.py, Settings, Redis, aiohttp, SQLAlchemy/ORM and the
eager src/db/repositories package before entering the async inspection body.
The role already has that runtime loaded. The fd lock serializes observations;
it does not remove repeat cold initialization. Local fresh-process import trace:
full probe module0.318s cumulative, eager repository package0.085s, SQLAlchemy0.046s,
aiohttp0.045s on the local host (overlapping cumulative times, not an additive
native CPU estimate). Existing source trace is not proof of sole native cause.

One bounded local read of the actual strict Manifest reader with38 real local
frontend inventory records took5.688ms; successful equality control passed.
No parser/cache alteration follows from that sample. No new remote diagnostic,
runtime experiment, process/pool/container, or repeated heavy native run was made
after the failure. Private inspection still has no native positive.

The current Q6 approval allows light CLI/delegated standalone async observation;
Q8 preserves10s/120s/counters/protocol and requires a decision before further
probe/resource/cache redesign. Moving fresh work into a role-owned private
listener is therefore a material protocol/lifecycle departure requiring approval,
not an inferred routine import fix. No implementation/prototype is published.

## One recommendation: role-owned fresh inspection, same external CLI

1. Keep `python -m src.release_probe` and its closed stdout/exit0/1/2 contract,
   Native argv/deadlines/counters and Docker health cadence unchanged. Managed
   inspect client is stdlib-only; it does not import HTTP/ORM/Redis/bot runtime.
   schema/invalidate-freshness/dump remain the current standalone path. Only
   managed roles create a private Unix listener inside existing role process;
   unmanaged/dev startup has no new required config/listener. No new jobs/cron/
   processes/containers/cgroups/public port/HTTP route/registry entry.
2. Fixed pathname `/release-runtime/inspect.sock` relative to the already validated
   WW_RELEASE_DIR, private owned parent, fresh socket0600. Bind before publishing
   ready.json. Refuse existing/foreign/symlink/hardlinked/unsafe entries; no adopt,
   stale-file guessing, abstract-socket fallback or new path/URL input. Capture
   parent/socket filesystem inode and listener identity. Client verifies pathname
   stability and Linux SO_PEERCRED UID+server PID against marker PID/start/nonce;
   server verifies same-UID local peer and a closed instance-bound request. Do not
   incorrectly equate socket FD inode with filesystem socket inode.
3. Exactly one request method, inspect. Length-prefixed closed JSON request/reply,
   each<=4096bytes, strict types/keys/duplicates/EOF/trailing-data guards. Request
   binds role/PID/start/nonce/source/payload/release and remaining local client
   budget_ms in1..10000. No arbitrary commands/SQL/URLs/schema/reset/dump method.
   Reply binds exact status0/1/2 to the existing ProbeSnapshot/ProbeNegative body;
   CLI emits only that original body and exact exit. Unknown/malformed/mismatched
   peer/instance/socket/exit/body is fatal2, never a healthy or retry fallback.
4. Preserve same owner-safe `.probe.lock`, O_NOFOLLOW/private-parent/regular/
   UID/nlink1/mode0600/inode/noninherit checks. Explicit Q6 amendment: client may
   perform cheap lock/context validation, then RELEASE its lock before IPC;
   the SERVER independently acquires and owns the SAME nonblocking fd flock
   before any FULL work and holds it through result validation/send/cleanup.
   There is no FULL work in the handoff gap. Certified starting remains missing
   marker only; busy only a confirmed valid fd-lock conflict with no new full
   observation. No lock stealing/PID kill/healthy cache. Recheck parent/lock/socket
   identity before positive. Server-owned FD survives CLI timeout/disconnect;
   release only after actual observation cleanup, not client-liveness inference.
5. On each accepted FULL request call the same fresh inspection body: full typed
   Manifest/Marker/process identity, current schema head/profile via existing
   ReleaseStatusRepository/get_session, fresh RedisPING/PTTL native key, and bot
   loopback HTTP predicate. No cached healthy snapshot, prior heartbeat reuse,
   proactive verification or preload/prewarm/render. Same Settings/.env/DSN/
   repository/JSON/fingerprint/session commit+rollback behavior. Borrow the role's
   existing engine; do not call the old disposable-child `dispose_engine()`
   wrapper per resident observation. Existing owner shutdown disposes its engine
   after this owned handle is stopped. No raw-driver/DB parser/SQL/export cleanup.
6. Client has ONE absolute10s bound including request/read/parse, not per-phase
   resets; server work clipped to supplied remaining_ms and10s, with late result
   never positive. Native original120/smaller caller, one20s renewal including
   TTLwait, max3FULL total perrole and reserve-before-dispatch remain unchanged.
   Native may have a smaller remaining deadline and still rejects late output.
   Cancellation propagates; timeout/disconnect may leave cleanup in flight,
   retaining server FD until finished. No automatic replay, extra full diagnostic
   or claimed remote death. Starting/busy refunds require certified no new work.
   At most2 accepted handler slots/backlog2; only1FULL under fd lock. Excess or
   malformed requests cannot enqueue FULL work or obtain an uncertified busy
   refund. Existing health requests are not free controller observations.
7. Managed lifecycle owns a typed handle captured by existing bot/ARQ DI contexts,
   never global Bot/Dispatcher. Start listener before marker; shutdown removes
   only its own marker, closes accepting socket, cancels/awaits owned active work
   and unlinks only matching captured socket inode. Uncertain cleanup retains/
   reports unknown, no guessed unlink/unlock. Same process/native nonce/health key
   and source CAS rules; both genuine revised A/B images must implement this.

Permitted source requested: narrow src/release_probe.py, private service/lock/IPC
module(s), managed release_diagnostics start/stop and its exact bot/ARQ callers/
fixtures, closed IPC contracts/tests/docs. No repository package export change,
schema/SQL/Settings/session implementation/worker topology/dependency/lock/cache
env/resource/timeout/runner/daemon/public API/auth/rate change. This is fresh
read-only work in an existing role, not a cached health result or new worker.

Primary API constraints consulted: Python3.11
[Unix stream functions](https://docs.python.org/3.11/library/asyncio-stream.html#asyncio.start_unix_server)
provide local async streams; use explicit owned cleanup, no newer cleanup_socket
argument. Linux [unix(7)](https://man7.org/linux/man-pages/man7/unix.7.html) documents
pathname sockets/credentials. Native runtime remains Linux; portable control and
SSH framing remain unchanged. No general new runner security boundary claimed.

## Required proof if approved

- Fresh actual CLI no heavy imports even for FULL; standalone schema/reset/dump
  unchanged. Exact bot and both ARQ entry/cleanup paths with autospec and real
  lifecycle, no listener in unmanaged/dev mode; managed roles work with or
  without an admin channel. Unsupported role/mode fails before listener/marker.
- Real local Unix request/delivery/peer identity, new uncached SQL/Redis reads
  every time; actual PostgreSQL fingerprint/head parity/new session and existing
  engine lifecycle. Parent/lock/socket swap/permissions/type/nonce/PID/start/extra/
  malformed/exit mismatch/oversize/EOF guards with valid positives.
- Real fd singleflight across health/controller, busy no work, disconnect/timeout/
  cancellation holds FD until actual cleanup; restart does not reuse old socket/
  nonce/snapshot. No late positive, no unbounded tasks or resource count increase.
  Mutation sensitivity of freshness/identity/lock/counter guards, restored source.
- Same3FULL/120/10/20+TTLwait tests, genuine A/B, first cold actual ARQ chart at
  unchanged0.25/384MiB/Pids128/60s and expected normal photo, actual runtime0.40/
  helper0.25/phase caps. Full unchanged OCI/Compose/Nginx/schema/047/048/recovery/
  rollback/native/code/final CI; current2517backend/417frontend guards preserved.

**Approve this precise private resident-inspection amendment before implementation?**
No further CPU/deadline expansion or another unchanged heavy retry is proposed.
Task stays CLAIMED/PR DRAFT until full green code CI then ready/submit/status/
final CI/review. No self-merge/done/deploy/production/next task. Historical db6a
UNKNOWN cleanup remains separate. Current proposal is not native success or
accepted implementation. Local own PG/Redis stay stopped; checkout/data retained.
