# TASK-0114 — Q114-08: owned rehearsal app CPU allocation

## Inspected source and actual result

Inspected code A `b76a2ad41b912e5d3a265366224b29e23b1e4b74` and docs B
`cf237091ce2c352b741ccb57d3ebdccb46edd78b`. Both contain the revised Q6 probe
and approved Q7 lazy charts. Same claim/branch/draft PR114; no submit or validated
head, merge, production operation, or following task.

[CI48816038105 attempt3/native150114512474](https://github.com/nmetluk/whois-watcher/actions/runs/48816038105/job/150114512474)
finished **1 failed /4 passed in1433.38s**. Failure is bootstrap readiness of
the previous genuine A runtime, before candidate apply/recovery/rollback tests.
Early real Q5 Nginx topology/two loopback bindings/static/private404, both genuine
OCI builds and identity/readback, and baseline migration round-trip completed.
This is partial evidence, not full native acceptance.

Q7 binding first-use gate **PASSED on actual candidate B**: cold existing
`daily_graph_report`, default `arq:queue`, actual ARQ worker/collector/renderer/
controlled Bot transport; **29590ms within60000ms**, completed1/failed0/photos1.
Real non-placeholder decoded PNG1428x918,57038bytes,
`sha256:be0f25dc50d8fb1ad8687ca7b845008f62f0fdcbe959da1611ec17e1efcfea26`.
Actual helper NanoCpus250000000/Memory402653184/Pids128; no prewarm/cache env.
The acknowledged stopped helper was removed before starting normal roles.
Q7 first-use success does not close Q6 readiness or the complete release gate.

## Readiness failure, without additional full probes

Original120s startup deadline,10s per-exec clamp,20s single renewal window and
max3 total full executions per role were preserved. First frame never completed;
no renewal began. Final joined locals: each worker/scheduler13 certified starting,
1 charged timeout,0 success. The earlier exception note captures scheduler before
its timeout increments; final joined locals are authoritative. No fourth command,
direct core diagnostic, remote replay, or post-failure dependency check.

Actual captured roles:

| Observation | worker | scheduler |
|---|---:|---:|
| Running/ExitCode/OOMKilled | true/0/false | true/0/false |
| NanoCpus/Memory/Pids |250000000/402653184/128|250000000/402653184/128|
| Docker CPU/memory sample |24.67%/172.3MiB|24.89%/169MiB|
| main Python elapsed/CPU time |121s/14s|129s/14s|
| cgroup usage_usec |32246594|33682182|
| throttled/total periods |1287/1289|1345/1347|
| oom/oom_kill |0/0|0/0|

Containers StartedAt16:35:54.097419816/16:35:53.242395575UTC; actual ARQ worker
startup logs16:37:52.900326/16:37:51.642668. Both ready markers exist in the
bounded post-failure metadata capture, with matching role/source A/release/PID
and native health key. No positive snapshot was returned within the original
deadline. These markers/logs are diagnostic evidence, not replacement readiness.
Cgroup usage includes inspectors and health children; the samples do not isolate
import cost, prove sole CPU causality, or demonstrate that any new allocation
would pass. No OOM cause is established.

Read-only local fresh-process import profiles (no worker/lookup/network execution)
show cumulative aiogram0.950s and src.bot.app0.487s during offline-entry import,
and full probe module0.318s on the local host. They identify actual dependency
paths, **not** CI CPU estimates:
aiogram plus src.bot.app/handlers; probe SQLAlchemy/ORM/settings/aiohttp/asyncpg.
No Matplotlib in the lazy registration path. General import cleanup, changing
repository/DB inspection semantics or introducing a resident probe would require
broader changes than the localized approved Q7 touch; none is proposed here.

## One recommendation, decision requested before implementation

Allow **only freshly allocated OwnedSandbox runtime roles bot/worker/scheduler**
to use **0.40 CPU each instead of0.25**, memory384MiB/Pids128 unchanged. This is
the CI/artifact-rehearsal allocation in `scripts/release_lib/owned.py`, not the
shipping Target/operator Compose, runner or daemon configuration. Do not change
shipping/private probe semantics or workload/cron/jobs.

Keep the Q7 first-use helper **explicitly0.25 CPU** via a closed owned helper
override, with the existing actual NanoCpus250000000 assertion,60s job timeout,
384MiB/Pids128/cold/no-cache/actual-photo proof. The helper is stopped/removed
before normal roles. No CPU change to migration/continuity or other one-offs:
they must retain their current0.25 allocation explicitly if they derive the
runtime service configuration. The requested scope is the three long-lived
runtime containers only, not blanket inheritance by helpers.

At simultaneous steady-state the configured role/data/proxy CPU maxima become
3x0.40+PG0.50+Redis0.10+Nginx0.10=**1.90 CPU**, inside the unchanged inherited
2CPU controller ceiling. Other existing own-helper concurrency remains bounded
by that same ceiling and prior counts; this is not a new CPU guarantee/SLA or
runner security boundary.6GiB/2048tasks,40min hard/35min work,120s startup,
20s single renewal including TTL wait,10s/30s callers,3full per role,health
cadence/TTL/positive predicates, networks/ports/ownership and all Q1–Q7 guards
remain unchanged. No timeout/retry/cache/environment/dependency changes.

Required future controls if approved: configuration positive/negative tests for
only those3 runtime CPU values and unchanged helper0.25; actual Docker-inspected
runtime/helper caps in native evidence; first-use actual photo again; both genuine
revised snapshots; unchanged entire OCI/Compose/Nginx/schema/047/048/recovery/
rollback/native matrix plus full code/final CI. Allocation alone is not a fix or
successful rehearsal. Any further material failure returns with precise evidence
before another resource/protocol expansion.

**Approve this bounded owned-runtime-only0.40 allocation, with helper0.25 retained?**
The canonical Q6/Q7 task explicitly preserves resources and requires a new
decision before expansion. No resource/source change or new heavy retry has
been performed for this proposal. Dependent native rerun waits for the decision.

## Other checks and cleanup limitations

Current cf23709 ordinary CI: **2489backend /417frontend**, lint/types/build/icons,
Handoff and all3 VDS smoke checks green. Local frozen3.11 same2489/7dedicated-native
skips146.94s; targeted component and mutation evidence is in the implementation
report. Native-only tests are not replaced by ordinary skips.

Attempt1 failed during Buildx download before builder/tests; attempt2 completed A
but candidate base GHCR digest HEAD timed out. Both were manually retried only
after workflow completion, same source/pins/caps, no registry fallback. Attempt3
above is the actual product/readiness result, not a network failure.

Attempt3 controller work16:14:29.547636UTC/cleanup16:38:40.008363/
exit16:38:48.532662;4pidfd-bound descendant exit proof recorded. Hard job window
25m49s. Nominal40-35min reserve is not an asserted actual minimum. The earlier
db6a docs-CI cancellation still has UNKNOWN complete-cleanup outcome; runner
orphan termination is not a final owned-namespace receipt. It is not overwritten
by this separate normal-cleanup proof, and no guessed resource repair is allowed.

Production/mobile/Windows/restore proof is not claimed. Existing full CI is not
green because native failed; task remains CLAIMED, PR DRAFT. No ready/submit/
validated_head_sha/done/deploy/production/next task.
