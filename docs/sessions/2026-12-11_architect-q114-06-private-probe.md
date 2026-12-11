# Q114-06 — private inspection IPC and D5 accounting decision

Дата:2026-12-11 (Europe/Moscow). Роль:архитектор. TASK-0114/Issue113/PR114.
[Question](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7620508696),
[published report4f8db94](https://github.com/nmetluk/whois-watcher/blob/4f8db9432d4c2a23c29924d0f689cb0b546bed54/docs/sessions/2026-12-11_task-0114-private-probe-refinement.md),
[actual79f native149949591950](https://github.com/nmetluk/whois-watcher/actions/runs/48773716429/job/149949591950).
API/logs inspected: readiness_timeout1failed/4passed1407.45s after earlyQ5 positive/
cleanup, actual builds/readback and baseline migrations. Scheduler real ARQ jobs/
5s health/marker, workerRunning/no marker, both direct diagnostic probes10s timeout.
No CPU/memory/OOM measurements; such cause not asserted. Ordinary2417/417 is not
native success. Published source imports HTTP/Redis/ORM before missing marker;
controller retries generic failure through120s without explicit20s renewal cap.

Approved light same-CLI entry for explicit managed inspect, private owned tmpfs
fd flock before heavy imports, no healthy-result cache; full positive predicates
unchanged. Schema/reset/dump and legacy Settings/dotenv delegated unchanged.
[Python fcntl docs](https://docs.python.org/3.12/library/fcntl.html#fcntl.flock)
and [Linux flock man-page](https://man7.org/linux/man-pages/man2/flock.2.html)
confirm nonblocking advisory open-file-description locking/last-descriptor close;
not a PID lease or delivery/run fencing. Bind regular/nlink1/currentUID0600/
private path-inode validation, no follow/truncate/adopt/chmod/unlink, no inherited
FD leak or stale-PID killing. Only inspect serialized, not metadata operations.

Concrete D5 decision in canonical task: original120s/smaller caller absolute
budget; complete first frame then ONE20s renewal window incl existing>6s TTLwait,
exec/poll/parse, no late result acceptance.3controller full executions perrole TOTAL
startup+renewal incl success/failure/timeout, no fourth. Reserve before dispatch;
only certified starting/busy with no full work exempt, not refund failed attempt.
Within-call baseline for comparison allowed, not cached new/renewed readiness.
Existing periodic health independent/no new cadence/no free evidence; same fd
serializes all inspectors. CLI timeout does not prove remote process exit.

Binding IPC clarification: transient negative exit1 exact ready:false/stage
starting|busy|managed_probe; positive wire/exit0 unchanged. Immutable identity/
schema/process/key/config/unsafe lock/unknown errors cannot hide behind generic
retry. Narrow inspect-entry exception→fatal exit2 with same managed_probe record
allowed; known transient full failures may exit1, all full attempts charged.
Do not route through old catch-all main and lose fatal cause. This is a private
IPC refinement, no public API/new mode/positive-predicate relaxation. Async full
logic/schema/dump/reset remains semantic equivalent, narrow classification only.

Unpublished local prototype deliberately NOT inspected/tested;190local component
checks/AST claim only author's report, not independent code/native evidence.
After approval: published source/types/counters/fatal/lock/clock/cancel controls,
both genuine codeA/docsB candidates containing revised probe, full unchanged
native protocol/code/final CI/review. Not new product-code mount into old image
or proof that79f worked. Same branch/claim/draft PR114, no new claim/PR. Resources/
operation deadlines/tools/TTL/cron/047/048/auth/rate/schema/publicAPI/production
unchanged; no reviewer runtime/daemon/SSH/native launch or production action.
Task/ACTIVE/STATE decision published before handoff; hooks/CLI/links/diff checked.
