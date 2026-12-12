# TASK-0114 phase2 implementation — working evidence

Same claim8610726/branch/PR114; phase1 report preserved. Ordinary merge of
approval main0646fa8 completed, claimed/PR/session metadata preserved and board
regenerated. ADR049/design accepted-design with binding refinements from
[review](https://github.com/nmetluk/whois-watcher/pull/114#pullrequestreview-6292222115).
Implementation is not accepted. No production/bootstrap/adoption/deploy performed.

Local Docker context was checked before daemon access: Desktop unix socket,
not a remote host. Daemon unavailable; it was not started (could restart unrelated
containers). Native OCI/Compose/Nginx contracts use the explicitly allowed bounded
CI job with existing runner routing/read-only permissions/timeout policy. Its
resources have unique owner labels/temp paths, no privileged mode/prune/publish/
deploy credentials. New native tests opt in only in this dedicated job, never
skip a missing capability there. Ordinary existing backend tests stay unchanged.

Independent stdlib typed contract/control/state and repository-owned managed
runtime work continues. Any actual tool/platform incompatibility is reported in
Issue113 before changing tools or protocol; no hidden fallback. Low-space testing
uses controlled capacity providers, not shared disk exhaustion.

## Q114-01: actual tool capability

## Q114-01 — missing native OCI builder capability (phase2)

Actual owned native gate at code510139ed58232a2653826127be9b0123ba4596bb:
[Release contract job149712145200](https://github.com/nmetluk/whois-watcher/actions/runs/48704508202/job/149712145200) failed before build/resource creation:
`docker buildx version` → exit1, `docker: unknown command: docker buildx`.
This matches tracked provision_ci_runner.py installing Docker binaries without a Buildx plugin. No capability fallback/skip/privileged builder or runner mutation performed.

Recommend a narrowly scoped **job-local Buildx CLI plugin bootstrap**, using the existing daemon/`docker` driver only. Current primary upstream metadata: [Buildx v0.39.1](https://github.com/docker/buildx/releases/tag/v0.39.1), stable/non-prerelease, linux-amd64 asset digest `sha256:903090816da68f8bc1a2ff5346dd163a5adacfce4548d003c75df42cd47a9bf4` from GitHub release API. Download exact asset, verify checksum, stage in job-private DOCKER_CONFIG/cli-plugins; inherit existing Docker endpoint, no HOME/sudo/permanent runner/provisioner/daemon changes or credentials. Existing VDS/fork routing/permissions/timeouts unchanged. No docker-container driver/privileged mode, no containerd/engine setting changes. If OCI exporter/import then rejects the existing driver, stop and return precise new evidence; no Docker-archive/tag-only downgrade.

**Approve this specific CI-only tool bootstrap?** No new tool installed before written decision. Stdlib typed records/bundle/state and narrow managed runtime work continue independently. Local Desktop daemon is unavailable and was not started to avoid unrelated container lifecycle. Current native failure is not called green or protocol verification. Production/deploy/other tasks remain untouched.

## Q114-02 proposal

## Q114-02 — complete OCI build/import tooling proposal (not launched)

Q114-01 approval integrated by normal main merge. Actual readonly prerequisite [job149721304701/run48707164227](https://github.com/nmetluk/whois-watcher/actions/runs/48707164227/job/149721304701), source64dfbac:
- existing RootlessKit **3.3.0**, binary SHA256 `9a7693963bf3f3e8b77a6077ede843f7b6d77a5cad2d6cf35da116731d440aeb` (root-owned provisioned path/AppArmor allowance retained);
- slirp4netns/newuidmap/newgidmap present; gvproxy/vpnkit absent;
- existing daemon rootless, containerd snapshotter already enabled; no change requested to either;
- existing `docker compose version --short` fails125, stderr `unknown flag: --short`. Q1 bootstrap correctly stops rather than installing Compose. Additional readonly plugin/slirp version+hash logging is prepared; no new tool executed.

[Docker OCI exporter contract](https://docs.docker.com/build/exporters/oci-docker/) excludes ordinary docker driver. [Remote Unix driver](https://docs.docker.com/build/builders/drivers/remote/) and [BuildKit rootless protocol](https://github.com/moby/buildkit/blob/v0.35.2/docs/rootless.md) support a separate rootless daemon. Recommend ONE complete CI-only variant:

1. Keep Q1 Buildx0.39.1/checksum and original Docker endpoint/daemon unchanged. Add **job-private Compose v5.8.1** only after this explicit approval when existing Compose is unusable, never global. Primary [stable release](https://github.com/docker/compose/releases/tag/v5.8.1), linux-x86_64 asset33692701bytes, SHA256 `cf2713394ca63900da5d00e0be12045634cea93a504e1ab2f2ae24eed7f2d359`; bounded64MiB/120s, hash before chmod/execute. If existing Compose works, preserve it as approved by Q1; do not shadow it silently.
2. Add job-temp **BuildKit v0.35.2** selected binaries only (buildkitd/buildctl/buildkit-runc), no system install. Primary [stable release](https://github.com/moby/buildkit/releases/tag/v0.35.2), linux-amd64 tar94665900bytes, SHA256 `4c4f173e211d644cc02b04f6af5701d570888edcc28509e2b2835fa1cff49b67`; bounded128MiB/120s and safe named regular-member extraction after hash. No qemu/CNI/other helpers installed.
3. Launch that daemon as the existing unprivileged job user through the **existing protected RootlessKit3.3.0 + existing slirp4netns**, whose path/version/hash/ownership will be checked and recorded before start and unchanged afterwards. Use private state/socket/home/runtime dirs, isolated user/mount/PID/network namespaces, slirp networking with host-loopback disabled and copy-up/etc/run. Reuse existing UID/GID-map helpers/subordinate mappings/AppArmor allowance for the existing root-owned launcher. No replacement RootlessKit, sudo, sysctl/AppArmor/systemd/provisioner/daemon changes. Missing/unsupported prerequisites on VDS or hosted fork fail closed, no implicit install/rerouting.
4. buildkitd: private Unix socket only (parent0700), own root/state; native snapshotter; OCI worker with normal process sandbox, explicit pinned buildkit-runc; containerd worker disabled. No --privileged, docker-container driver, security-opt unconfined, no-process-sandbox, host network/PID namespace, Docker socket/HOME/auth mounts, insecure entitlements or registry credentials. RootlessKit parent uses isolated slirp network; the worker's host-network mode refers only to that private namespace. Child environment is allowlisted, not inherited GH/SSH/Docker credentials.
5. Buildx **remote** driver points to that protected Unix socket in private DOCKER_CONFIG, explicit per-build --builder. Never select/change the user's global builder. OCI export to private file → validate full OCI/config/archive identity → docker load into the unchanged existing daemon → actual Compose/no-deps/no-build/pull-never/Nginx/PG/Redis tests. Import support is still to be proved by the real positive native control, not inferred from containerd metadata. No registry/publish or Docker-archive/tag-only alternative.
6. Existing runner routing/permissions/timeouts/resources stay identical. New BuildKit descendants inherit job process limits (VDS2CPU/6GiB/2048tasks); no background service/unit. Budget own temp/cache/one bounded build, no shared-disk exhaustion. PID/start ownership and private namespace tracked; cleanup on success/failure/cancellation terminates only this process group/PID namespace, waits for exit, removes only its private builder registration/socket/state and label-owned test resources. Never global prune, Docker stop of unrelated containers, Desktop startup or permanent cache/tool change.

**Approve this CI-only remote rootless builder + explicitly pinned missing Compose bootstrap, subject to the stated existing-prerequisite guards?** No new builder/driver/Compose installed/launched before written approval. Known default-driver OCI limitation is stopped before heavy build; no skip/xfail or weaker protocol. Native gate remains unresolved. Independent stdlib contracts/receipt guards already34 local passes and runtime strict typing passes196; work continues. Production and unrelated tasks remain untouched.


## Q114-02 approval and first implementation

Architect approval main184e9bd integrated by normal merge. CI-only pinned bootstrap now uses the approved protected RootlessKit, isolated user/mount/PID/net namespaces, native BuildKit OCI sandbox and explicit remote builder. Existing Docker endpoint/daemon remains unchanged. Child allowlist preserves RUNNER_TRACKING_ID and excludes GH/SSH/token variables. Namespace PID1 performs mapped-UID state cleanup; parent uses pidfds for controlled signalling. Hard SIGKILL/power loss cannot guarantee finally; runner orphan tracking is additional containment, not a new runner security boundary.

Local frozen controls: 34 sealed-artifact/receipt and 4 bounded tooling transport/extraction/environment tests pass. No local Docker daemon or production operation was started. Real OCI export/load/Compose proof remains pending the newly published CI head; metadata alone is not claimed as proof.

## Managed readiness increment (implementation in progress)

Own temporary PostgreSQL16 applied the unchanged baseline migrations. Compiled metadata fingerprint captured and verified: sha256:bdc0ec2d64e554dd61eb50458be22f54e1aa58a5f9d1633f2a1eb782621e659f. Two real-PG tests prove exact profile rejection after index/CHECK removal and metadata-only reset committed then read from a new AsyncSession, preserving observations. No new schema or migration. Five managed marker tests and48 existing add/auth/health tests passed (53total); mypy196source files passed. Existing dev startup defaults are unchanged; partial diagnostic config rejects, managed identity validates before lifecycle network calls, marker removal is nonce-owned.

Q2 first retry passed all pinned downloads/prerequisites, then caught an implementation assumption: upstream RootlessKit is namespace PID1 and forks its command. No BuildKit started. Narrow source-backed correction verifies that protected PID1/private namespace and makes the coordinator a descendant subreaper; no host policy/capability changes. Source984b10f then hit the original120s BuildKit download bound before starting the builder. Bounds remain unchanged; safe byte/elapsed evidence added for the next exact-head attempt. Actual native OCI/Compose proof is still pending. No success claim or submit.

## Q114-03 accepted-design amendment and implementation increment

[Canonical proposal/actual metadata](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7609941396) approved in main e66f723, integrated by ordinary merge. Actual ccaec10 job149744431515 demonstrated load0 and ImageInspect.Id/Descriptor.digest equal the direct OCI manifest217428…; config96a0bd… remained separate. Original config-ID assumption was kept red until explicit approval. The approved adapter now has a closed runtimeIdentity in final manifest/plan/receipts, adapter NAME only in payload/build-info/OCI labels. Shared source validator admits one direct platform manifest and independently checks compressed layer hashes and uncompressed diff_ids. Independent daemon readback uses bounded stream framing, complete EOF/padding and successful exit, with concurrent bounded stderr and an absolute deadline including zero-output cases. No second disk archive, tag/retag/registry/classic-store fallback or daemon changes.

Local proof controls:12 new runtime tests (real bounded child processes for positive readback, zero-output deadline, stderr cap, nonzero exit and cancellation; missing/swapped blobs/layers, descriptor/config/platform/source/payload separation). Contract/state/managed/portable controls currently60 passed; tooling5 passed. Own PostgreSQL profile/reset/stdlib-query parity3 passed. Earlier complete working-tree backend run2304passed/1native-only module skip in152.14s predates the latest Q3/recovery edits and is NOT final-head evidence. Mypy197src passed. Full native and final code CI remain pending; task claimed/PR draft, no submit.


## Native normal-process control — in progress

Q3 tiny scratch OCI round-trip passed at956b7c (job149754985530): full sealed blob readback, runtime manifest identity and actual Compose create. This does not establish running roles/readiness. Subsequent c6da223 job149771341612 resolved the official Python base to44cf1793… but timed out after120s during the small normal-process build. Pytest truncated captured stderr; bounded plain build stderr and owned builder log tail are retained next, without increasing the deadline or weakening the OCI sandbox. Full release rehearsal is not yet implemented and no verified shipping receipt/submit is claimed. Historical network reconciliation found no matching residual in the exact original job window; the one-shot invocation is removed. New runs retain their own UUID before tests and clean only exact owned resources.


Actual bounded diagnostic at6e890e4 job149775621964: base layers downloaded in2.4s; native snapshotter extraction finished at102.1s, leaving less than18s of the initial120s tiny-test command bound before COPY. Worker confirms executorOCI/process-modesandbox/snapshotternative. No denied capability or RUN failure was observed; RUN was not reached. Only the tiny build command receives a600s ceiling inside the unchanged20min job; tool downloads stay120s and no sandbox/driver/resource fallback changes. New controlled core regressions: three reset-negative cases fail before fix and pass with live readonly metadata+stopped writers+closed ingress; all29state/portable tests pass, ownPG profile/reset/stdlib-new-session3pass, all95release controls passed before the latest4controls, mypy197pass. Full native/implementation verification remains pending.


## Journal/control implementation checkpoint (not complete)

Portable closed requests now carry explicit manual/maintenance/reviewed acknowledgements; fixed SSH agent checks control hash/source and pre-existing managed state. Journal preserves per-run operation identity before exec, backup renewal retains original snapshot, PID/start and container checks block live-child takeover, and observation timeout leaves mutation outcome unknown. Native stage/import attests the exact original OCI and records proof; future shipping gates still require separately merged app/control sources and exact verification receipt. Freshness reset confirmation now also reads current repository metadata with stopped writers/closed ingress; stored success alone is insufficient. Real own-PG test covers commit/new-session changes; no schema changes. Added bounded Linux barrier/unknown-outcome controls will run in the native job.

This checkpoint deliberately remains draft/claimed: verify-artifact sandbox/full native role/schema/Nginx/047/048/recovery rehearsal and final operator docs are not complete. No shipping verification receipt has been issued, no submit/status transition, no production bootstrap/adoption/deploy. Local29state/portable tests,19runtime controls,3PG profile/reset/operational tests and strict mypy197 pass. Earlier95-control group predates the latest live-child cases. No Windows/mobile/native-role readiness claim.


## Actual Q3 normal-process/native checkpoint

[Native job149778395158](https://github.com/nmetluk/whois-watcher/actions/runs/48724394802/job/149778395158) on4e2674738bf91e9c55f35196f530271cba7b1cf7:4passed/212.42s including real normal OCI RUN, original archive export/load/full readback and Compose-create exact identity, plus three Linux child controls. Actual engine29.10.1/API1.57/min1.40/build54cd494/containerd/rootless linux-amd64; runtime manifest7437cd…; full config/layer proof retained separately. This proves Q3's tiny positive, not running-role/full release readiness. [Issue checkpoint](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7611801139).

Full backend CI for that checkpoint failed because one new repository SQL-parity test assumed hostpsql; VDS runner has none. No runner/tool/dependency change: the parity executor now runs exact repository SQL on real PG via existing frozenasyncpg; three own-PG tests pass, actual psql remains required inside the later native PG16 rehearsal. WebApp417 and lint/types/build/icons are green at checkpoint. Local full2339passed/4native opt-in skips/154.12s predates latest edits, not final-head evidence.

Latest ordinary controls:32state/portable/real loopback HTTP pass;2real aiogram offline fixture tests pass;9HTTP/tooling controls pass; mypy197pass. HTTP uses actual/api/webapp paths and preflight-bound private webhook path, absolute5s per-request wall deadline with persisted unknown slot. No product routes/auth changed. CI-only child cleanup additionally records exact ancestry/start/pidfds and proves observed descendants exited, without reused PID signals; its real Linux control is pending nextnativejob. Fresh sandbox allocation/owned offline role fixtures are in progress and do not accept arbitrary target aliases. No complete verification receipt, submit or production claim.


## Green checkpoint57ae56d; full rehearsal still pending

Exact57ae56d420b8e89c7b355ae859eaab73dd3e511b [CI48726566012](https://github.com/nmetluk/whois-watcher/actions/runs/48726566012): all jobs success. Backend2342passed/5native-only skips/438.00s, WebApp417passed plus lint/types/build/icons, native5passed/205.21s. Real pidfd descendant control passed; builder cleanup reported3pidfd-bound processes exited. Handoff/icon checks exact SHA also success. This is a checkpoint, not final verification of the full protocol.

Next increment adds a closed fresh-sandbox allocation journal before effects and outer CI guardian for controlled pytest cancellation; one own empty-network positive/negative control is added before full app resources. Parent owns private target/test-temp root; no arbitrary existing target aliases, broad prune, new runtime policy or production bootstrap. Core override must match canonical sealed bundle before any child; staged files/directories are fsynced. Shipping source/receipt authorization remains public begin/resume; artifact rehearsal uses separate fresh allocation and shared private mechanics without shipping skip/test flags. Actual full app-role/Nginx/047/048/recovery rehearsal remains pending.


## First real app/profile increment

Exactb801a86 checkpoint [CI48728253651](https://github.com/nmetluk/whois-watcher/actions/runs/48728253651) allsuccess: backend2343passed/6native opt-in skips/433.66s, frontend417 and all normal gates, native6passed/204.78s including actual exact-owner empty-network guardian. That native log reported0tracked descendants: implementation had sampled only the leader thread's children file. [Kernel proc documentation](https://www.kernel.org/doc/html/latest/filesystems/proc.html#proc-pid-task-tid-children-information-about-task-children) identifies that file as per-thread; latest correction scans all threads under the same cap256, and the real control now launches its child from a non-leader thread. Ready builder must expose at least two persistent descendants before tests. Namespace-clean marker/normal exit in the earlier job remains evidence, but zero-FD sampling is not claimed as independent absence proof.

Next native increment is the first actual sealed app image/bootstrap/roles/schema/Nginx test, not yet full cutover/recovery/047/048 verification. It uses exact PR source checkout and the existing Node22 in the dedicated newjob; normal CI merge checkout/routing/permissions/timeout/resourcepolicy stay unchanged. Offline mounted transport fixtures retain real App/ARQ registration and models, spec/autospec Bot/WHOIS boundaries, and no live Telegram/WHOIS/DNS/SSL. Closed final verification now REQUIRES actual role/schema observations, with valid-positive and mismatch controls. Local103release controls and mypy197pass before this final documentation increment; full head CI remains pending. Guardian control is strengthened to a signalled synthetic controller with surviving allocation journal. No verified receipt/ready/submit/deploy claim.


## Full-app hard-limit evidence and bounded diagnostic revision

Exact8d6848f firstfullapp [job149800880393](https://github.com/nmetluk/whois-watcher/actions/runs/48731256968/job/149800880393) was cancelled at20min (06:49:12–07:09:30UTC). Four real Linux child/thread/pidfd controls passed; app/profile did not complete and later tiny/guardian controls did not execute. Backend/frontend succeeded; this is not full green CI. [Issue evidence](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7613175633). Runner logged orphan reaping of uv/Python/RootlessKit/BuildKit/Docker/Buildx, with no normal namespace-clean/target-clean receipt. No absence-of-residual claim; recorded historical PIDs are never signalled later.

No job-timeout/tool/daemon/policy expansion is implemented: job stays20min. It adds a15min internal work deadline independent of download SIGALRM, private process groups with unchangedRUNNER_TRACKING_ID, bounded16MiB build log/64KiB diagnostic tail and phase labels, plus read-only historical metadata inventory tied to source8d/window/toolhash. No deletion/signal/namespace re-entry in that inventory; no claim that another runner's absent local metadata proves cleanup. Controlled guard tests cover deadline/handler restoration and nonmatching-source/window exclusion. A material change requires a precise Issue decision after actual diagnostic evidence.

Independent fixes: common retained-assets/atomic-index publisher reused by legacy/native paths, captured-index-byte hash, file+ancestor-directory fsync; bundle JSON cap/member/type/case checks happen before unbounded metadata reads/hash, with4KiB public-reader positive/negative controls. Existing extra-member rejection now occurs earlier asbundle_members, notfrontend_binding; its assertions remain. Missing asset observation previously reproduced falseVERIFIED recovery (red), now a typed completed HTTP asset proof is required (green), readonly confirm does not spend/replay HTTP slots, tampered observed bytes fail. Known staged bytes can be re-attested without another import; bad daemon proof never selects import fallback. Local control counts and final-head CI remain pending this checkpoint; taskclaimed/PRdraft, no receipt/ready/submit/deploy.


## Controlled diagnostic evidence4ded039 and layout-preserving next increment

[Native job149820786610](https://github.com/nmetluk/whois-watcher/actions/runs/48737310948/job/149820786610) reached the internal15min work deadline and exited normally through controlled cleanup before the unchanged20min hard limit. Four child/thread/pidfd controls passed. Build log shows successful apt/client setup, frozen60runtime packages prepared5.78s/installed1.20s/bytecode14.57s; uvRUN total182.9s includes native snapshot setup. Subsequent smallCOPY instructions each cost108.9/112.4/109.9s, with final scriptsCOPY unfinished. No sandbox/capability/network error observed. Cleanup reports4pidfd-bound descendants exited and valid namespace-clean nonce; no artifact verification result. Historical read-only inventory matched0roots on runner21; failed8d ran on runner22, so this is not evidence that8d's other-host residual state is absent.

Next increment stays on identical pins/driver/normalOCI/native-snapshotter/daemon/20min job/15min work budget: deterministically stage alembic+migrations+src+scripts with identical paths/bytes into one generated runtimeCOPY; move WORKDIR before large layers and combine existing user setup with aptRUN. Runtime-context test compares actual byte/size/path inventories, preserving locked dependencies/UID/layout. No cache persistence, weaker archive/identity guard or privilege change.

Pinned [Compose5.8.1 Ps source](https://github.com/docker/compose/blob/v5.8.1/internal/inspect/ps.go) includes one-off containers whenAll. Real-shaped JSON regression first failedservice_inventory after a completed sealed helper. Fix excludes only retired image-bound sealed helpers from role cardinality; live one-off writers block. Journal pointer failure first lostRun (red); Run+immutableManifest now persist before current pointer (green), explicit later-controller resume succeeds, repeatedUUID fails. Missing server artifact stays explicitHOLD. Fresh-sandbox lost-schema-ack rehearsal mechanics are prepared but not executed/claimed; fullcutover/047/048/rollback remains pending. No ready/submit/production changes.


## Checkpoint71895e9: completed OCI export, first app failure, diagnostic fail-fast

Exact71895e9fb3c39b4a57f8d2e3f4e710d844bef35e CI48740343920: normal backend/frontend gates pass (frontend417 on actualNode22). Initialnativejob149830757413 hit the unchanged120s pinnedBuildKit download limit before builder/test allocation. Repeated job149836284782 completed app OCI export after layout-preserving snapshot reduction: uv254.2s (runtime downloads3m12s, installed1.46s/bytecode15.13s), single runtimeCOPY107.6s, finalCOPY61.8s, export30.9s. App manifest a57b7181fa96bc0de26982a4482aac94be928c2f5fdced0feead2b766706645e/config d47be80053d94c4987fa8f4dd56dfd178499cd6998401236e1548b3bb765ed37. First app/profile test FAILED at08:21:11UTC; later tiny test was interrupted at internal15min before pytest printed its stored failure traceback. This is NOT a passed bootstrap/native gate. Four Linux ownership controls passed; cleanup independently reports4pidfd-bound descendants exited/normal namespace-clean. No receipt/ready/submit.

Next run adds only pytest fail-fast so the first app error is printed before another build consumes the diagnostic window. No timeout/tool/driver/runtime/runner policy expansion. Full paired rehearsal is prepared in source but its CI invocation waits for the initial native baseline error to be resolved; no tests are removed/skipped, and a passing run continues through every native test.

Independent implementation: closed SandboxSpec accepts only previous_bundle, allocates a fresh own target, and returns final Verification only after actual paired schema/static lost-ack recovery, compatible rollback, observations and cleanup. Shared private rehearsal mechanics do not change shipping begin/resume/rollback source gates. Six-row continuity fixture has ready/publishing/awaiting_ack/running intents, stable leases/epochs/nonzero download cursor and four cache snapshots. Real separate local PG16 (baseline migrations, then removed) + ownRedis/ARQ validated committed new-session snapshots,048 metadata-only reset, exactly one offline lookup/SQL receipt and stale delivery exclusion. Native use of this new fixture is pending; no claim of an actual old released writer0 image. Remaining full native matrix is pending.

Terminal ACTIVE/pointer-clear interruption reproduced red manual_recovery_required/current_run; explicit recover/resume now requires live smoke/open evidence and finishes current/lock only, without replay. Older reachable frontend contracts cannot be silently removed from candidate retained inventory. Actual local observer timeout preserves a separate own synthetic target actor, emits UNKNOWN with the known run UUID and does not replay; source cancellation remains cancellation.

Local full backend before the last narrow increments:2363passed/7native-only skips/156.35s with own PG/Redis. Frozen3.11 release controls120passed/6.08s before the last retained/observer additions; mypy197pass. Frozen npmci/lint0/all417tests/tsc/build/icon checks pass locally (localNode26 is not CI22 proof). Operator docs/optional diagnostic fields/generated artifact ignores are updated. All final-head code checks remain pending; taskclaimed/PRdraft, production untouched.


## Q114-04 open: bounded full-matrix CI window

[Precise question](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7614753411) sent to architect: only new Release contract job hard40min/controlled35min proposed, other jobs/routing/resources/pins/deadlines/caps unchanged. Actual71895e9 app path took12m54s and FAILED before later tiny test consumed15min diagnostic window. Timeout is not proposed as a fix for that unknown defect; fail-fast1e77539 runs independently under unchanged20/15 to expose it. New values are NOT implemented pending explicit decision. Two real source bundles/owned manual backup/rollback/recovery/047+048 matrix remains pending. No shipping skip/xfail/mock/privilege/cache persistence/prod fallback.

Additional independent controls: exact old index+closed gate+live new role tuple can classify not-switched static readonly; unknown bytes/mixed roles remain HOLD. Only explicit resume repeats that not-switched static action, no blind import/migration. Stored release directory is now bound to its manifest ID. Append-only retained contracts include prior staged/rolled-back bundles, not merely Current; unknown/corrupt historical manifests fail closed, no historical archive rehash or implicit GC. Local genuine sealed fixture bundles cover valid metadata and directory/retained-contract mismatch. Full current-SHA CI pending.


## Diagnostic1e77539 cause and Q114-04/C1 decision

[Fail-fast149845169606](https://github.com/nmetluk/whois-watcher/actions/runs/48744664774/job/149845169606) on1e77539:1failed/4passed/782.02s. Exact first cause is contract_evidence: test supplied non-URL, strict nested reader correctly rejected after completed OCI export, BEFORE target allocation/bootstrap. Fixed fixture uses immutable real App.portfolio-contract source URL; same evidence validator now runs before any export/tool/network command, and nested Payload.read before image build. Ordinary regression reproduced external command before validation (red), then controlled early rejection (green); reader is unchanged in strictness. [Issue diagnostic](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7615021236).

[Q114-04 approved](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7615005764), canonicalmainfa4716536e79f3c862a8628f5c6bb0c40d8b7f16: only Release contract hard40/work35. The5min difference is NOMINAL reserve: job setup precedes work controller, so actual reserve must be measured from setup/work/signal/cleanup/exit timestamps, not promised as a minimum. No new deadline architecture or other operation/download/pin/resource/job changes. Full paired test remains pending; timeout is not native acceptance or the fixture fix.

Mandatory [C1 review](https://github.com/nmetluk/whois-watcher/pull/114#pullrequestreview-6295570289): old unused historical repair fallback guessed a network from Compose5.8.1/name/time/cardinality. Pure autospec regression reproduces both unknown/foreign matching networks reaching removal helper (red). Historical entry now performs NO discovery or mutation and explicitly reports UNKNOWN/retained; obsolete positive heuristic test is replaced. Current exact-known allocation cleanup preserved: missing record→no command, actual private Allocation→only its empty network ID removed, foreign ownership→no rm. All10 tool/cleanup controls green. Mutation restored old1e77539 heuristic locally and both sensitive negatives failed on removal dispatch; safe source restored and10controls green again. No live Docker resource was touched by these doubles, no historical repair/probe/removal is authorized.

Manual dump source binding independently tightened: actual pg_dump helper emits DB cluster/name/head from its OWN configured DSN after checking before/after identity, while Native requires equality with actual target repository metadata and a repeated target read. It does not infer dump source from target hostname alone. Failure/cancellation/source change emits no success source receipt. Real own temporary PG16 baseline DB→custom dump(rc0/nonempty)→TOC→emitted source identity equals repository metadata passed; private dump and DB removed. This is not a full restore proof. Unit source mismatch/version/duplicate/failure/cancellation controls and mypy197pass; no schema/handler/API change.


## Approved40/35 paired run queued next

Ordinary merge4ad385b integrated canonicalfa47165 after preserving fixes7434660. Task remainsclaimed/ownercodex/session+PR114 preserved, INDEX regeneratedCLI/validate146pass. C1 safe historical behavior and red/green/mutation proof are committed7434660. Only approved release-contract hard40/work35 values are applied next; existing signal/timer/namespace/pidfd/outer guardian architecture is unchanged. Lifecycle timestamps are emitted for actual work enter/deadline signal/cleanup enter/work exit, and GitHub job/step times supply setup/hard-bound context. Nominal reserve is not claimed as actual minimum.

Next native invocation now builds two genuine Git source bundles (parent/current) and calls the real fresh verifier, with static lost-ack→explicit compatible rollback, schema lost-ack→readonly recover→explicit resume, committed047/048 continuity and post-restart ARQ SQL receipt before final evidence. Parent source already contains the new dump identity diagnostic contract; both are unreleased candidate protocol1 builds, not a claim that older premechanism artifacts are supported. Full native matrix/receipt remains pending, no ready/submit/acceptance.


## First40/35 invocation: transport fail before allocation; next fixture increment

Exact1e3db5a465b51efab3ad228608c4f6bbe0232468 CI48748624965 native149858492841 stopped at unchanged120s pinnedBuildKit download. Jobstart08:51:52UTC; workstart08:52:10.371; workexit08:54:17.734; stepfailed08:54:17.809, jobcompleted08:54:18. No builder/test/target allocation or paired proof. Actual nominal-reserve loss from setup is visible; no claim of actual minimum5min. Download bound/pins remain unchanged, no fallback/cache persistence.

Next own synthetic environment explicitly disables RIR2LOCALDB/DNS/WebApp health probes in addition to WHOIS proxy; original-domain subscription flags stay false and all fixture caches/intents are future-due. Controlled Bot/WHOIS boundaries remain real-model/spec/autospec; no wall-clock cron accident should initiate an external check. Production policy/settings defaults unchanged.

Fresh empty own PG bootstrap is strengthened with existing baseline Alembic old→new→old→new helpers, each named under a durably registered own UUID/child barrier. Lost forward-operation reply is reconciled by the SAME migration observer as shipping using actual helper exit/image/run labels and current PG head/profile; no fake Plan/backup/healthy Current is constructed and no shipping downgrade operation is added. Real PG metadata integration controls pass: current head/catalog without named child is insufficient; live/nonzero helper, altered real head/index and config-vs-runtime-image mismatch reject, readonly journal remains unchanged. Named-container roundtrip itself is pending native CI.

Current local full backend2381pass/7native-only skips/157.61s (before this final narrow observer fixture increment); four real-PG release metadata tests pass/0.71s, source strict mypy197pass. Final paired/full code CI and receipts still pending; taskclaimed/PRdraft, no submit/acceptance/production.


## Remaining readonly recovery/readiness controls while native gate runs

Valid typed marker/manifest +bound Redis/ORM autospec controls reproduce private-probe shared-key false-ready (red): generic arq health key with liveTTL passed the private probe, although Native controller already rejected it. Probe now requires exact release/role/nonce key (bot hasNone). Positive/schema/PG-down/Redis-down/stale/shared cases pass, including pool/engine cleanup; no public route/auth/cron/normal-dev behavior changes.

Known reset commit with lost controller receipt reproducedFalse despite exact rc0 helper, complete durable stdout and live cleared SQL. Typed ProbeMetadata binds DB cluster/name/head/profile; readonly recovery may use that exact completed helper/stdout when receipt is absent, rechecks fenced stopped writers/live SQL, and never rewrites receipt/replays reset. Running/nonzero/wrong-image/malformed-present evidence still rejects; present malformed receipt never falls through to another source. Unused private verify=False path removed after caller inventory. Actual ambiguity/nonzero/missing evidence remains HOLD; this is not an optimistic commit guess.

Portable controls cover actual framed observer timeout/no replay with a surviving own target actor, strict SSH argv/loopback Linux paths, explicit node/npm-cli.js argv under Windows-style packaging/spaces/metacharacters (no cmd/shell) and OCI CSV destination round-trip including a Windows path. These ordinary controls do not claim a native Windows or mobile/Telegram run. Compiler remains explicitly current profile/head; no real released writer0 artifact or future-schema compatibility is asserted. Final whole-code checks pending this increment.


## Actual paired build537160f, bootstrap refusal and private fixture correction

Exact537160fdc5b51910cce3d9c03ef7c1a3d97ef97a [native149865917617](https://github.com/nmetluk/whois-watcher/actions/runs/48750846095/job/149865917617): two real sealed app bundles/source SHAs built and validated; previous bundle load/readback succeeded, own PG/Redis/Nginx allocation reached bootstrap. Refusal before migration/readiness: Nginx8088/tcp binding wasNone, profile len(None) raisedTypeError. Root cause of stopped/missing listener is not claimed without its startup log. Four Linux ownership controls passed,1failed/4passed/1125.97s; no artifact verification receipt. SourceCIDockerdata cleanup and4pidfd exits/normal namespace-clean completed. Workstart09:06:34.721, cleanupstart09:25:38.385, workexit09:25:46.889UTC, well before job40min hard limit; no work deadline signal.

Private fixture now uses the already supported loopback HTTP variant on a SECOND random127.0.0.1 binding, not a long host Unix socket under a runner temp path. Its private server serves static only; no API/webhook/header/query bypass or public listener. Production Nginx/target contract unchanged. Profile first requires exact previously captured own container ID+Running before reading port bindings, emits only whitelisted state/two-port diagnostics and bounded own startup logs on failure; wrong/missing binding remains controlled refusal. No fallback to a different engine/network/privilege mode. Pure long-path/source-config/Target validation control passes; actual native retry remains required.

## Actual e48 ingress boundary and Q114-05

Exacte48d91d0be1a2431e9771908f49df9bf93dc92f3 [native149880931641](https://github.com/nmetluk/whois-watcher/actions/runs/48755256005/job/149880931641):1failed/4passed/765.55s. Both genuine app builds/validation and previous load/readback passed. Exact captured own Nginx isRunning=true but both8088/8089tcp inspected host bindings areNull. Controlledsandbox_loopback refuses BEFORE migration/readiness/cutover; no verification receipt. Prior Unix-path/stopped-container hypothesis is NOT asserted as cause. Current internal-only network matches the behavior reported in upstream Moby53256; this is supporting evidence, not an isolated causal proof on our runner.

[Q114-05](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7616561883) asks approval before CI network-mode departure: one own noninternal ingress bridge for Nginx ONLY, backend/data remain internal, two random127loopback listeners, exact persisted network IDs/UUID/empty ownership checks and early tiny real capability proof before heavy builds. C1 historical heuristic remains disabled; unknown/foreign evidence retained. Not implemented/launched pending explicit decision. Independent work continues, sameclaimed/draft; no submit/acceptance/production.

Exacthead ordinary CI2391backend/7dedicated-native skips and417frontend green. Full frozen local3.11 backend2391pass/7native skips143.13s; fresh signed strict-warnings first-request processes3.11/3.12 each2pass. Mypy197src passed. Native lifecycle: job09:33:53UTC/work09:34:15.247/cleanup09:47:18.890/exit09:47:26.898/jobcomplete09:47:32; no deadline signal,4pidfd exits and normal namespace cleanup. Nominal reserve not claimed as actual minimum.

## Q114-05 approved implementation increment

Ordinary merge integratedmainb26319e69b4600f704c47538340ab908451c3640 and its full Q5 guards. Existing claimed metadata/PR114/session retained, INDEX regeneratedCLI. Earlier question checkpoint above is dated history; approval governs this increment. Design/ADR049 narrow accepted-design addendum updated, not implementation acceptance. C1 re-review resolved by architect; historical fallback remains disabled.

Fresh CI-only allocation now persists BOTH typed network creation intents before daemon effects, confirms exact IDs/name/kind/bridge/internal/UUID metadata and writes each confirmation before any attached start. External Compose references use those exact IDs; no implicit network or lookup/adoption after ambiguity. Failed creation reply/cancellation/record write stops before next create/start. Closed legacy/missing record rejects. Cleanup never scans networks: it validates the whole observed known pair before rm, retains/report unknown creation, absent exactID never looks up reused name. Foreign/swapped/type/project/role/membership mismatch rejects. Confirmed Nginx ID is also persisted and bound before cleanup.

Early real static-only Nginx allocation runs before either app build; only Nginx joins ingress+owned, two actual random127loopback bindings and four bounded5s/64KiB HTTP static/404 checks. Actual inspected memberships/ports are checked, not requested HostConfig. It cleans its exact allocation before app builds. Helper tag is resolved ONCE to actual immutable image ID in the rehearsal process and reused by full stage; floating tag is not claimed pinned. Nginx has ordinary bridge egress capability, fixed static/internalbot config only; backend/data remain internal-only with offline settings/doubles. No shipping Target/normal Compose/daemon/host policy change.

Local170 release/real-PG controls pass9.50s. New positive/negative controls cover exact pair/idempotent absence/no lookup, foreign/swapped names/IDs/kind/driver/internal/project/UUID/members, partial/legacy records, creation lost-ack/disk failure/cancel and no further attach, actual null/missing/wildcard/extra ports/data ingress/extra network. Driver-check and loopback-address mutations each make the corresponding negative failDID NOT RAISE after its intact valid positive; mutations restored. Full native/paired verification remains pending; no ready/submit/acceptance/production.

Actualdb6c293/native149904542798 early stage:1failed/4passed/11.88s BEFORE heavy app builds. Exact two-network membership and actual127loopback bindings32870/32871 passed; first static/app/ returned404, expected fixture bytes200. Early positive has NOT passed. Exact allocation cleanup and4pidfd exits normal. Adds only fixed own file metadata and bounded own error-log diagnostics for the next early run; no static cause asserted yet, no extra policy/capability or status weakening. Local3.11 same170controls passed8.30s. Full paired runtime proof pending.

Actual55fd22a/native149907447312 repeats small refusal10.15s before builds and establishes cause: own/container stat shows/www0755, /www/app0700, index0600; Nginx error isstatPermission denied for that exact file. Two actual127bindings32916/32917 and topology passed, no permission/network fallback. Work10:22:47.045909UTC/cleanup10:24:10.613705/exit10:24:11.956117 before hard40;4pidfd exits/normal namespace cleanup.

Meaningful local umask077 regression reproduces shared publisher creating unreadable assets directories (red). It now chmods ONLY newly created public asset directories0755; files retain existing0644 atomic publish/hash/collision behavior, existing operator directories/private ancestors untouched. Own bind roots explicitly chmod755 aftermkdir, early fixtureindex644; no global umask change/private-state chmod/chown. Bootstrap reuses common publisher instead of copytree preserving private source modes. Private allocation parent remains0700. New permissions test and existing71 static/topology/tooling/portable controls green. This fixes identified source/fixture semantics, not an engine/policy expansion. Next early real positive and unchanged full native proof pending.

Actuala9cd6f3/native149910144497: early exact two-network/actual127bindings/static200/private404 stage PASSED and cleaned before builds; both real app bundles built, full target load/Nginx and named baseline up/down/up/lost-ack reconciliation passed. First later refusal is worker+scheduler bootstrapreadiness_timeout120s, with no underlying probe error in current log.1failed/4passed999.59s. Work10:27:49.197484UTC/cleanup10:45:41.635521/exit10:45:49.449417/jobcomplete10:45:54, normal namespace cleanup/4pidfd exits, no deadline signal/verification receipt. Next adds only empty owned synthetic role state/log/marker/original private probe traceback diagnostics at bootstrap failure; shipping probe output/guards/deadlines/policy unchanged. No readiness cause inferred yet.

Samehead backend2412passed/7native skips and ONE new permissions-fixture failure: its existinglive rootmkdir755 is masked0700 by runnerumask077. Publisher intentionally preserves existing operator modes. Fixture now explicitly creates that original public root755, retaining all new-directory assertions; standalone test with outerumask077 passes. Source ownership/mode rules not weakened. Frontend417green; full code CI not green, claimed/draft/no submit. Frozen3.11 current release/static/PG177passed8.42s before this diagnostic-only increment.

## Actual bb418b3 diagnostics and transport-alias correction

bb418b3 ordinary CI2413backend/7dedicated-native skips and417frontend green; first-signed strict fresh processes at this SHA each2pass on3.11/3.12. First native149922963712 stopped before builder/tests at unchanged120s pinnedBuildKit download. After whole workflow completed, ONLY failed native job rerun on same SHA/pins/bounds (attempt2/native149928416517). No tool/driver/resource/deadline expansion.

Actual retry1failed/4passed1183.30s: earlyQ5 positive/cleanup, two genuine builds and baseline migrations completed; bootstrap stillreadiness_timeout. Exact own scheduler exited1: offline_entry triedcreate_autospec on an ALREADY mocked lookup_domain alias, confirmedInvalidSpecError. Worker stillRunning with missingready marker and direct probe timeout; worker root cause not independently claimed closed. No readiness/verification receipt. Work11:01:49.225046UTC/cleanup11:23:34.850048/exit11:23:42.366927/jobcomplete11:23:46;4pidfd exits/normal namespace cleanup/no deadline signal.

Fresh-process ordinary regression forbot/worker/scheduler reproduces sameInvalidSpecError before real entry execution. Resolve task transport alias BEFORE patching either real callable; keep spec/autospec and exact signatures, actualWhoisData/doubles, ARQ/lifecycle/entry behavior intact. Three valid synthetic configs now pass and execute both controlled lookup aliases; unexpected keyword stillTypeError. Restoring old import order locally makes scheduler regression fail exactlyInvalidSpecError, then fixed source restored. No network/probe/policy change; Native must confirm real startup next.

Independent bounded caller counterexample: OwnSandbox_capture counted allps--all rows including retired migration helpers, rejecting valid1regular+2sealedretired withsandbox_container_count (red). Reuse SAME Native.containers scoped sealed-image/retired-oneoff filter (green). Live helper and mismatched image still reject; no broad helper ignore/cap/count relaxation. Actual native had not reached bot capture yet, so this is a source/ordinary regression finding, not a claimed native observation. Local181release/static/realPG controls pass13.51s on3.12. Taskclaimed/PRdraft, full code/native CI pending; no ready/submit/production.


## Q114-06 approved implementation and fresh A/B candidates

Ordinary merge integrated main de3413cb34101856bed5a29d774f06f473d3aadb;
claim8610726/claimed/PR114/session history preserved. Binding decision:
https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7621304313 .
Earlier4f8db94 is docs-only proposal over79f source, not native success.
Actual79f retry149949591950:1failed/4passed1407.45s, earlyQ5 topology/static and
two builds/baseline migrations passed, worker missing marker/scheduler active,
readiness timeout. CPU/OOM causality NOT established. No verified receipt.

Revised same CLI uses stdlib-light entry +relocated async implementation. Owned
private fd flock precedes all heavy imports, checked before/after observation;
unsafe/replaced parent/lock fatal, no chmod/unlink/adoption. Typed closed IPC
separates certified no-work starting/busy, known transient FULL failure and fatal
contradictions/unknown errors. Original positive predicates/helper transactions/
Settings/cancellation unchanged. Minimal asyncpg import-untyped annotation records
missing upstream typing metadata, no global mypy suppression. Runtime diagnostic
extra python-c/core import removed; only bounded own logs/marker/state remain.

Controller keeps shared per-role FULL counters across both frames, reserves before
dispatch, no fourth execution, and caches first samples only for comparison.
One original absolute deadline and shared20renew window include6.1sTTLwait;
metadata/exec/parse clamp remaining time and reject late output. Independent roles
have bounded concurrent observations; same-role health/controller full imports
serialize via fd flock. No role CPU/memory/tool/TTL/cron/resource changes.

Meaningful controls: actual two-process busy/no second full work and exit release;
cancellation closes noninheritable fds; parent/lock replacement before output,
symlink/hardlink/public metadata negatives; partial Settings/noninspect delegation;
known dependency outage vs schema/config/programming/auth fatal, cancellation;
3TOTAL incl startup success/renewal failure/timeouts, no fourth; sampled-role
retention, shared20includingwait,10/30/120clamp, late success, malformed/duplicate/
extra/unknown/status mismatch IPC. Mutation raising cap3→4 admits a fourth full
call and fails both targeted cases; removing final inode binding emits false
positive and fails both replacement cases. Restored source, then removed only
own native/release_probe bytecode cache because same-size immediate restoration
could reuse mutant pyc. New extra IPC tests initially autospecced an already mocked
callable; fixed to captured original real signature before publication and reran.

Fresh A source/test snapshot0cc882a80e20fb5c72cd9a16e52c214a78398b28 contains
revised product code from295a02b plus corrected test fixture. This separate docs
commit B intentionally follows A; unchanged HEAD^/HEAD rehearsal builds BOTH new
probe versions, no mounted replacement source into old image. These unreleased
synthetic candidates are not approved production rollback releases. Full native
matrix/ordinary CI pending; claimed/draft, no ready/submit/acceptance/deploy.

Final restored release/static/own-PG scope222passed14.79s on frozen3.12 and
222passed13.29s on frozen3.11. Ruff all src/scripts/tests, Black392files, strict
mypy198src, all-files hooks and handoff validate146 passed. These ordinary tests
are not substitute for actual OCI/Compose/Nginx/native paired verification.

## Actual revised-probe native1f4f3cb and bounded failure accounting

[Native150006242049](https://github.com/nmetluk/whois-watcher/actions/runs/48791716614/job/150006242049)
completed1failed/4passed1241.66s. Genuine previous0cc882a/current1f4f3cb both contain
revised Q6 probe. EarlyQ5 topology/two actual127bindings/static/private404/cleanup,
both genuine builds/full identity load/readback and named baseline migrations
passed. Bootstrap refuses withreadiness_attempts, attempts worker3/scheduler3,
first frame no completed observations. Both own containers Running/ExitCode0,
logs empty andready.json absent at bounded post-failure marker reads. Existing
traceback does NOT identify whether each charged dispatch timed out or returned
managed_probe; this is not evidence that a full dependency inspection completed.
No fourth normal inspect/direct-core/heavy diagnostic occurred. CPU/OOM or any
root cause still NOT proven. No verified receipt/acceptance/submit.

LifecycleUTC: job13:25:13/work13:25:29.608986/cleanup13:47:34.673069/
controllerexit13:47:42.819618/jobcomplete13:47:48, normal owned namespace/builder
cleanup before40min hard limit, no deadline signal. Nominal reserve not claimed
as actual minimum. Ordinary exact-head CI2464backend/7dedicated-native skips
489.87s/417frontend/strictmypy198src green; Handoff/VDS smoke green. Full local
frozen3.12 backend2464passed164.86s and3.11 same2464passed144.73s; fresh signed
strict-warnings first-request processes each2pass. Relative Markdown file targets98
exist; anchors not separately claimed.

Scoped diagnostic-only source snapshota85f18d6c864209510f23d4bfc3cdc5e845fa9d9
retains controlled outcome COUNTS in failure exception notes (no payload/env/key/
SQL), so timeout vs certified starting/busy vs managed failure are distinguishable.
No extra observation/dispatch, counter reset/refund, health policy or deadline
change. Own synthetic failure diagnostics add only bounded Docker top fixed
non-argv columns, no-stream CPU/memory/PIDs and cgroup counters; exact recorded
ID/UUID/project validation precedes them, max10s each. No Python/import/normal
inspect fallback. Foreign entry yields no diagnostic commands. These counters
are observations, not advance proof of CPU/OOM causality. New tests assert exact
3calls/controlled notes, no extra full probe and no foreign diagnostic actions.

Release/static/own-PG scope225passed14.69s on3.12 and225passed14.40s on3.11;
all-files hooks/strictmypy198 pass. This following docs snapshot preserves genuine
HEAD^/HEAD sources with revised probe for the next native rehearsal. Task remains
claimed/PRdraft; complete code CI/native matrix pending. No new resource/tool/
runner/daemon/production permission requested or exercised.

## Early6df tool timeout and routine pre-gate import refinement

[Native150022272350](https://github.com/nmetluk/whois-watcher/actions/runs/48796308786/job/150022272350)
stopped BEFORE builder/tests: fixed BuildKit download reached unchanged120s
tool_download_deadline. Work13:52:30.358800UTC/exit13:57:02.407129/
jobcomplete13:57:07. This run did not execute the new diagnostic observations;
not a runtime protocol failure or native success. Pins/bounds unchanged.

While ordinary CI completed, independent source review found entry still imported
asyncio and the entire contracts module BEFORE its private gate. Local fresh
import confirms asyncio also loads ssl/_ssl. Meaningful starting AND parent-held
busy child regressions block those imports/contracts/runtime dependencies and
both fail on the original unconditional asyncio import. Move asyncio imports
inside existing full/noninspect delegates; import typed full packet validators
only AFTER owned flock. Starting/busy emit the same exact typed-stage closed
negative fields from constants, not a result cache or unknown fallback. All full
positive/fatal validation/Settings/helper/cancellation/lock guards remain.
This mechanical import refinement is within Q114-06, no new protocol/resource/
timeout/tool decision. It does NOT prove the root cause of1f4 native timeouts.

Source snapshot7c998ac006c58da38ba9519c2abef2eda5cb8226 plus this docs snapshot
ensure BOTH unchanged HEAD^/HEAD candidates contain the deferred imports and
bounded diagnostic instrumentation. A same-SHA retry of6df was superseded by this
source-backed fix before another native launch; no diagnostic result invented.
Full release/static/own-PG scope226passed14.54s3.12 and226passed13.41s3.11;
all-files hooks/Ruff/Black/strictmypy198/handoffvalidate146/diff pass. Next complete
current-head CI/native matrix remains required, claimed/draft/no submit/deploy.

## Actual a440 early Buildx download and real Settings anti-drift control

[Native150028841668](https://github.com/nmetluk/whois-watcher/actions/runs/48798193502/job/150028841668)
stopped BEFORE builder/tests on fixed120s Buildx tool_download_deadline.
Work14:03:48.292325UTC/exit14:05:48.532863, no runtime diagnostic observations.
No pins/download/deadline/resource changes. Full local frozen3.11 at a440:
2468passed/7dedicated-native skips143.60s. This does not replace native proof.

Mandatory anti-drift test refinement before the next retry: partial managed-env
fallback now uses actual Settings loading a temporary synthetic .env (role and
required fake BOT/webhook/DB fields), not a permissive SimpleNamespace schema
stand-in. First actual fixture correctly failed validation for missing required
webhook_base_url/webhook_secret/postgres_password; populated those fixture fields,
without model validation bypass or product change.14entry tests pass1.00s3.12/
1.85s3.11. Ruff/Black/hooks pass. Source/test snapshot
fdd8923676d975daede41bb22af784108edc91a2 and this following docs snapshot BOTH
retain identical deferred-import revised product probe. Future native uses same
HEAD^/HEAD, no old-code mount replacement. Current origin/main fetched and
confirmed ancestor; claim/history remain intact. Source frozen pending actual
native evidence; no new speculative adaptations, ready/submit/acceptance/deploy.


## d362 actual native evidence and Q114-07 scope gate

Actual native150035762607/run48800170408:1failed/4passed1186.55s, original120s
readiness_timeout before first marker. Q6 now returns14 certified starting per
role; final joined locals1charged timeout each, no success. Both roles runnable,
CPU ~25%, memory<175MiB/384MiB, observed throttling/no OOM events; Matplotlib
cache fallback warnings. CPU attribution/sole font cause not established.
EarlyQ5/both revised builds/load/readback/baseline migrations pass;4pidfd exits,
normal owned cleanup. Ordinary exact-head2468backend497.75s/417frontend/mypy198
and local full3.11 same2468/7native skips147.62s green. Native full proof absent.

Actual registration→daily_graph_report→charts eager Matplotlib import confirmed
by bounded isolated source import sentinel, no worker/task/network execution.
[Q114-07 concrete proposal](2026-12-11_task-0114-cold-chart-import-question.md)
requests scope approval before touching charts: lazy initialization in existing
render to_thread, normal/fallback PNG preserved, first-use60s/caps test mandatory.
No product chart patch/probe/resource/timeout change at question checkpoint.
Sameclaimed/draft; no ready/submit/validated SHA/done/deploy. STATE records the
question; dependent implementation/native rerun waits for explicit decision.


## Q114-07 approved implementation/components and fresh pair

[Approval](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7624263653)
and main050ba46f197df8417b9448755304ccc0ca5985a8 ordinary-merged in54de62b.
STATE merge keeps canonical approval above dated question history; existing claim/
owner/session/PR retained, INDEX CLI/validate146 pass. Q7 question is resolved as
scope approval, not implementation acceptance. Q6/protected bounds unchanged.

charts.py now initializes Matplotlib/Agg/pyplot/DateFormatter in existing render
closure, normal+fallback in SAME previous to_thread. Existing plot/data/padding/
days/layout/fonts/DPI/PNG/caption/collector/eligibility preserved. Only handles of
own created figures are closed on success/failure; no global close-all. No new
executor/cache/env/registry/cron/timeout/resource/runtime graph changes.

Meaningful controls: actual fresh WorkerSettings/function+cron identity/no-channel/
no-bot without Matplotlib; first import and explicit Agg before pyplot off event
loop; real decoded normal/empty/partial/fallback PNG, actual4axes/data/padding/days;
foreign figure retained/own figures closed; cancellation while real render thread
blocked propagates before thread finishes and never late-sends. Eager-import
mutation fails precisely at actual registration/no-op sentinel; restored and own
charts bytecode cleared before rerun. No false proof from settings mismatch.

Owned-only oracle runs actual existing ARQ WorkerSettings/function/collector/
renderer and typed Bot.send_photo transport. Same default arq:queue/functions/
cron retained; before consumers/business seed fresh queue must be empty, unique
oldest job and max_burst_jobs1 bound actual existing-job execution. No new shipping
job/queue policy. Controlled send decodes real PNG and rejects small fallback,
wrong caption/chat, missing/duplicate/failed send; task/worker exception observers
prevent ARQ None/complete1 from hiding a failure even after photo reception.
Internal closed ChartProof DTO pins60s/one completed/no failed/one send/normal PNG;
negative synthetic chat uses exact Literal, not relaxation of shared integer/ID
validation. Real captured helper image/labels/run/state/caps/cache-env and exact
job binding are checked, then only its successful stopped acknowledged ID removed.
Registry/child barrier precede create; max16containers/max4runs stay unchanged.
On failure only captured controlled error metadata + bounded own container caps
are read, no extra runtime probe/replay/assumption of thread/remote-child death.

Fresh-own-target setup stages/loads candidate known OCI once before this helper;
no Current/Run STAGED/ACTIVE/Verification claimed. Actual later Native.stage
re-attests known bytes and skips repeat import. Source/backup/shipping gates stay
in canonical apply. Both images still receive actual full identity/readback proof.

Local real ARQ/SQL collector/renderer/controlled send component:1completed/0failed/
1photo,1428x918 decoded PNG61740bytes,524ms. This is NOT a native0.25CPU/cold-font-
cache proof: local host/resources/font cache differ. Native first-use gate remains
mandatory and unrun for this source increment. Existing collector tables checked
on own temporary PG; baseline migrations only, no new schema. Local services
restarted by recorded identities after Q7 approval.

Source code snapshotA b76a2ad41b912e5d3a265366224b29e23b1e4b74 plus following docsB
both contain revised probe+lazy charts+real first-use oracle. Last full release/
PG/chart scope252pass17.70s3.12 before final transport-failure control; final21
chart/oracle controls pass4.74s3.12 and full253pass17.38s3.11. Ruff all src/scripts/
tests, Black395files, mypy198, hooks/handoff/diff pass. Current full native/code CI
pending; no ready/submit/validated SHA/done/deploy/production/next task.

Earlier docs-only db6a CI cancelled: runner log DOES record orphan termination
of uv/python/rootlesskit/exe/docker, but no final own namespace/pidfd exit receipt.
This supports tracking propagation, not a confirmed complete resource cleanup;
post-cancel observation remains UNKNOWN, no confirmed leak or guessed cleanup.
Prior d362 normal4pidfd cleanup proof is separate. This limitation was recorded in
Issue113/PR; full cancellation/ownership guards remain mandatory for acceptance.

## Q7 actual first-use passed; Q114-08 runtime allocation decision requested

Exact cf23709 CI48816038105 attempt3/native150114512474:1failed/4passed1433.38s.
Q7 real cold ARQ first-use PASSED29590ms/60s at actual0.25CPU/384MiB/Pids128,
1completed/0failed/1expectedphoto,decoded normalPNG1428x918/57038bytes. Both genuine
revised-source OCI bundles/load/readback/earlyQ5/baseline migrations completed.
Next failure is previous-A bootstrap worker/scheduler readiness120s:13certified
starting+1charged timeout per role,0success/no renewal. Markers+actual ARQ startup
exist in later bounded diagnostics; no positive probe or complete native proof.
Actual role CPU24.67/24.89%,172.3/169MiB,throttled1287/1289 and1345/1347,OOM0.
Main Python14CPU seconds over121/129wall; cgroup includes health/probe work, not
isolated cause attribution. Normal cleanup4pidfd exits,work16:14:29.547636UTC/
cleanup16:38:40.008363/exit16:38:48.532662. Earlier cancelled-doc UNKNOWN unchanged.

Ordinary current-head2489backend/417frontend +Handoff/3VDS smokes green. Attempt1
Buildx download socket timeout and attempt2 GHCR base digest network timeout were
retried only after complete workflow, unchanged SHA/pins/caps. Attempt3 above is
the actual runtime boundary, no further unchanged heavy retry.

[Q114-08 concrete question](2026-12-11_task-0114-runtime-probe-cpu-question.md)
requests only owned long-lived runtime0.40CPU instead of0.25, keeping every helper
including cold chart at0.25 and all deadlines/global2CPU/other guards. Resource
change is NOT implemented; no source or protocol relaxation. Sameclaimed/draft,
no ready/submit/validated SHA/done/deploy/production/next task. Dependent native
rerun waits for explicit architectural decision, not a local inference of permission.

## Q114-08 approved implementation and controls

[Decision](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7627849802)
main4b57f92 ordinary-merged in69a95f5; canonical approval retained above dated Q8
question history, claimed owner/session/PR retained and INDEX regenerated/validate146.
The approval corrects the earlier aggregate claim:1.90CPU steady, existing backup
overlap2.15 configured CPU. Runner-unit2CPU/6G/2048 unchanged is not proof Docker
containers share a host-wide2CPU hard ceiling. No runtime ancestry evidence claimed.

Fresh own runtime3roles0.40 each; all separately-created helpers explicit0.25 via
closed own-only adapter/config selection bound to persisted allocation+unchanged
compiled config. Same sealed override validation; normal Native shipping helper
composition is unchanged. Actual dispatch paths backup, schema/migration/reset,
baseline and chart all select helper config; lost-ack actors retain bound adapter.
No helper count/concurrency/cgroup/public flag/manifest bypass. Actual observed
runtime/helper caps checked and fixed metadata records phase/running IDs/quotas/
overlap. Exec observations remain in their parent quota, not separate0.25 budgets.

Meaningful controls: actual generated3role0.40 and helper0.25/data-proxy equality;
every closed helper operation and real dispatch entry; unknown/external/unconfirmed/
changed/public/symlink context, tampered helper/sealed override rejection before
child; independent actual metadata valid/negative controls and existing backup
2.15 overlap accounting. Mutations runtime0.40→0.25 and helper0.25→0.40 each fail
the corresponding exact numeric assertion; source restored/own pyc cleared.
Local release/chart scope280pass19.88s3.12 /280pass18.26s3.11 before final binding
strengthening; Ruff/Black396/mypy198/validate146 pass. Full current increment native
and code CI pending. No new product worker/probe/chart/timeout/cache/import change.

Local Mac shared volume has about391MiB free. No large allocations, disk-filling
test, shared cleanup or local Docker startup performed; backup dispatch unit test
uses a controlled positive disk-usage provider, no real dump. Complete PG/Redis/
migration/native proof remains CI-owned; local own PG/Redis stay stopped at this
checkpoint, data retained. This environment limitation does not justify relaxing
the shipping disk-space guard or claiming full local/CI success. Historical db6a
UNKNOWN cleanup remains separate. Claimed/draft, no ready/submit/validated SHA/
done/deploy/production/next task until complete full green CI.

Published code snapshot A `0a3c84b07356ca097023fc0774c120a679675704` contains Q8
closed runtime/helper split, Q6 probe and Q7 lazy charts. Following docs snapshot B
is the genuine HEAD to rehearse against HEAD^; no source mount replacement or
old-image patch. Final67 targeted controls pass2.55s3.12 after binding/metadata
strengthening; all-files hooks/Ruff/Black396/mypy198/validate146/83relative targets/
diff pass. Full current-code CI/native pending; runtime/helper caps and actual
phase overlap must be observed there before any ready/submit claim.

## Q8 actual runtime boundary; Q114-09 decision requested

Current c169f15/native150160878581/CI48833064395 attempt2:
1failed/4passed1354.78s. Actual worker/scheduler400000000 EACH/402653184/Pids128;
baseline/migration/down/roundtrip/chart separate helpers250000000/402653184/Pids128.
Phase/lifetime/post-completion allocation metadata recorded; normal roles absent
during baseline/chart, configured data+proxy+helper0.95CPU. Bot/backup/reset later
paths not reached: source/unit tests are not their native cap proof. Both real OCI
builds/readback/Q5/baseline migrations complete; cold chart again29503ms/60s,
1completed/0failed/1real photo/PNG1428x918/57038bytes at0.25CPU. Full release not green.

Same original120s bootstrap timeout, each role11starting/4busy/3charged timeout/
0positive, no renewal/fourth/direct full diagnostic. Main roles active/ep_poll,
native ARQ health logs and markers present, but not replacement observation.
Actual CPU40.75/40.77%,187.8/196.6MiB,OOM0, throttled1248/1255 and1279/1286;
main14CPU seconds over122/124wall, cgroups50.082/51.266CPU seconds include inspectors.
No isolated sole cause/remote exec death claim. Cleanup4pidfd exits;
work17:22:30.350346UTC/cleanup17:45:34.312703/exit17:45:42.828740.

Ordinary current code2517backend/7native skips575.60s and417frontend,PG/Redis/
migrations/lint/types/build/icons/Handoff/3VDSsmokes all green. Attempt1 Buildx120s
download failure before builder/tests manually retried only after whole workflow.
This second attempt is a real runtime boundary, no unchanged heavy replay follows.

[Q114-09 concrete proposal](2026-12-11_task-0114-resident-inspector-question.md)
requests a role-owned private Unix listener for SAME fresh read-only predicates,
stdlib CLI/unchanged stdout-exit wire, server-authoritative same fd-lock, typed
owned lifecycle and bounded closed instance/peer-verified IPC. Same repository/
Settings/DSN/SQL/session semantics; no healthy cache or further CPU/timeout change.
Requires explicit protocol/lifecycle approval, not a routine inferred import fix.
No resident implementation/prototype/new runnable experiment. Local bounded strict
Manifest read with38actual frontend files5.688ms; no parser/cache change or claim
of equivalent native timing. SameCLAIMED/DRAFT, no submit/validated SHA/done/deploy/
production/next task. Dependent implementation/native rerun stops at this gate;
historical db6a UNKNOWN remains separate. Own local PG/Redis remain stopped.

## Q114-09 approved implementation — component checkpoint

[Architect decision](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7630239268),
canonical main105be504324cb53ffd798ad29bfa0b8b9326a39c integrated by ordinary
merge f15fdd5. Existing claim/branch/draft PR114 preserved; no submit/validated SHA.
Q8 failed native evidence above remains historical evidence, not Q9 verification.

Shipping stdlib codec/client now sends capped closed wire v1 with requestId echo,
absolute Linux monotonic deadline plus remaining budget and explicit EOF. Existing
managed role owns its Unix listener and authoritative SAME flock. Typed aiohttp/
ARQ handles are captured before first await. Server reserves at most2 live slots
before scheduling tasks, verifies kernel/captured-instance/path bindings, and uses
fresh existing FULL body/settings/get_session on borrowed role engine. No per-probe
dispose, extra persistent pool, cached health, parser/SQL or deadline change.
Probe-local Work owns real thread completion events separately from asyncio future
state; lock/slot survives client timeout/death or cancelled join while async/thread
cleanup lives. Startup publication is atomic no-replacement and bound to its exact
captured inode; shutdown quiesces, removes own marker, joins, then exact-unlinks.

Local3.11 narrow component run93passed/7Linux-only skips9.91s, real lifecycle-hook
autospec tests9passed3.15s, prior3.12 release/chart/API run331passed/5Linux-only
skips23.74s before later controls. mypy201source files, Black371files, all-files
hooks and handoff validate146 passed. These local runs do NOT establish Linux
SO_PEERCRED/proc/rename/client-death/PG/Redis behavior or native paired success.
The newly added Linux integration uses actual diagnostic producer/listener/CLI,
real PG committed head/catalog changes, real Redis key/TTL changes, real bot health
handler and original get_session with NEW sessions on the borrowed fixture engine;
it must pass CI before heavy native work. No production/external probe was run.

Three independent temporary mutations FAILED as required, then restored:
requestId echo removal→DID NOT RAISE; slot admission cap removal→third connection
not closed (2s timeout); actual thread-event join removal→acquire() unexpectedly
True while original thread remains live. Each has a valid positive control, not
an unrelated payload mismatch. Mutation files were restored and only their own
module pyc files cleared; mutants are not published. Core tests include marker/
socket replacement with valid identity, request EOF, deadline, overflow, actual
async/thread cleanup, cancelled future versus real thread, owner-stop cancellation,
partial startup/foreign socket and all3 real lifecycle-hook roles.

Next: Linux component/PG/Redis proof, then both genuine revised A(code)/B(docs)
snapshots with image-owned listener and the unchanged complete native matrix.
Until actual results exist, full Q9/native/code/final CI is pending; CLAIMED/DRAFT.
No additional resources/tools/health/policy/locks/schema/jobs were changed.
Historical db6a UNKNOWN is still UNKNOWN; normal cleanup of another run cannot
close it. Own local PG/Redis remain stopped; Mac kernel doubles are labelled only
local unit boundaries. No production/mobile/Windows/Telegram-network claim.

Final local checkpoint before publishing Q9 source:3.12 release/chart/transport/
auth/settings/API514passed/7Linux-only skips38.84s; fresh-process first signed
strict-warnings2passed on3.11(1.50s) and3.12(1.47s). Source Black/Ruff/mypy,
all-files hooks, handoff146 and diff checks green. Linux-only real producer/IPC/
PG/Redis tests have NOT run locally and remain pending before heavy native.

Revised genuine candidate A(code)=c3a477790ddafe6767b794a1c3936f3739e2218f.
Its immediate B(docs/evidence) parent relationship preserves this exact resident
implementation in both sources. These are synthetic release candidates, not an
old production rollback proof. Initial automatic CI will be cancelled before the
native controller; existing backend job is rerun first for Linux component/PG/
Redis proof, then remaining full gates. Cancellation is not a green result.

### Q9 full aiohttp shutdown-chain correction

Source inspection of frozen aiogram setup_application/SimpleRequestHandler showed
they register shutdown before the application's late callback. Strengthening the
real-hook regression to invoke ALL registered shutdown callbacks reproduced RED:
events=['bot'] before managed join, while prior test invoked only the late callback.
The managed join is now registered before both aiogram callbacks, with the same
typed handle captured before awaits. UNKNOWN stops later Bot/FSM/resource disposal;
unmanaged callback order is unchanged. No new transport/runtime/protocol gate.
Green: all9 bot/both-ARQ lifecycle cases plus transport/auth26passed4.93s;
Ruff/Black/mypy201 pass. The original source candidate/CI above remains a dated
component checkpoint, not final candidate or native verification of this change.

Linux component checkpoint B6f07b784f4b34f9591dfbb778779a6f076fd4a98:
[backend job150227723845](https://github.com/nmetluk/whois-watcher/actions/runs/48854069919/job/150227723845)
SUCCESS2591passed/7dedicated-native skips556.97s. All3 actual shipping producer/
listener/CLI/PG/Redis roles passed; committed head/index differences and Redis
missing/invalid/valid TTL are freshly visible, borrowed pool usable after shutdown.
Real Linux kernel peer/stdlib-only fresh CLI/client death/authoritative fd/thread/
slot/path/cancellation/partial-startup controls all passed, not Mac doubles. This
checkpoint preceded the full-shutdown-chain correction; its old hook test was
weaker, as documented above. Full native and WebApp were NOT run at this head;
whole workflow conclusion remains cancelled, not a fully green code gate.

New genuine candidate A(code)=653ca4a8975af95110f05ebe2967ad5690082bbd contains
the complete callback-chain correction. Its immediate B(docs/evidence) will retain
the same source. Local3.11 updated lifecycle/transport11passed4.15s and fresh first
signed strict2passed1.25s; all-files hooks/validate146/diff pass. Repeat Linux backend
for this revised pair before heavy native; do not mislabel prior checkpoint as
verification of a later source tree. Historical db6a UNKNOWN remains separate.

### Q9 lifetime SAME-lock inode binding correction

The mandatory live path-swap control exposed a concrete remaining gap: while
first FULL is alive, rename .probe.lock and create another owned regular0600 file
at the same name; second request starts another FULL on the replacement inode
(observer.await_count2 instead of1). The old per-request fd checks eventually
retain UNKNOWN but did not prevent that second admission. Ordinary local isolated
shipping listener/real-flock/autospec observer repro; no runtime/production probe.

Role owner now pins an UNLOCKED FD of the SAME .probe.lock before serving. Every
admission/positive owner check includes its parent/metadata/inode binding. FULL
still independently opens/acquires its authoritative fd and owns it through actual
cleanup; no second lock/file/flock, FD transfer, pool, CPU, timeout or protocol
change. A replaced inode fails before any second FULL can start. Test restores
only its own exact original entry for a valid positive/cleanup control.

RED before fix: await_count2 vs1, followed by expected unsafe-inode UNKNOWN in
teardown. GREEN3.12 narrow94passed/7Linux-only skips11.14s;3.11 same94passed/
7skips9.71s. Removing ONLY lifetime capture reproduces await_count2 vs1; restored,
own-module pyc cleared. All-files hooks/validate146/diff and mypy201 passed. This
is an existing Q9 one-FULL/path-ownership guard fix, not a new protocol gate.

The preceding candidate8cec backend150236395434 succeeded2591/7 in527.52s,
including ALL9 complete lifecycle-hook cases and all3 real PG/Redis roles.
WebApp150243729604 succeeded on actual Node22.23.5/npm10.9.9: lint0/417tests/
types/build/icons. Local full frozen3.11 unit suite at that PRE-inode-fix source:
2389passed/7Linux-only skips126.61s. Do not relabel those runs as the later guard
source. Native150245934149 of candidate8cec is a separate earlier checkpoint;
its actual result will be recorded when complete. The corrected inode guard
requires a new genuine A/B, exact-head Linux components and full native/code/final
CI before any ready/submit. Current claim/draft/history preserved; no self merge/
done/deploy/production/next task. Historical db6a UNKNOWN remains separate.

[Следующий подробный Q9 checkpoint](2026-12-11_task-0114-resident-checkpoint.md)
сохраняет Linux2591/WebApp417 proof, native8cec actual30s continuity-seed failure,
passed bootstrap/cold chart, cleanup/time/caps и narrow SAME-lock/fixture-import
corrections. Эти later corrections требуют нового exact-head полного CI; прежний
native failure не считается green или proof их source. Claim/draft сохраняются.
