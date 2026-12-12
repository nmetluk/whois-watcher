# Q114-06 — concrete D5 probe sampling refinement, decision requested

TASK-0114 / same claimed branch / draft PR114. Date2026-12-11, Europe/Moscow.
Inspected source79f02a2272448ba92dfd0df5fb362248c714f025; this is a proposal,
not an accepted runtime adaptation or successful native verification.

## Actual evidence

[Retry149949591950](https://github.com/nmetluk/whois-watcher/actions/runs/48773716429/job/149949591950)
on79f:1failed/4passed1407.45s, readiness_timeout. Early real Q5 topology/HTTP/
exact cleanup, two genuine builds/load/readback and named baseline migrations pass.
The alias InvalidSpecError is gone. Scheduler isRunning with real ARQ completions,
5s health recordings and a valid ready marker; worker isRunning with no ready
marker/log. Both direct private inspect processes hit the existing10s exec timeout.
No CPU/memory counters were collected; CPU contention/OOM is NOT asserted as a
proven sole cause. No readiness/verification receipt/complete protocol success.

Work11:41:09.536228UTC; cleanup12:06:34.161677; exit12:06:40.635860;
jobcomplete12:06:46. No deadline signal;4pidfd exits and normal namespace cleanup.
Ordinary samehead2417backend/7dedicated-native skips and417frontend green.
First attempt149944087763 stopped before tests at120s Compose download; only
failed job rerun sameSHA/pins/bounds after workflow completion.

Source [probe entry](https://github.com/nmetluk/whois-watcher/blob/79f02a2272448ba92dfd0df5fb362248c714f025/src/release_probe.py)
imports HTTP/Redis/ORM stacks before checking a missing marker. Docker health
and controller may start these imports concurrently inside each existing0.25CPU/
384MiB role. This is a source-supported contributor, not a measured resource
diagnosis. Native controller currently polls the same failed observation until
the whole120s budget; its renewal has no separate20s sub-bound. Accepted design
states20s renewed heartbeat and up to3 readonly attempts. The mapping of cheap
startup/busy observations to those attempts needs an explicit D5 decision.

## One recommended variant (no resource/deadline expansion)

Keep `python -m src.release_probe` and its `inspect/schema/invalidate-freshness/
dump` modes. Add a stdlib-only entry before runtime imports. Inspection with
explicit managed env and no ready marker returns a **negative** observation,
without importing HTTP/Redis/ORM. Missing explicit env retains existing Settings/
dotenv behavior. Schema/reset/dump always delegate to the original async code;
they require no runtime marker. No new required dev settings.

Only after marker exists, take one nonblocking exclusive fd flock on
`/release-runtime/.probe.lock`, inside the existing private per-container tmpfs.
O_NOFOLLOW, regular/nlink1/currentUID/mode0600; foreign/symlink/hardlink/public
file→negative, no adoption/chmod/unlink. Busy→negative, never cached success or
queued blocking wait. FD closes on exit/cancellation; kernel releases it when
descriptors close. This is only probe serialization, not release-run ownership/
controller locking or ADR047 fencing. Positive observation ALWAYS executes all
existing async identity/PID/nonce/schema/Redis/native-TTL/bot-health checks.

[Python fcntl](https://docs.python.org/3.12/library/fcntl.html#fcntl.flock) and
[Linux flock](https://man7.org/linux/man-pages/man2/flock.2.html) describe the
nonblocking lock and descriptor lifetime. Only local private Linux tmpfs is used;
no network filesystem, new package/tool/service or claimed new security boundary.

Use a closed private negative IPC record, still exit1:

```json
{"ready": false, "stage": "starting"}
```

`stage` is exactly `starting` (no marker, no runtime imports), `busy` (lock held,
no full observation) or existing `managed_probe` (full observation failed).
Positive wire fields stay unchanged. Malformed/unknown stage is fatal; it is not
a refund/fallback. No public HTTP/API/version change or application retry policy.

Controller applies these exact limits per readiness call:

- Startup absolute deadline stays120s (or the existing smaller caller budget).
- Renewal begins only after the first complete valid snapshot; its deadline is
  `min(original_deadline, renewal_start + 20s)`. The existing >6s TTL wait remains.
- At most **3 full probe executions per role TOTAL across startup+renewal**,
  including successful observations and timeouts. Never a fourth full execution.
  A valid startup and valid renewed observation therefore normally consume2.
- `starting/busy` are cheap negative preconditions, not DB/Redis/bot-HTTP checks;
  they do not consume those3 full executions. They are polled with existing1s
  pacing only inside the same absolute deadlines. No cached healthy observation.
- A failed full observation consumes an attempt. Immutable identity/nonce/
  process/schema contradictions remain fatal. A successful renewal must keep
  the same role/container/runtime/PID/start/nonce/key and show live renewed TTL.
- No extra HTTP smoke retries/slots: existing16-request/byte/deadline budget stays.

This explicitly bounds real dependency work instead of increasing timeouts,
CPU/memory, jobs, health-key TTL/interval or delivery/cron parameters. It does not
promise a lookup SLA or mask a runtime that fails the unchanged full checks.

## Prepared source proof and remaining work

An unpushed local implementation prototype preserves the complete async probe
AST unchanged except executable entry relocation tosrc/services/release_probe.py;
the public module becomes the light entry. All callers were grepped: two internal
test imports and the synthetic original-traceback diagnostic move to the async
module; all CLI strings stay unchanged. No general get_session change.

The local prototype already has the fast negative path, fd serialization and
polling of transient renew negatives within the original deadline. **Closed new
stage tags/3-full-attempt accounting/separate20s renewal are NOT implemented or
launched yet; they depend on this decision.** No proposed variant native CI ran.
Full source adaptation remains unpushed; published baseline is79f plus docs only.

190 release/static/realPG controls pass on frozen3.12(14.19s)/3.11(12.99s);
mypy198src passes. Meaningful red→green: old no-marker entry imports forbidden
aiohttp before rejecting. Real two-process tests exercise busy→false, killed own
child→fd release→next uncached full delegate, plus symlink/hardlink/public lock
rejection and unchanged schema-mode delegation. Removing flock turns the busy
regression red (unexpected0/readytrue). Renewal clock controls cover transient
negative→same-process success, changed nonce→fatal and same absolute deadline;
old immediate failure mutation turns the positive transient case red. Mutations
restored. Full existing async positive/schema/Redis/TTL/identity tests stay intact.
These are component proofs, NOT real native startup/verification evidence.

After approval: implement exact closed tags/counts/20s bound, sensitive budget/
malformed/timeout/identity controls, full frozen gates. Two genuine source
snapshots used for the next paired rehearsal must BOTH include the revised probe:
one code commit followed by a separate docs/evidence commit in this same branch,
then unchanged HEAD^/HEAD test selection. Do not mount replacement product code
into an older image or claim79f's unrevised probe was validated. These are fresh
unreleased candidate snapshots, not approved production rollback releases.

Run the complete native OCI/Compose/Nginx/schema/047/048/recovery/rollback matrix,
full code CI→ready/submit→status→final-SHA CI→architectural review as before.
Same claim/branch/PR; taskclaimed/PRdraft. No source protocol changes beyond the
approved decision, no resource/tool/runner/daemon/production changes, no self-merge/
done/deploy or following tasks. Request the concrete D5 interpretation above
before private IPC/budget semantics are expanded silently.
