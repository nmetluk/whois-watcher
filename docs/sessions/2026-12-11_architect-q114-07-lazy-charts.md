# Q114-07 — scoped lazy chart import decision

Дата:2026-12-11 (Europe/Moscow). Роль:архитектор. TASK-0114/Issue113/PR114.
[Question](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7624104642),
[published proposal db6a20c](https://github.com/nmetluk/whois-watcher/blob/db6a20c8084257a73374e6e5f692def523cac9ae/docs/sessions/2026-12-11_task-0114-cold-chart-import-question.md).
Inspected published source d362f3eae9ba9fbf8524040b3fa33b18ecf0c48a and actual
[native150035762607](https://github.com/nmetluk/whois-watcher/actions/runs/48800170408/job/150035762607)
API/logs:1failed/4passed1186.55s, ORIGINAL120s readiness_timeout, no first marker/
positive/renewal. Final joined locals14starting+1timeout perrole; earlier note
snapshot is not final tally. No extra heavy diagnostic. EarlyQ5/build/readback/
baseline migrations positive, not full native success. Other exact-head
checks success, Release contract failure; ordinary green is not paired proof.

Own synthetic observed0.25CPU/384MiB,25.10/24.97% CPU,174.7/169MiB, usage32.229/
33.554CPU seconds, throttled periods1287/1289 and1340/1342, OOM/OOM-kill0. Python
main runnable14/15CPU seconds after121/129wall. Cgroups include main/inspect/
health children, no isolated Matplotlib attribution/Python stack; no sole-cause
claim. Logs both cache permission failure/temporary fallback. Cleanup4pidfd exits,
work14:14:36.437905UTC/cleanup14:34:38.845849/exit14:34:47.472926/jobcomplete14:34:52.
No reviewer Docker/daemon/native launch/production action.

Source inspection confirms WorkerSettings functions/cron imports daily_graph_report
which imports charts before runtime admin/no-bot guard. charts globally imports
Matplotlib/Agg/pyplot/DateFormatter; normal rendering already uses to_thread,
existing fallback runs outside. All production charts call sites searched: this
one task. Four source/test files charts/daily_graph_report are byte-identical to
main; their tests currently real-PNG normal/empty/partial but mocked task send.
Author's isolated sentinel reproduction not independently re-executed by reviewer;
import linkage directly visible in published source. No patch to unpublished code.

Approve only lazy imports/backend selection inside existing render closure and
normal+fallback in same existing to_thread. Preserve API/data/layout/fonts/PNG/
registration/60s timeout/caps/cache policy; no general import/performance cleanup.
[Matplotlib backend docs](https://matplotlib.org/stable/users/explain/figure/backends.html#selecting-a-backend)
support explicit backend before figures and non-interactive Agg PNG;
[thread/figure FAQ](https://matplotlib.org/stable/users/faq.html#work-with-threads)
warns no general thread-safety. This is existing call model preservation, not new
parallel rendering or proof first-use succeeds. Own-figure close on relocated
exception path allowed narrowly; no global close-all/policy change.

Binding tests in [canonical task](../../handoff/tasks/TASK-0114-unified-release.md#q114-07--approved-localized-lazy-chart-import-2026-12-11):
fresh actual WorkerSettings/functions/cron/no-channel without Matplotlib; first
import and normal/fallback off event loop; meaningful normal4series/empty/partial/
API/real decoded PNG/cancel/error/send/noop/spec-autospec and sensitive eager-import
regression. Actual cold FIRST eligible existing ARQ chart report must collect/
import/render/controlled send under SAME60s/0.25CPU/384MiB/current native profile,
no prewarm/cache env changes. Real expected normal PNG and send required because
task catches Exception and returns None even when render/send failed. No actual
Telegram/user data. First-use cost moved, not removed; failure needs evidence and
new decision before expansion. No existing readiness/operation caps expanded.

Then both genuine revised-source bundles contain revised probe+lazy charts and
full native/code CI→ready/CLI submit→status→final-SHA CI→architect review. No
renderer stub/old image source replacement/new job/cron/timeout/cache workaround.
Same claim/branch/draft PR114; scope approval not accepted implementation/native
success/done/merge/deploy. Published task/ACTIVE/STATE/report; hooks/CLI146/relative
links/diff checks required before handoff. No new app implementation by architect.
