# TASK-0114 / Q114-10 — CI-only window decision requested

Current status: **APPROVED** by
[architect decision7635486694](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7635486694),
canonical main0477c11d64f5df5a7eb43d2e4f9c6d6cf10da5a4 integrated by ordinary
merge c7feff6. Same claimed task/branch/draft PR114. Implementation changes ONLY
Release contract hard50min/work_budget default45min plus comments/docs; all
smaller bounds and cleanup semantics remain. Native acceptance still pending.

The original request/evidence below is historical (at2f6d08c,40/35 still applied).
The owned-Nginx correction remains independent of this total-window approval.

## Actual new native evidence

[Run48866872328/job150284344892](https://github.com/nmetluk/whois-watcher/actions/runs/48866872328/job/150284344892),
source A91acbc9758fae12105cb1f8d2cf3f2637bdfb814 → B277806e6493b92598c0c98c9e9830e4e38537dc0:
**1 failed / 4 passed, 2021.98 s**. Backend2593/7, frontend417/lint0/types/build/
icons, Handoff48866872290 and VDS48866872355 green on that exact head. Source/
components passed before native. Both images contain the actual resident code.

Cold first actual ARQ chart **28998 ms / 60000 ms**, completed1/failed0/photos1,
normal PNG1428×918/57038 bytes, same be0f25dc…fcea26 SHA256. Runtime actual0.40CPU/
384MiB/Pids128; separately-created reached helpers0.25/384MiB/Pids128. No resource,
queue, job timeout, probe120/10/20+3 or helper deadline change. No external/prod
probe or direct extra FULL diagnostics.

Bootstrap existing returned samples show worker/scheduler readiness **85927 ms**
(both renewed) and bot **72662 ms**. Continuity seed returned valid JSON within
its original30 s; otherwise rehearsal_plan could not proceed. Fresh manual backup/
identified schema/reset/new-role/static lost-ack path was reached. Read-only
recover returned ENTRY_ACTIVE with unchanged journal; rollback then reached its
post-gate public smoke. Second lost-schema-ack cutover and047 consume not started.

Actual failure is **public_auth → rollback_failed**, NOT controller timeout:
upstream returns401, application/json, exact real body
`{"error":"unauthorized","reason":"init_data is empty"}`; Cache-Control missing.
Smoke strictly requires no-store. No claim of OOM, remote process death, changed
auth, or complete rollback/release verification.

Times UTC: job start20:34:26, work20:34:48.774004, failure21:08:46.632627,
cleanup21:08:46.761420, four pidfd-bound descendant exit proofs21:08:54.787832,
controller exit21:08:55.390919, job complete21:09:01. Sandbox reconciliation
returned without cleanup exception; no new post-job daemon probe. Historical
db6a UNKNOWN remains separate. Current failure stayed below40/35.

## Ordinary fixture correction (same allowed scope)

[Accepted design§6](../release-design.md) requires401 JSON/no-store;
[deployment guide](../deployment.md#обновление-webapp) already defines
`map $uri $ww_webapp_cache_control` with API no-store and `add_header ... always`.
Product auth intentionally returns the same401 JSON; Nginx projects cache policy.
OwnedSandbox._proxy had omitted that documented map/header, creating the mismatch.

The corrected freshly-owned fixture adds the SAME documented fixed map and
public-upstream Cache-Control header `always`. No product auth/HMAC/CORS/admission/
normal host Nginx/Target/Compose or smoke predicate change. Nginx still proxies
only fixed internal bot:8080, with same gate/private404/networks/loopback bindings.
No extra HTTP requests or replay, same16-request/byte/deadline limits. Existing
native is the real RED before fixture correction; runtime GREEN is still pending.

Ordinary real-loopback smoke has an independent valid401 JSON/no-store control
and identical401 JSON without ONLY that header; latter must fail without open
proof. Removing ONLY existing no-store predicate causes DID NOT RAISE; source
restored, own pyc cleared. Smoke/topology/resource56 passed locally. This preserves
the required guard rather than accepting the incomplete response.

## Precise separate decision

Recommend approving ONLY **Release contract hard50 min / work_budget default45
min**, in the same two existing places:

- `.github/workflows/ci.yml`: release-contract timeout-minutes40→50;
- `scripts/ci_release.py`: work_budget default35×60→45×60.

Reason: actual work to the first rollback smoke was **2037.858623 s =33m57.86s**,
leaving only **62.141377 s** from the35 min work window. The unchanged mandatory
second lost-schema-ack scenario/recovery/048 reset/role restart/full smoke/047
consume still has to run. The already measured bootstrap groups alone total
158.589 s; that is an observed comparison, NOT a proven lower bound/SLA for future
cycles. Current job did NOT hit35 min and this request is NOT a claimed fix for
the no-store failure. It asks for enough bounded CI window to run the full accepted
matrix after the independent fixture fix, without dropping any scenario.

No other job or operation deadline/resource/pin/runner routing/permissions/
concurrency/pool/daemon/provisioner change. Work45 still includes all bootstrap,
download/build/test work;50−45=5 min NOMINAL reserve, reduced by setup/controller
startup. Record actual setup/work/signal/cleanup/exit before hard limit. No new
deadline architecture/cache/prewarm/parallelism/registry/artifact trust shortcut.

Until explicit architect decision in Issue/task, keep40/35 unchanged and do not
claim full native success. Independent fixture/guard fixes, ordinary frozen tests,
backend/WebApp/links/hooks can continue. Same task claimed/PR draft; no ready/
submit/validated SHA/done/merge/deploy/production/next task. If the recommendation
is declined, architect can direct the fixed full matrix under the original window;
no alternate window or reduced proof will be selected silently.

## Published reviewable source checkpoint

A(code) `ac8ac863d2edf6d0864b8c09bf1e2067e273c696` contains the owned-Nginx fixture
projection correction, independent real-HTTP negative/positive control and this
proposal. Immediate B(docs/evidence) keeps that source. Local3.12 smoke/topology/
resources56 passed3.15s;3.11 same56 passed4.05s. Mypy201/all-files hooks/
handoff146/diff passed. Existing no-store guard removal mutation FAILED with
DID NOT RAISE; source restored. No changes in ci.yml/ci_release.py:40/35 remain.
Exact-current CI is pending; normal components may run, next heavy matrix/window
decision remains explicit. Prior native failure is not verification of the fix.

## Approval applied (2026-12-12)

After explicit7635486694/main0477c11, operational diff is ONLY release-contract
hard50 and work_budget default45min; corresponding docs/comments updated. No
per-operation/resource/cleanup/runner changes. Existing0.03s actual timer/signal/
cancel/cleanup controls passed with smoke/topology/resources66tests on3.12,
tool-bootstrap/smoke14tests on3.11. All-files hooks/validate146/diff green. Same
claim/draft, full revised-pair native/code/final CI remains pending. Earlier
"requested/not applied" text above describes2f6d question checkpoint only.
