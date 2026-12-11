# Q114-10 — CI-only timing window decision

Дата:2026-12-12 (Europe/Moscow). Роль:архитектор. TASK-0114/Issue113/PR114.
[Question](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7635366693),
[published report2f6d08c](https://github.com/nmetluk/whois-watcher/blob/2f6d08c3451665b90062b0670dfc81b3be0a7c77/docs/sessions/2026-12-12_task-0114-native-window-question.md).
Inspected actual [native150284344892](https://github.com/nmetluk/whois-watcher/actions/runs/48866872328/job/150284344892)
API/logs on277806e6493b92598c0c98c9e9830e4e38537dc0:1failed/4passed2021.98s,
public_auth→rollback_failed, NOT controller timeout. Worker+scheduler bootstrap
returned renewed readiness85.927s; bot initial72.662s with renewed[] (not an extra
bot renewal proof). Seed/backup/schema/reset/static lost-ack/recover reached, full
rollback and second mandatory lost-schema-ack/recovery/048/roles/full smoke/047
consume not verified. Other six exact-head checks green, not full code acceptance.
Cold actual chart28.998s/60s and actual caps component proof remain separate.

Actual work start20:34:48.774004UTC, failure21:08:46.632627; independently recomputed
2037.858623seconds =33m57.86, remaining62.141377s from35min. Measured initial role
observations are planning comparison, not a future lower bound/SLA. Cleanup
21:08:46.761420→4pidfd exits21:08:54.787832→controller exit21:08:55.390919→job
complete21:09:01. No new reviewer/post-job daemon probe/production action; db6a
UNKNOWN complete cleanup remains separate, no zero-leak claim.

Inspected ac8ac863d2edf6d0864b8c09bf1e2067e273c696: CI values still40/35;
code diff only freshly-owned Nginx projection SAME documented map/API no-store+
add_header always and smoke controls, plus docs. Product auth/strict Smoke
unchanged. Deployment guide already requires map~^/api/webapp/ no-store;
release-design§6 requires401JSON/no-store. Actual401 body is valid unauthorized,
header omission is consistent with fixture source. Native fix not yet verified;
author's56tests/mutation not independently re-run here. This correction already
in scope, not new auth/CORS/cache-policy/hostNginx permission or gate expansion.

Approve ONLY .github/workflows/ci.yml release-contract timeout-minutes40→50 and
scripts/ci_release.py work_budget default35*60→45*60. Comments/docs/mechanical
references may track these values; operationally only two values change.
[Canonical task](../../handoff/tasks/TASK-0114-unified-release.md#q114-10--approved-ci-only-hard50work45-window-2026-12-12)
supersedes historical Q4/40-35 mentions for total CI window only. Work45 includes
all existing bootstrap/download/build/tests.50−45=5min nominal, setup consumes
reserve; record actual setup/work/signal/cleanup/exit/job completion. Same timer/
signal restore/guardian/namespace/pidfd/tracking ID/cleanup and existing bounded
0.03s behavior tests, no new deadline framework/YAML mirror/false cleanup claim.

Full matrix retained after independent fixture fix, including BOTH mandatory
lost-ack/recovery/rollback scenarios and047/048/continuity/final smoke, real paired
artifacts/OCI/load/readback/role IPC. No mock/skip/xfail/scenario drop/new parallel/
cache/prewarm/registry/artifact trust shortcut. Per-operation/probe120/10/smaller/
20+TTLwait/3full/HTTP16-slot/cold-chart60s/download120s and resource/runner/fork/
pins/permissions/daemon/provisioner limits unchanged. Routine in-scope fixes need
no new gate; another material failure needs precise evidence before expansion.
Window approval not fix/guaranteed fit/accepted code/release/deploy authorization.

Same claim/branch/draft PR114; main docs/task/ACTIVE/STATE only. Executor ordinary
merge main, preserve claim/history; source/components→genuine A/B→full code CI→
ready/CLI submit→status→final-SHA CI→architect review. No self-merge/done/deploy/
production/next task. Hooks/CLI146/relative links/diff/remote main before handoff.
