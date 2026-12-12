# Q114-12 — CI total window and live progress decision

Дата:2026-12-12 Europe/Moscow. Роль:архитектор. TASK-0114/Issue113/PR114.
[Canonical proposal with complete prototype text](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7641568747).
Inspected published head e01c79b5b3e375eb92afc392adc90e6aa0d51c27, actual
[native150415357499](https://github.com/nmetluk/whois-watcher/actions/runs/48906372186/job/150415357499)
API/logs:19prebuild ownership/signal/pidfd controls PASS, native profile no returned
result; exact existing SIGUSR1 work budget timeout. Recomputed work
00:43:58.392993UTC→signal01:28:58.397034 =2700.004041s. Job setup00:43:42,
cleanup01:28:58.425175/4pidfd exits01:29:23.794151/controller exit01:29:24.122837/
jobcomplete01:29:29; old hard01:33:42, actual margin253s. Setup16.392993s before
work timer. This is not manual active cancellation, minimum5min cleanup margin
or independent post-job daemon/transaction completion certificate. Historical
db6a and253d75f cancellation UNKNOWNs stay separate.

Current native stdout held by default fd capture and unfinished test report lost
on child termination. BuildKit tail does not identify chart/cutover/receipt/048
stage; no nearly-done/55fits claim. Previous Redis fatal/chart unknown are separate
cases; neither caused nor fixed by this total timing decision. Source/current
CI/reporting implementation not accepted. No reviewer runtime/production launch.

Approve ONLY .github/workflows/ci.yml release-contract timeout50→60 and
scripts/ci_release.py work_budget default45*60→55*60; SAME pytest child argv adds
-u before -m and --capture=tee-sys, keeps tests/release/-v/-x/-rP/basetemp/full
trace/project strict warnings/all scenarios/exit status. Existing parent/child
signal/ownership/guardian/waits and0.03s controls unchanged. Corresponding exact
argv callers/comments/tests/docs may adapt mechanically, not weaker assertions.
[Task binding](../../handoff/tasks/TASK-0114-unified-release.md#q114-12--approved-ci60work55-and-live-python-capture-2026-12-12)
supersedes historical50/45 for total CI window only.55 includes bootstrap,
download/build/tests.60−55 nominal5min; actual setup/signal/cleanup/exit before
hard limit must be measured, no minimum/zero-leak/SIGKILL guarantee.

Read [pytest capture docs](https://docs.pytest.org/en/stable/how-to/capture-stdout-stderr.html):
tee-sys captures+forwards Python sys streams, not arbitrary descriptor/subprocess
capture. Read [Python3.11 -u docs](https://docs.python.org/3.11/using/cmdline.html#cmdoption-u):
unbuffered stdout/stderr/text layer, not stdin. Independently inspected installed
pinned pytest9.1.1 TeeCaptureIO source: write records via CaptureIO then forwards
to original stream. This supports proposal mechanics, not native success, lossless
log guarantee, bounded memory proof or phase/receipt authority. Keep explicit
capsys/capfd/output/privacy/file limits; no -s/exit-status piping/new probes.

Reviewed Issue-published exact prototype: actual main/budget with only external
bootstrap/Popen boundary capture, then same generated argv launches real tiny
pytest with project warning config/owned cache. Marker must reach parent before
parent opens gate; child then retains expected RuntimeError/report/exit1. Planned
ONLY capture removal red target is no live stage, not warning/Settings mismatch.
Unpublished local working copy not inspected/run/accepted; author's53passed/15skips
on3.11/3.12 are author component report, not current published/Linux proof.
Cheap live-argv control must confirm before heavy (pre-app group/equivalent
explicit current-SHA Linux gate); all signal/pidfd/failure/restore controls remain.

Every smaller build/transfer/backup/migration/recover/smoke/helper/download120s/
HTTP/probe120/10/20+TTLwait/3FULL/chart60/helper120/CPU0.40+helper0.25/memory/Pids/
Q8 accounting, ARQ connection timeout/pool/retry/cron/Settings/runtime, auth/rate/
schema/dependencies/locks/runner/fork/permissions/pins/trust/daemon/credentials/
production preserved. No cache/prewarm/parallelism/drop/xfail/skip/fake/progress-as-
receipt/source replacement shortcut. Capture logs observation-only, durable
proof still required. Another material failure needs precise evidence before
further departure, no implicit larger budget/guarantee of completion.

Same claim/branch/draft PR114, ordinary main merge/preserve history, genuine
local A(code)/B(docs) batch without active-docs cancel loops/gate bypass. Source/
functional components→full unchanged native BOTH-loss/recovery/rollback/047/048/
roles/strict smoke/chart/receipt/actualcaps/OCI/Compose/Nginx/IPC/codeCI→ready/
CLI submit→status→final-SHA CI→architect review. No self merge/done/deploy/next.
Architect docs/task/ACTIVE/STATE only; hooks/CLI146/links/diff/remote main before
handoff. Approval is scope/reporting/window only, not implementation acceptance.
