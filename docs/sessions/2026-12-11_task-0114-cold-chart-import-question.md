# Q114-07 — cold chart import boundary, decision requested

TASK-0114, same claim/branch/draft PR114.2026-12-11, Europe/Moscow.
Inspected code d362f3eae9ba9fbf8524040b3fa33b18ecf0c48a; proposal only.
No charts/product adaptation implemented. Q114-06 protocol remains approved.

## Actual revised-probe evidence

[Native150035762607](https://github.com/nmetluk/whois-watcher/actions/runs/48800170408/job/150035762607)
finished1failed/4passed1186.55s. EarlyQ5 topology/two actual127bindings/static/
private404/exact cleanup, both genuine revised builds/load/readback and named
baseline migrations pass. Bootstrap reaches the ORIGINAL120s readiness_timeout,
not a fourth attempt or renewal timeout. Both roles have14 certified starting
replies and no positive observation/ready marker. Final joined traceback locals
show1charged timeout per role; an earlier exception-note snapshot records the
other role's timeout before it completed, so that note is not a final tally.
Remote exec death is not inferred from timeout. No extra full diagnostic ran.

Post-failure bounded exact-own observations:

| Role | CPU observed | Memory / limit | Main Python CPU / elapsed | cgroup usage_usec | periods/throttled | OOM/OOM-kill |
| --- | --- | --- | --- | --- | --- | --- |
|worker|25.10%|174.7MiB/384MiB|14s/121s|32229251|1289/1287|0/0|
|scheduler|24.97%|169MiB/384MiB|15s/129s|33554437|1342/1340|0/0|

Both actualNanoCpus250000000, Memory402653184, PidsLimit128, Running=true,
OOMKilled=false. Main Python processes are runnable (Rl). Cgroup CPU includes
main+health/controller children; it is NOT isolated Matplotlib CPU attribution.
No Python stack sample was taken. These counters prove observed throttling and
no recorded OOM kill; they do not prove a sole CPU/font-cache root cause.

Both logs state permission denied creating/app/.config/matplotlib, followed by
Matplotlib selecting a temporary/tmp cache. No font-cache behavior was changed.

LifecycleUTC: job14:14:16/work14:14:36.437905/cleanup14:34:38.845849/exit14:34:47.472926/jobcomplete14:34:52.
4pidfd-bound descendants exited; normal owned namespace/builder cleanup, no
controller deadline signal. No verified receipt. This is not production evidence.
Ordinary same-head2468backend/7dedicated-native skips497.75s/417frontend/mypy198
are green. Exact-head local frozen3.11:2468passed/7skips147.62s. Handoff green;
one separate VDS smoke check was queued at the last snapshot, not claimed green.

## Source inventory and bounded reproduction

- [ARQ registration](https://github.com/nmetluk/whois-watcher/blob/d362f3eae9ba9fbf8524040b3fa33b18ecf0c48a/src/tasks/arq_config.py):
  `WorkerSettings.functions` calls `_build_functions()`; it imports `daily_graph_report`.
  _build_cron_jobs imports the same callable separately. Names/cron/consumer
  semantics are outside this proposed change.
- [daily_graph_report](https://github.com/nmetluk/whois-watcher/blob/d362f3eae9ba9fbf8524040b3fa33b18ecf0c48a/src/tasks/daily_graph_report.py):
  module-level charts import occurs BEFORE runtime admin_channel_id/bot guards.
- [charts](https://github.com/nmetluk/whois-watcher/blob/d362f3eae9ba9fbf8524040b3fa33b18ecf0c48a/src/services/charts.py):
  global matplotlib→Agg→pyplot/DateFormatter imports; public render_daily_charts
  already sends normal rendering to asyncio.to_thread; fallback currently uses
  pyplot outside that closure. Only production caller is daily_graph_report;
  existing tests import/patch the public renderer.

Read-only bounded local fresh-process check installs a MetaPathFinder sentinel
for matplotlib then imports actual src.tasks.arq_config under synthetic settings.
It fails precisely at WorkerSettings→_build_functions→daily_graph_report→charts
→matplotlib. No worker/task execution or DB/Redis/lookup/Telegram call is made.
This verifies eager import linkage, not native import timing or sole causality.
No new runnable experiment/test file is committed at this question gate.

## One recommended narrow adaptation

Request approval to touch src/services/charts.py and meaningful chart/ARQ tests:
move Matplotlib/Agg/pyplot/DateFormatter import initialization into the EXISTING
worker-thread render closure. Keep public async API, arguments/return, Agg before
pyplot, series/layout/text/font selection/PNG semantics and current fallback.
Normal rendering AND existing fallback execute in that same to_thread closure;
this is needed to preserve access to lazy local pyplot and avoid blocking the
async event loop with first import/fallback. No new executor/concurrency policy.

Unexecuted sketch (not a product patch):

```python
async def render_daily_charts(series, days=14):
    def _render():
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.dates import DateFormatter
        try:
            # existing normal PNG composition, unchanged
            ...
        except Exception:
            # existing logging + real fallback PNG, same worker thread
            ...
    return await asyncio.to_thread(_render)
```

No ARQ registration/function/job name/cron/delivery/timeout changes, no chart
opt-out/mock in native rehearsal, no cache env/warmup/new fonts/assets/dependency/
lock/schema/setting/resource/runner/daemon/readiness-budget changes. Existing
permission warning/cache fallback may still occur on first REAL chart render;
this proposal is not a cache configuration fix. First-use cost moves to actual
rendering, so compatibility must be proved rather than assumed.

Required gates if approved: fresh-process actual WorkerSettings/cron registration
and no-channel path without Matplotlib import; meaningful import-in-worker-thread
control; actual first PNG/Agg/all4series/empty/partial/fallback and existing task
send/noop/error behavior with spec/autospec; first eligible synthetic chart report
within UNCHANGED60s job timeout and existing0.25CPU/384MiB in owned native resources.
If that fails, stop/report before any expansion. Then genuine revised-source A/B
images and complete unchanged OCI/Compose/Nginx/schema/047/048/recovery/rollback
matrix/full code CI→ready/submit→status→final-SHA CI→architectural review.
No healthy/success claim from import-only or isolated PNG proof.

## Decision and stop boundary

Approve this localized lazy thread import/fallback adaptation within TASK-0114?
It is outside the current explicit private probe/narrow lifecycle touch list;
[task binding scope](../../handoff/tasks/TASK-0114-unified-release.md) requires
an exact Issue question before a material scope departure. No general cold-import
cleanup, chart redesign or next task is requested. Same claimed/draft PR114,
no ready/submit/in_review/done/validated_head_sha. New runtime/native adaptation
waits for explicit Issue/task decision. Question-doc automatic checks are not
verification of this unimplemented proposal; unchanged known-failing runtime is
not a reason to run another heavy rehearsal before the decision. No production/
external/load/live-network/bootstrap/adoption/migration/deploy/self-merge.
