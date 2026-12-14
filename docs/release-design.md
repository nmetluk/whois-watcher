# Unified release contract — TASK-0114

**Implementation accepted in main,2026-12-13; no production authorization.**
[Acceptance](https://github.com/nmetluk/whois-watcher/pull/114#pullrequestreview-6311031413).
Текущие операторские команды и предусловия:
[руководство обновления и отката](release-operator-guide.md).
TASK-0150 дополняет source admission шестью обязательными результатами (ниже).
Принятие кода не означает принятия конкретной установки под управление.

Документ сохраняет историю accepted-design и binding refinements.
Инвентаризация/предложенные интерфейсы ниже относятся к inspected main
`eb79f07758fae4ad71516455e3d78a1fa51a80a7` до реализации; заметки pending review
описывают соответствующий исторический этап, а не текущую приёмку.
[Task](../handoff/tasks/TASK-0114-unified-release.md),
[Issue113](https://github.com/nmetluk/whois-watcher/issues/113).
Протокол: sealed backend/frontend/schema bundle и journaled maintenance cutover
с ручным backup gate. No rolling mixed writers, rebuild-on-target, automatic
DB restore or exactly-once deployment claim. Production здесь не разрешён.

## 1. Source evidence and scope

This baseline inventory describes tracked source at the inspected main SHA above,
before the phase2 changes; it is not the state of production. The phase2 source
implements the contracts below and its actual evidence lives in the
[implementation session](sessions/2026-12-11_task-0114-release-implementation.md).

| Source | Actual contract / consequence |
|---|---|
| [deploy.sh](../scripts/deploy.sh) | Clean tree, save previous commit, pull main, generate build info, build, `alembic upgrade head`, recreate, poll health. No machine backup gate, no static build/pairing, mutable latest, no interruption journal/lock. Its same-SHA early exit cannot establish deployed identity. |
| [Dockerfile](../Dockerfile) | Python3.12 runtime, frozen no-dev uv graph, code/migrations/scripts copied; no WebApp build/copy. Python/OS FROM tags and apt inputs are not immutable. Source archive context must exclude untracked generated files/secrets. No tracked `.dockerignore` exists. |
| [Compose](../docker-compose.yml), [dev override](../docker-compose.dev.yml) | Bot/worker/scheduler share latest. PostgreSQL/Redis volumes have explicit names; worker/scheduler mount backups. Bot curl health; workers' health is Python exit0. Dev bind mounts cannot be used for a sealed release. |
| [worker.py](../src/worker.py), [WorkerSettings](../src/tasks/arq_config.py) | `--scheduler` ignored; both containers run the same consumers AND cron registry. ARQ_MODE is not a role separation mechanism. Job timeout60s, completion-wait not configured. Stop must account for both processes, not assume a dedicated idle scheduler. |
| [webhook lifecycle](../src/bot/webhook.py) | `/health` unconditionally returns ok; startup creates ARQ pool and calls set_webhook(drop_pending_updates=True), command registration/alerts; shutdown deletes webhook and closes resources. Health is not DB/Redis/worker readiness. Existing Telegram startup behavior precludes claiming zero update loss. |
| [static helper](../scripts/deploy_webapp.py) | Backup nonempty, mtime age≤1h, pg_restore list; build in temporary directory, retain assets, reject content collision, atomically replace index. No DB/previous-release binding; not an all-services deployment. |
| [Vite](../webapp/vite.config.ts), [package scripts](../webapp/package.json) | `/app/` base, ES2020; build is icons→tsc→Vite. No Vite manifest enabled; asset inventory must be generated from actual dist bytes, not assumed present. |
| [build generator](../scripts/generate_build_info.sh), [accessor](../src/utils/build_info.py), [/version](../src/bot/handlers/version.py) | Generated gitignored build info has source SHA/time; runtime can fall back to unknown/dev. Not image/schema/static pairing, not readiness. /version sends Telegram messages and is not an automated smoke step. |
| [deployment guide](deployment.md#обновление-webapp) | Nginx serves host dist, retains hashes, missing assets404, API no-store/app no-cache and CSP. Static flow separate. Nginx is not a Compose service. Actual target layout/config must be inventoried privately before apply. |
| [manual backup rule](deployment.md), [automatic backup](../src/tasks/backup_postgres.py) | Manual fresh custom dump before deploy/migration/compose change is mandatory. Cron backup/ops:last_backup does not replace it; list is not restore proof. |
| [migrations guide](../MIGRATIONS.md), [head source](../migrations/versions/20261211_freshness.py) | Source head20261211_freshness, parent20261210_whois_intents; single-head expected. Live DB head not inspected. No migration runs on normal bot/worker startup in inspected source. |
| [ADR047](decisions.md#047-durable-whois-check-intent-на-dbqueue-boundary-task-0138), [protocol](outbox-design.md) | Preserve SQL intents/receipts, epoch/token CAS, leases, download cursor/initial spacing, completion meaning and Redis replacement recovery. Active backlog need not reach zero before deployment. No flush, job deletion, epoch reset or forced early retry. |
| [ADR048](decisions.md#048-per-subsystem-freshness-task-0113), [rollout](freshness-design.md#51-rollout-old-data-and-rollback) | Five nullable columns, coordinated readers/writers, no mixed old writers; metadata-only invalidation before re-enable after old writers. No fake/backfilled observation clocks. |
| [CI](../.github/workflows/ci.yml), [migration test](../tests/integration/test_migrations.py), [freshness PG tests](../tests/integration/test_freshness.py), [static tests](../tests/unit/test_webapp_release.py), [HTTP health tests](../tests/unit/test_webapp_health.py) | Frozen backend PG/Redis+roundtrip, frontend lint0/test/build/icons, retained assets/MIME/auth smoke contracts exist. No unified release transaction/manifest/recovery proof yet. VDS/fork routing, permissions, timeouts, random ports/tmpfs remain unchanged. |

ARQ0.28.0 installed from unchanged uv.lock was read, not executed: public
Worker parameters health_check_key/health_check_interval exist; default key is
shared per queue. record_health writes a TTL key from heart_beat before run_cron;
normal shutdown removes it. A shared key or startup hook alone cannot attest
which of two containers is alive. This informs proposed diagnostics in §6;
no dependency/config change was made.

## 2. Immutable identity and build-once artifacts (D1)

### 2.1 Bundle layout and non-circular identity

Build from a clean full Git SHA S (40 lowercase hex), with all required checks
success for S; use a fresh `git archive S` staging context. Do not copy the checkout,
.env, .git, untracked dist/_build_info, local node_modules or dev bind mounts.
Reject tracked symlinks/unsafe export paths. The implementation must resolve any
submodule/LFS use explicitly rather than silently omit its content.

Recommended artifact is one platform-specific bundle:

```text
bundle/
  manifest.json
  payload.json
  backend.oci.tar
  frontend/index.html
  frontend/assets/...             # all emitted files, fonts/imported chunks too
  provenance/build.json           # sanitized tool/base-image evidence
```

1. Install frozen Python/no-dev and npm ci from S's locks, using Python3.12 and
   Node22 (record exact tool versions, platform, uv/npm/build engine/buildx/base
   image digests). Preserve source engines/browser target/runtime pins. No npm
   update/uv relock. Resolve moving base inputs and record their digests; no claim
   that rebuilding S later yields identical bytes.
2. Build frontend once outside served dist. Insert only a non-executable
   `ww-source-revision` meta tag with S into index before hashing. No UI/API/auth
   changes and no releaseId/payloadDigest embedded in a file whose hash defines
   that same identifier. Inventory EVERY output file by portable relative path,
   exact size, SHA256 and expected MIME class, including transitive assets/fonts.
3. Produce payload.json: S, lock/file hashes, migration graph fingerprint/head,
   frontend index+file inventory and declared compatibility. Hash its canonical
   bytes to payloadDigest. Generate backend build info and OCI labels with S and
   payloadDigest (not the final releaseId); include payload.json in the image.
   Do not bake deployment target identity or secrets into it.
4. Build one OCI image for the selected Linux platform. Capture OCI manifest
   digest, config digest and OCI archive byte hash/size. These are distinct:
   In the approved Q114-03 containerd adapter, Docker `.Id` is the direct platform manifest digest. The separately required config digest is verified from raw blobs, never equated to runtime ID. Final manifest
   binds them to payloadDigest; image does not contain its own final digest.
5. Seal/read-only the bundle and verify it after transport. Target imports the
   exact OCI archive (never rebuilds); compare its graph/digests before import,
   then independently read back all loaded blobs and compare the actual descriptor/runtime ID. Generated Compose override uses
   that exact local image ID with pull_policy never; all three services identical.
   No tag-only or latest fallback. Target capability preflight must prove OCI
   import/descriptor-ID Compose support; unsupported engines fail, not retag silently.

Buildx/OCI adapters are phase2 implementation pending review; private agent installation is separately authorized bootstrap,
requiring the gate in §9 and synthetic compatibility tests; no current CI image
artifact/registry/provenance or production Docker capability is assumed.
No external registry is required by this recommended offline artifact transport.

### 2.2 Manifest format1

Strict JSON: duplicate keys/unknown fields/wrong types rejected; no floats/NaN,
coercion or absolute artifact paths. SHA fields have exact lengths; numeric sizes
are nonnegative bounded integers. Canonical encoding is stdlib JSON with
sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False.
`releaseId = sha256(canonical(identity))`; metadata builtAt/tool log timestamps
are not release names. Image digest indirectly includes the actual built bytes,
including any build timestamp: this is identity, not byte-reproducibility proof.

Concrete unreleased format1 is closed by [contracts.py](../scripts/release_lib/contracts.py).
The final manifest has exactly these keys (values below are explanatory placeholders,
not a usable artifact):

```json
{
  "format": 1,
  "payload": {
    "format": 1, "source": "<full-sha>", "uv_lock": "sha256:<hash>",
    "node_lock": "sha256:<hash>", "schema_head": "20261211_freshness",
    "schema_graph": "sha256:<history-hash>",
    "predecessors": ["20261210_whois_intents", "20261211_freshness"],
    "compatible_heads": ["20261211_freshness"],
    "histories": [{"head": "<accepted-head>", "fingerprint": "sha256:<hash>"}],
    "profile": "ww-intents1-freshness1",
    "files": [{"path": "index.html", "size": 123, "sha256": "sha256:<hash>", "mime": "html"}],
    "retained": [{"source": "<full-sha>", "index": "sha256:<hash>", "contract": "webapp-v1", "evidence": "<source-check-url>"}],
    "intent_protocol": 1, "freshness_reader": 1, "freshness_writer": 1, "probe": 1,
    "runtime_adapter": "docker-containerd-platform-manifest-v1"
  },
  "toolchain": {"python": "3.12.x", "node": "22.x", "npm": "<exact>", "uv": "<exact>", "buildx": "<exact>", "platform": "linux/amd64", "bases": ["sha256:<resolved>"]},
  "archive": "sha256:<exact-original-OCI-tar>", "archive_size": 123,
  "unpacked_size": 456, "oci_manifest": "sha256:<platform-manifest>",
  "oci_manifest_size": 477, "image_config": "sha256:<different-config-digest>",
  "provenance": "sha256:<build-json>", "built_at": "<UTC>",
  "release": "sha256:<canonical-final-identity>",
  "runtimeIdentity": {"adapter": "docker-containerd-platform-manifest-v1", "id": "sha256:<platform-manifest>"}
}
```

`release` hashes the complete canonical record excluding `release` and `built_at`.
The runtime ID occurs only at the canonical final `runtimeIdentity` location;
its expected binding is repeated in plan/verification records and compared with
an independent observed ImageProof. Payload, generated build info, frontend and
OCI labels contain the adapter NAME only. Concrete runtime ID is learned after
build and cannot participate in its own payload/image digest.

### Q114-03 runtime proof

[Approval](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7609941396)
requires exactly one direct platform manifest, known containerd store, actual
Id=Descriptor.digest=sealed manifest and exact media type/size/platform/labels.
No config/manifest OR, tag-only, classic-store, rebuild or archive-substitution
fallback. Load only original sealed OCI bytes. Independently stream `docker image
save --platform P RUNTIME_ID`: validate raw manifest/config and every referenced
layer against their separate sealed hashes. Compressed layer hashes are distinct
from uncompressed rootfs.diff_ids, which the source graph validates independently.
Optional Docker manifest.json is bounded compatibility metadata, never alternate
trust or an import artifact. Full EOF/zero padding, successful child exit and
bounded concurrent stderr are mandatory; absolute transfer deadline also covers
blocked/zero-output reads. Failure/cancellation stops/waits only that readonly
child and produces no verified receipt/STAGED/ACTIVE. Readonly recovery reattests
known loaded content instead of repeating import. Actual engine version/API/build/
store observations are recorded; a changed engine must have matching real artifact
verification evidence, not a provisioner-pin assumption. Native create is not
running readiness, which still requires the complete role/schema/static tuple.
The unreleased verification record requires typed observed bot/worker/scheduler
proofs: distinct container IDs, actual immutable image identity, release/source/
payload/schema/profile, PID/start/nonce and separate renewed native ARQ keys.
Required observed DB identity and compiled schema fingerprint bind that tuple;
missing/mismatched role/schema evidence cannot be replaced by a result-name list.
These observations are final receipts, never payload/build labels, avoiding a
circular identity. The dedicated artifact CI checkout uses exact PR head (plus
its parent for the later baseline fixture), while ordinary integration CI retains
its existing merge checkout. Source authorization remains separate and refreshed
for shipping. The artifact verifier allocates a fresh local Linux sandbox; it
accepts no existing deployment Target alias. Windows/macOS control parsing and
SSH remain portable; native role verification itself needs Linux.

Shipping source admission (TASK-0150) requires the latest check-run ID for each
of these exact names to be `completed` / `success`, on the exact source SHA and
from the `github-actions` app:

- `Lint, type-check, tests`
- `WebApp build`
- `WebApp browser scenarios`
- `Release contract`
- `Restore drill contract`
- `Validate handoff tasks`

The first five are unconditional CI jobs; handoff validation is separate.
Conditional VDS smoke remains independent. A missing result, queued/in-progress
retry, cancellation or failure denies admission, including on historical sources.
A later successful retry can admit that SHA. Old release/rollback candidates
without browser or restore results are ineligible; an artifact verification receipt
does not replace those results. Choose a source with all required evidence rather
than bypassing the gate.

The gate reads all check attempts (`filter=all`) in pages of100, at most10 pages /
1000 results. Missing/malformed pages, inconsistent totals, duplicate IDs or an
over-cap response deny admission; finding six successes on page1 is insufficient.
Merged-main/approved-PR identity checks remain required. Public begin/resume check
both the artifact source and control-tool source (once if equal); rollback checks
the retained previous artifact source and current control-tool source before its
target continuation. Manual backup, artifact verification and target authorization
are still separate gates. The private NEW OwnedSandbox rehearsal paths remain
available before merge and do not assert shipping approval or mutate an operator
Target. No CI/source-approval circular dependency is introduced.

The full inventory includes index.html itself, payload lists exact files, and
schema fingerprint covers sorted tracked migrations/** plus alembic.ini bytes.
All shown format/identity fields are required; metadata is limited to builtAt.
provenance/build.json is itself hash-bound, sanitized, not an unattested escape
from identity. retainedFrontendSetDigest hashes the canonical retainedFrontends
list (source/index identities, including the new index; never the current final
releaseId, which would be circular). Each entry has reviewed contract evidence.
The artifact is built once, then verified as those same bytes on a disposable
synthetic target; source CI alone is not proof that the sealed image was tested.
plan requires that exact artifact verification receipt as a separate precondition.
Build provenance records resolved base/tool identities, not mutable tag assertions.
acceptedFrom/applicationCompatibleHeads are explicit reviewed lists. The full
schema section also records each accepted predecessor's applied-history file
fingerprint; all historical revision bytes must match its sealed previous
manifest, not only alembic_version text. Missing history evidence blocks automatic
apply. These are not numeric
revision ordering or an unverified arbitrary CLI override. postconditionProfile is a closed compiled profile in the sealed source, not a
SQL program from the manifest. For current S it checks alembic_version, both047
tables/key constraints/indexes and the five048 nullable metadata columns/closed
CHECKs through repository-owned metadata reads. It reads no user/cache payload.
Changing required profiles requires reviewed source/tests and a new release.
No arbitrary SQL,
commands, hosts, .env, signatures pretending trusted provenance, user IDs/domains
or secrets in the manifest. Hashes detect corruption; trusted approved SHA,
artifact custody and operator approval are separate requirements, not code signing.

Validate normalized ASCII relative paths (no .., slash-root, backslash, drive/UNC,
NUL, duplicate/case-insensitive collisions or Windows reserved names), regular
files only, no links/devices. Never unrestricted extractall. Validate bounds
before extraction: default static1GiB/8192 files, bundle image16GiB, inventory
matches actual bytes; limit individual/member aggregate expansion by declared
OCI layer sizes and free disk (unpacked image cap32GiB; request JSON16MiB).
Increasing caps requires a new reviewed plan.

## 3. Python control and persisted operation model (D2)

### 3.1 Proposed interfaces, not existing executables

**Исторический проект интерфейса.** Формы команд в этом разделе не являются
актуальными копируемыми рецептами. Точные обязательные параметры и результат
каждой операции — в [руководстве оператора](release-operator-guide.md) и
`python scripts/release.py --help`.

One stdlib Python3.11+ control `scripts/release.py`, with bounded subprocess argv
and shell=False. Control runs Windows/macOS/Linux; build needs Docker/Buildx and
Node22; deployment target is Linux. Fixed-version Python target agent is manually
bootstrapped under a protected path, hash-pinned to the control protocol, outside
the live app checkout. Initial installation itself requires separate permission
and backup gate; no silent install during readonly preflight. Unknown/missing
agent is a preflight failure.

```text
python scripts/release.py prepare --source-sha S --output BUNDLE --platform P
python scripts/release.py verify-artifact --bundle BUNDLE --sandbox-profile SYNTHETIC.json
python scripts/release.py plan --bundle BUNDLE --target-profile PRIVATE.json
python scripts/release.py preflight --plan PLAN.json
python scripts/release.py backup --plan PLAN.json --output PRIVATE.dump --ack manual
python scripts/release.py apply --plan PLAN.json --backup PRIVATE.backup.json --ack maintenance
python scripts/release.py status --target-profile PRIVATE.json --run RUN_UUID
python scripts/release.py recover --target-profile PRIVATE.json --run RUN_UUID
python scripts/release.py resume --run RUN_UUID --expect-state STATE --ack reviewed
python scripts/release.py rollback-app --run RUN_UUID --to PREVIOUS_ID --ack reviewed
```

prepare writes only local artifact staging, no deployment target. verify-artifact
uses only an explicit disposable synthetic target; never a production alias. plan/preflight/status/
recover are readonly (recover classifies, never changes services/schema). JSON
stdout can be saved by caller; no secrets/production evidence in GitHub. backup
is a separate intentional manual pg_dump command, NEVER an apply convenience.
apply/resume/rollback-app are explicit mutations; no retry on failed/unknown SSH
response. No ordinary process startup calls migrations. Thin old script wrappers
may delegate only after phase2 approval; they may not bypass gates or pull main.

The phase2 sandbox profile is a closed object containing only `format: 1` and
`previous_bundle`: an absolute local path to a complete earlier sealed bundle.
It cannot contain a Target, SSH destination, Compose project, state directory or
production alias. The verifier allocates a fresh Linux PostgreSQL/Redis/Nginx
project and temporary paths itself. The candidate must retain the previous
frontend contract and be a distinct compatible release. The receipt is returned
only after actual OCI/readback, running roles/schema/static and interrupted
schema-ack recovery checks, followed by owned-resource cleanup. A cleanup error
prevents receipt output. Source approval for shipping remains a separate gate.

Q114-05 accepted-design limits the synthetic topology to two freshly allocated
bridge networks: internal `owned` for every data/backend/helper process, plus
ordinary `ingress` for Nginx ONLY (Nginx also joins `owned`). Only its two random
127.0.0.1 ports are published. Ordinary bridge gives Nginx egress capability;
its fixed config serves static/internal bot only. This changes neither shipping
Target topology nor host/normal Compose/daemon policy. Before attached start,
closed allocation persists both creation intents and confirmed exact IDs/name/
kind/bridge/internal/UUID metadata. Lost ack or failed record write blocks further
attach/start; unknown IDs are retained/reported, never discovered or adopted.
Cleanup inspects only those exact IDs and validates the whole observed pair and
empty membership before removal; absent ID never triggers replacement by name.
Early real static-only Nginx proves both actual loopback bindings/HTTP/404 and
membership, then exact cleanup before heavy app builds. The same actually resolved
Nginx image ID is reused in the full rehearsal; the fixture tag is not a pin.
This early stage proves no app/schema/auth/readiness or complete verification.
[Binding approval](../handoff/tasks/TASK-0114-unified-release.md#q114-05--approved-ci-only-nginx-ingress-topology).

The current compiler seals `ww-intents1-freshness1` with schema head
`20261211_freshness` and reader/writer1. Compatibility is explicitly closed to
that reviewed head; future heads/profiles require reviewed compiled source,
not an operator edit or optimistic compatibility inference. The current native
rollback rehearsal uses that already expanded head. Its old-writer metadata
fixture simulates legacy field mutations; it is not a real released writer0
binary or permission to adopt a premechanism artifact.

Remote control uses system OpenSSH with host-key verification/BatchMode, fixed
agent command and bounded versioned stdin JSON/binary framing; not interpolated
manifest paths or shell command strings. Target host/account/agent path are an
operator-controlled private profile, not artifact data. No arbitrary remote
commands from a bundle; no agent HTTP listener or new public API. The same agent
can run --local-target on Linux. Missing tools/capabilities fail preflight;
protocol/agent hash mismatch fails before mutation. Bootstrap/adoption and Windows
subprocess/transport paths require future tests, not asserted working now.

### 3.2 Plan, lock, journal and unknown outcomes

PLAN binds bundle+releaseId, target ID, previous inventory digest, actual DB
identity/schema, effective allowed Compose mounts/networks/ports and expected
agents/Nginx paths. Do not log full docker inspect/config: they can contain .env
secrets. Extract only whitelisted nonsecret fields; database identifiers, backup
paths and operational inventory stay in owner-only private records. Do not hash
secret values into a public low-entropy config fingerprint.

After readonly backup validation, take an atomic mkdir lock on the target local
filesystem `/var/lib/ww-release/lock`. Owner: run UUID, protocol, plan hash, PID+
process-start identity/kernel boot ID. No wall-clock TTL lock stealing. Another
apply fails busy. Persistent state under runs/UUID, permissions0700/files0600,
fsync temp+atomic replace+parent fsync, monotonic event sequence. Same release
with new run is not implicitly permitted while another run is unfinished.

Before every side effect persist `{operationId, fromState, intendedAction}`;
afterwards persist its observed result/evidence hash. Never infer success from
command exit alone. No automatic replay after interruption or network ambiguity.
Default operation deadlines: build1800s, transfer/import900s, manual dump600s,
migration observation300s, stop cleanup90s, readiness/smoke120s; positive bounded
policy values are sealed into PLAN. Changed deadlines require reviewed re-plan,
not a runtime force flag. A migration observation timeout leaves its identified
container intact/UNKNOWN for recovery, not an automatic kill/retry.
Recover inspects live index hash, labeled containers, image IDs, migration
container/DB head and gate, then reports confirmed/failed/unknown. An old lock is
released only by explicit resume/recovery after owner is dead AND all labeled
child/migration operations reconciled; PID death alone is insufficient. If the
owner still runs, status only. Corrupt/missing journal means HOLD/manual decision.
No background worker automatically resumes a release after reboot.

Supported state directory is local, with working atomic rename/fsync semantics;
NFS/shared targets are out of scope. Use filesystem paths without `sha256:` as
names (hex suffix only). Target gate/journal survive reboot, unlike /run files.

## 4. Fresh manual backup before target mutation (D3)

The separate backup command is operator-invoked pg_dump -Fc against the already
inventoried source DB, without shell redirection. Stream to an owner-only temp
file, wait for exit0, fsync/rename; record start/end UTC, size/hash, tool version,
source cluster system identifier+database, current revision/fingerprint,
previous paired release/inventory hash and dump command class. Password is kept
only in subprocess environment/secret file, not argv/stdout/manifest/git.
If source identity cannot be read with the approved DB admin role, STOP; do not
substitute DB name/hostname alone. The receipt is private, not a public artifact.

Check a nonempty regular file, no symlink, streamed hash/size and stable file
identity, successful nonempty pg_restore --list TOC. Validate metadata identity
against the live source DB/previous release/plan at apply under lock; reject stale,
future/inconsistent dates, mutation during validation, altered receipt/hash or
mismatch. Max age3600s measured from dump completion using target UTC, not client
mtime alone. Recheck before first target mutation and before migration/cutover;
if it expires, remain gated/stopped and require another manual backup with the
same live source identity/current state. Receipt renewal binds the same plan/run
and the journal-confirmed schema: old head before SCHEMA_READY, expected new head
afterwards. It must not pretend a post-migration dump has the old schema; an
unexpected head always means HOLD. No auto-refresh dump or --force bypass.
TOC validation is **not a restore/data-integrity proof**;0127 remains required.
The private dump helper reads cluster/database/head through the repository using
its actual configured DSN before and after the dump. It emits the source identity
only for rc0 and unchanged observations; the controller also requires equality
with the actual target PostgreSQL container metadata before/after. A target
hostname, matching schema alone, version line or copied plan is not dump-source
proof. Failed/ambiguous/canceled dump produces no successful receipt.
The dump is a consistent snapshot while the old service may still accept writes;
subsequent committed writes are not promised recoverable from that dump. There
is no zero-RPO guarantee or automatic restoration of post-snapshot changes.

First target mutation (including image import/staging, gate/config/service or
agent replacement) is after a verified fresh backup. Lock/private journal are
coordination writes after initial verification; repeat backup checks under lock.
Local prepare/plan and the explicit backup output itself are not app deployment.
Before activation snapshot previous index/manifest, immutable service image IDs,
whitelisted effective Compose/Nginx mapping and schema; preserve DB/Redis/backups
volume names, mount sources/PGDATA and data unchanged. No image/asset/volume prune.

Check free space independently on artifact/state/static/Docker filesystems.
Conservative additional need = archive+declared unpacked layers+new frontend+
previous static snapshot, grouped by device, plus20% reserve and2GiB minimum
headroom. Existing dump stays retained; no space reclaimed automatically. Unable
to measure effective Docker filesystem or space is preflight failure. Disk/hash
checks are repeated after transport; no trusting just compressed archive size.

## 5. Coordinated cutover and compatibility (D4)

### 5.1 Ordered transitions

| State / action | Evidence before advancing |
|---|---|
| PREPARED → PREFLIGHT_OK | Exact approved SHA/checks/bundle, tool/agent/platform capability, managed prior identity, DB/schema/mount inventory, compatibility and disk all valid. Readonly so far. |
| BACKUP_VERIFIED → STAGED | Fresh matching manual dump under lock; seal private plan/journal/previous snapshot, import/verify exact image; copy all new assets additively. Conflicting same path/different bytes fails, old index unchanged. |
| STAGED → INGRESS_CLOSED | Persistent target maintenance gate enabled and tested on bot webhook + every API method, including uploads/export.503/positive Retry-After, no business SQL/queue dispatch through the gate. Auth/admission policy inside app unchanged; old static/assets can remain readable. |
| INGRESS_CLOSED → OLD_STOPPED | Stop bot then BOTH ARQ containers,90s cleanup bound. Check actual process/container exit, not health color. ARQ's current completion-wait0 may cancel jobs immediately; this is cleanup/drain, not promise all jobs finish. Exit137/still running/unmanaged writer → HOLD, no migration. |
| OLD_STOPPED → SCHEMA_READY | Recheck backup and no old writer, apply approved exact revision once in identified migration container; verify DB revision+minimal schema postconditions, fingerprint and success evidence. Same-head release verifies, does not migrate. |
| SCHEMA_READY → WRITERS_READY | If required, approved048 metadata reset first. Start worker and scheduler with same immutable image/payload/schema identity; verify distinct role/process readiness (§6). Preserve existing cron topology. |
| WRITERS_READY → BACKEND_READY | Start bot of the same identity, verify startup complete, dependencies/schema/private identity/liveness. Existing startup Telegram actions are normal lifecycle, not smoke or lossless Telegram delivery proof. Gate still closed. |
| BACKEND_READY → ENTRY_ACTIVE | Verify all assets/hash/MIME expectations and old asset retention, atomically replace index with exact prepared bytes. fsync file/parent. Preserve prior entry snapshot. |
| ENTRY_ACTIVE → VERIFYING → ACTIVE | All §6 checks succeed as one release tuple. Persist observed image/schema/index evidence, then remove ingress gate as final mutation; verify normal public auth/static behavior. Persist ACTIVE only after final post-gate checks. Failure → HOLD; no success for partial result. |

Agent service-start argv must disable implicit Compose behavior. With the
approved base/release files already validated, use `docker compose ... up -d
--no-deps --no-build --pull never worker scheduler`, then separately the same
flags for bot. Do not let worker's current depends_on start bot early, recreate
PostgreSQL/Redis or build/pull another image. Agent passes tokens as an argv list;
the ellipsis here represents validated fixed file arguments, not shell text.
Migration container reuses approved bot environment/network privately (no ports),
sealed image and explicit Alembic command, never bot/worker entry startup.
Future coordination tests assert these flags, actual start order, unchanged data
service IDs/volumes and absence of implicit dependency creation.

Maintenance is a target ingress control, not new per-user rate policy or fake
stored pending. API503 uses a generic release-unavailable response/manual retry;
no success JSON, no mutation replay or admission bypass to save work. Gate remains
across agent/network/reboot failure and closes again on post-open verification
failure. The nonsecret gate is `/var/lib/ww-release-gate/closed`, separate from the0700
private journal directory: parent0755, controlled owner, non-world-writable empty
marker0644. Nginx worker must be able to stat it; verify that actual worker UID
sees the marker and returns503. No sensitive state is readable through this path.
Install/test its fixed Nginx include during explicitly authorized bootstrap;
if ingress cannot be fenced on ALL relevant upstream paths, apply is unsupported.
Do not change HMAC/TTL/origins/route budgets/SDK behavior. No public new readiness
endpoint is required.

ADR047 backlog is retained, not drained to zero: committed ready/publishing/
awaiting_ack/running intents, lease/epoch tokens and download anchors stay intact.
SIGTERM cancellation propagates through existing cleanup. Resume ordinary new
workers with original queued names/arguments; expired leases/reconcile recover
work according to047, never new forced epochs/queue flush for deployment. Confirm
no old processes outside the managed service set: operator inventory is a
precondition, not something source review can prove. Queue availability is not
successful WHOIS data and not a Telegram notification guarantee.

### 5.2 API/static/old-WebView compatibility

Keep shared `/app/assets/` append-only and publish index only after every emitted
file is present/hash-verified, including lazy chunks/fonts. Retain all previous
content hashes/snapshots in0114; garbage collection needs a separate reviewed
policy. Nginx alias/MIME/CSP/cache settings are part of target preflight/smoke,
not assumed from deployment.md. Preserve current same-origin `/app/`/API paths.
Preflight checks retained contracts from every stored staged/rolled-back sealed
manifest, not only Current: a failed candidate's chunks may still be reachable
from an open WebView. Historical manifest paths must match their release IDs;
unknown/corrupt/missing evidence fails closed. This bounded metadata check does
not rehash every old OCI archive or authorize cleanup/garbage collection.

Old open WebViews do not identify their bundle to current API. Therefore new
backend must support the reviewed set of ALL retained reachable frontend
contracts, not just current/N-1 or arbitrary page-load age. Each managed release
records that set and contract test evidence. Old bundles keep their assets;
new frontend required freshness.asOf and legacy whole-block absence semantics
remain correct. No auth relaxation, new negotiation header, forced automatic
mutation retry or unsupported promise of compatibility forever. A release that
cannot support a retained client requires a separately approved breaking-client
rollout; ordinary apply refuses it.0128 is still full e2e, not replaced by this
bounded contract evidence.

## 6. Bounded smoke and readiness, not a healthy-color assertion (D5)

Recommend minimal private per-process lifecycle attestations and public ARQ
health-check configuration, not a new job/WHOIS probe or broad ops subsystem.
Future phase2 touch: build info, bot/worker lifecycle marker, per-role ARQ native
health key/interval and a readonly container probe. Needs explicit D5 approval.

- Each restarted container has empty private tmpfs marker directory; startup
  generates a boot nonce and records role/PID/process-start/source S/payloadDigest
  after normal initialization. Bind expected final manifest readonly; verify its
  payload/image relation. No fallback unknown/dev allowed for release verification.
- Worker and scheduler use distinct `ww:release:<id>:<role>:<nonce>` native ARQ
  health keys with5s interval. Readonly probe requires positive TTL and one renewal
  within ONE shared20s renewal window for all required roles; never accept the default shared queue key. Subsequent
  heartbeat proves return from an earlier cron-loop iteration, not successful
  completion of every scheduled job. No job function/queue/limits/cron schedule
  changes; no custom synthetic workload enqueued on production.
- Probe checks current container immutable runtime ID plus independent config/blob proof, actual running process/start
  identity+nonce, source/payload pair, exact schema, repository-owned readonly DB SELECT1 and Redis
  PING (timeouts2s). Current heartbeat is limited evidence of initialized polling
  loop/dependencies, not external network/WHOIS/notification readiness or SLA.
- Bot startup-complete marker plus loopback /health200/dependency/schema/image
  checks. Worker/scheduler Python-exit0 or bot /health alone never passes release.
  Required roles are exactly bot/worker/scheduler plus PostgreSQL/Redis available
  and Nginx mapped to the intended service/static paths.

Bound verification: total120s, per HTTP request5s/no redirects, at most3 attempts
for readonly checks, bounded backoff; role heartbeat observation20s included.
No automatic repeats of mutating actions. All emitted files are hash-checked
locally under declared byte caps; HTTP checks index bytes/source marker and
manifest entry script/CSS plus bounded representative font/lazy asset (max16
requests total INCLUDING retries/negative/auth checks, max16MiB cumulative), expected status/MIME/CSP/cache headers and a
nonexistent asset404 (never SPA HTML). If index direct references exceed the
budget, fail the plan instead of silently sampling essential entries. No external
scripts/assets followed, only intended same-origin target mapping.

Pre-gate public requests confirm maintenance503; backend/static are also tested
via target-local routes behind the same Nginx config without admitting external
traffic. After gate removal, unauthenticated existing API must yield401 JSON/
no-store, app index200HTML/no-cache, expected CSP and missing asset404. Do not use
real signed initData/users, export/import, Telegram /version, live lookup, health
jobs or private cache data as smoke. check_webapp can contribute existing narrow
MIME/auth checks but lacks digest/role/schema pairing, so cannot be sole verifier.
Readiness failure code is stable stage-only, no raw body/provider/SQL/env logging.

If public-host TLS/routing cannot be checked in the authorized environment,
record that limitation and do not call production verified. Synthetic loopback
Nginx/PG/Redis staging is not mobile Telegram or full e2e0128. Existing lifecycle
Telegram calls in a real authorized rollout are not a newly added smoke check;
staging substitutes local controlled doubles, never live bot credentials.

## 7. Failure, interruption, rollback and recovery (D6)

Migration runs in ONE deterministic named/labeled container per run UUID, never
--rm. Persist intention before creation; record container identity and inspect
its exit/status afterwards. Invoke `alembic upgrade <expectedRevision>` from the
sealed image, never mutable head. Do not auto-run on app startup. PostgreSQL
revision plus declared schema postconditions and exact migration fingerprint
must agree; DB head alone is not evidence that every operation is correct.
Only reviewed transactional-expand migrations supported automatically; unknown,
nontransactional or incompatible operations require a separate manual plan.

| Failure / observed state | Required action, not an implicit replay |
|---|---|
| Corrupt/missing bundle, mismatch source/image/schema/assets, backup stale/invalid/wrong DB, disk low, wrong agent/platform | Stop before mutation when preflight; after staging keep old index, mark failure, no import/build fallback/prune. |
| Concurrent apply | Busy under target lock, no second mutation. Do not steal after elapsed time. |
| SSH interruption/unknown subprocess outcome | Client returns UNKNOWN(run UUID), no auto retry. Readonly recover consults journal and actual labeled operations first. |
| Old process will not stop or was SIGKILLed | Gate stays, no migration; reconcile active sessions/processes and047 leases, operator decision. Do not pretend grace completed. |
| Interrupted migration, labeled container still running | HOLD, wait/inspect boundedly; never create another migration runner. |
| Migration rc0 + exact head/postconditions | Recover may classify already-applied; explicit resume advances without executing migration again. |
| Missing/lost migration evidence, rc!=0, partial/schema unknown or unexpected head | HOLD/manual decision even if an old/new revision looks plausible. No automatic rerun, downgrade or restore. If proven not-started, explicit resume authorizes first execution and records that evidence. |
| Schema ready, one service fails readiness | Gate stays; stop all newly started writer/readers before app rollback. Retain expanded schema and047 backlog. |
| Asset transfer incomplete/collision | Old index remains; no overwrite of a cached hash. Resume only after complete hash validation. |
| Index swapped, journal acknowledgement lost | Compare actual index byte hash with sealed old/new manifests, not filename/time. Recognized new→ENTRY_ACTIVE after explicit resume; recognized old→not-switched. Unknown bytes→HOLD. |
| Smoke fails before/after gate opening | No ACTIVE success; keep/re-enable gate, preserve evidence and choose explicit compatible application rollback or forward repair. No automatic second migration/static replay. |
| Interrupted application rollback | Same lock/journal/evidence protocol; inspect service identities/index, then explicit resume. No mixed pair declared healthy. |
| Restart/reboot during cutover | Gate/journal persistent. Services may be partly started; never assume all stayed stopped. Inspect all roles/DB before resume; re-stop writers before metadata reset/rollback. |

### 7.1 Application/static rollback is not data rollback

Prefer forward repair when compatibility is unknown. Explicit rollback-app only
to an already sealed previous pair with current schema in its reviewed compatible
set and supported047 protocol. No pre047 subscription writers while durable
intents are outstanding; never discard intents to make downgrade possible.
Keep additive schema; switch backend/bot/ALL writers/static together under gate,
with the same stop/readiness/static-hash verification as apply. No rebuilding an
old SHA, no blind git checkout/latest tag and no automatic DB downgrade/pg_restore.
Data restore is a separate owner-authorized recovery procedure/0127 evidence.
A fresh backup is also required for rollback mutations; renew manually if stale.

If an old binary cannot maintain048 metadata, journal freshnessMetadataTainted
before starting it, rollback ALL048 readers/writers together, leave columns unused.
Before re-enabling new readers/writers: stop all old writers, verify fresh backup,
perform ONE approved metadata-only transaction clearing four last_result_code
fields and email last_attempt_at together. Preserve every snapshot/success/
attempt/next field otherwise; maintain email pair CHECK. Verify null metadata,
then start all new writers/readers. Failure/unknown commit→HOLD/re-read, never
expose new readers against unverifiable old metadata. No scheduler formula,
backfill, invented date, receipt/epoch or intent alteration. This is the accepted
048 rollout procedure, not new DDL or a general repair framework.

### 7.2 First managed deployment/adoption

Source inventory cannot identify the live old pair. Default UNMANAGED blocks
apply. Future explicit adopt command records a privately inventoried existing
image IDs/index/assets/schema/mounts and source evidence, with operator review
and fresh manual backup; it does not invent an old source SHA from checkout.
If source/compatibility cannot be established, the old snapshot is recovery
material only, not a verified automatic rollback target. HOLD for an explicit
first-release/forward-only decision. Agent/Nginx bootstrap/adoption procedures
must start with an independently operator-created/verified manual dump using
existing PostgreSQL tools before installing the new agent/gate. The future
manual backup interface is used after that bootstrap, never as an assumption
that the not-yet-installed agent already exists. Procedures must be rehearsed on synthetic infrastructure before any production instruction.
No production state was inspected/adopted in this proposal.

## 8. Future verification, permitted implementation boundary

These are future tests, NOT tests run or new runnable experiments in phase1.
After explicit phase2 scope approval:

| Future meaningful test | Required evidence |
|---|---|
| Manifest/bundle/build | Real source export with untracked secret excluded; frozen locks; source/image/payload/static/schema hashes, circular identity avoidance, corrupt digest/duplicate/type/path/symlink/case/size rejection; actual OCI build/import + exact Compose image identity on disposable Linux target. No byte-reproducibility assertion. |
| Cross-platform control | Windows/macOS/Linux parsing/path/argv/framed stdin and interrupted SSH doubles; Linux agent actual filesystem atomics, permissions/lock race/stale owner with live child; no shell injection or source .env reads in public output. |
| Backup | Own temporary PG16 explicit custom dump+nonempty/list/hash/source identity; stale/future/mutated/wrong DB/previous-release receipts fail BEFORE deployment spy; manual renewal. Restore proof deferred to0127. |
| Migration | Real disposable PG old→new/roundtrip/schema checks; named-container success/lost reply/crash/unknown head/read failure cases prove no repeated upgrade after interruption; never ordinary startup migration. |
| Coordination /047 | Own bounded PG/Redis/ARQ intent ready/running/awaiting/download cases across stop/restart, actual cancellation/fencing/receipt/cursor retained; no flush/epoch shortcut or zero-backlog prerequisite. No new lookup load/SLA tests. |
| /048 rollback/re-enable | New writer result→old writer mutation→stop/reset metadata→new reader safe unknown/recovery, real new sessions; all dates/snapshots retained, failed reset blocks readers. |
| Static and old WebView | Real temporary Nginx serving retained old chunk/fonts/new entry; atomic interruption/collision/missing MIME/404/CSP/cache; old contract fixtures continue against new API, malformed present freshness rejected, no auth/DTO/SDK drift. Full browser journeys0128 separate. |
| Readiness and failures | Distinct real ARQ role keys+renewal; fake shared/stale heartbeat/unknown build/missing role/schema mismatch cannot pass; PG/Redis down and partial restart do not yield success; synthetic loopback only, no live Telegram/WHOIS/DNS/SSL jobs. |
| Recovery | Interrupted every transition before/after side effect, concurrent apply, disk exhaustion, lost ack/index hash inference, rollback interruption/reboot. Journal evidence distinguishes confirmed/not-started/unknown; destructive restore never automatic. |

Proposed phase2 touch list: new stdlib release control/agent and readonly private
probe with repository-owned DB reads; narrow build-info/lifecycle/ARQ health-key diagnostics; Docker build metadata/
artifact packaging/Compose immutable override and protected Nginx maintenance
include; old wrappers as gated compatibility entries; docs+bounded tests. No DB
schema/models, auth/admission, scheduler/worker delivery redesign, frontend UX,
locks/dependency/runtime bounds, engine major changes, assets or runner policy.
Any required tool/platform/source compatibility change beyond this list returns
to Issue113 before implementation. This document does not approve any of it.

## 9. Six concrete decisions requested at gate

1. **D1:** approve build-once platform-specific OCI+frontend bundle and two-level
   payload/final manifest identity, no registry/latest/rebuild fallback, source
   export isolation and explicit tool/base evidence (not reproducibility claim).
2. **D2:** approve stdlib cross-platform control + fixed private Linux agent,
   readonly plan/recover separated from apply, persistent filesystem lock/journal,
   explicit unknown-outcome resume and bootstrap/adoption prerequisites.
3. **D3:** approve separate operator-invoked manual backup/receipt,3600s identity/
   hash/list gate BEFORE target mutation, conservative disk/previous snapshot
   checks, no auto dump/--force/list-as-restore claim.
4. **D4:** approve maintenance downtime barrier, stop BOTH actual ARQ cron/consumer
   processes and bot, exact once-identified migration step, coordinated new
   writers→reader→static→all checks→gate opening, preserved volumes/assets/old
   frontend contracts and047 recovery. No zero downtime/update-loss claim.
5. **D5:** approve the minimal private role/nonce/build/schema lifecycle probe and
   per-role native ARQ health keys/5s interval (diagnostics only),120s bounded
   read-only smoke. Existing /health/worker exit0 are insufficient; no new
   external jobs/public auth surface or mobile/e2e readiness claim.
6. **D6:** approve explicit compatible app/static rollback with expanded schema,
  048 metadata taint/reset-before-re-enable, unknown/incompatible states HOLD,
   no automatic DB restore/downgrade; first unmanaged target requires reviewed
   adoption/forward-only decision.0127/0128/independent0129 remain separate.

Request approve/revise these exact choices and the future touch/test boundary,
not permission for production deployment. Phase1 stops at this gate: CLAIMED,
DRAFT PR, PROPOSED ADR049. No submit/in_review/done/validated_head_sha, no product
implementation, new DDL/tests or helper execution. Production release/migration
always needs a new explicit owner instruction plus a fresh verified manual dump.


## Phase2 binding refinements

Typed closed payload/manifest/plan/backup/verification receipts; actual artifact
receipt binds source/release/payload/archive/index/platform/profile/control source
and observed results. Candidate PR artifact verification is synthetic-only; apply
requires separately approved merged source. Source checks never depend on their
own unfinished release-contract check. No shipping skip/force/test-mode bypass.
Managed diagnostics have inactive defaults for dev/test, preserve cron/consumer
roles and all delivery parameters. Nginx private probes use loopback/unix only,
with no public header/query escape. Owner/children/migrations remain run-owned
across lost client replies; no timeout frees a live operation.048 taint survives
runs and original recovery backup is never replaced by renewal. All tests use
own bounded synthetic resources; low-space is injected/measured on small isolated
resources, never shared exhaustion. Task/review's permitted touch list governs.


### Q114-06 private inspection refinement (accepted-design, implementation pending review)

[Binding decision](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7621304313).
Same inspect/schema/reset/dump CLI; only inspect uses a stdlib-light entry and
per-container private nonblocking fd flock before importing async dependencies.
Explicit complete managed env permits starting without dependency imports when
the marker is confirmed absent; partial env retains Settings/dotenv resolution.
Closed exit1 starting/busy certify no full observation; exit1 managed_probe means
known transient dependency failure. Identity/schema/process/key/config/unsafe-lock/
unknown/protocol contradictions return exact managed_probe with fatal exit2.
No raw exception, SQL or environment data enters IPC. Parent and lock must remain
owned/private regular single-link entries; pathname and fd dev/inode are checked
after acquisition and again before output. Noninheritable fds close on exit/cancel;
no stealing, unlinking, chmod/adoption, positive cache or diagnostic bypass.

Each controller call has original t0+min(caller budget,120s), preserving10/30s
callers. Per role, reserve before dispatch; maximum3 FULL executions TOTAL across
both frames, including success/failure/timeout/unknown transport outcome. Only
certified starting/busy exempts its own reservation. At3 incomplete, stop without
a fourth normal inspect. Hold first completed role samples only as comparison
baseline while other roles start. Renew all roles with new uncached observations
inside min(original deadline,complete first frame+20s), including6.1s TTL wait.
Independent roles may be observed concurrently; one role remains serialized by
its own flock, with unchanged role resources/ARQ concurrency/health cadence.
Exec cap10s and metadata calls clamp remaining time; reject late output/parse.
Role/container/runtime/PID/start/nonce/key changes are fatal, not a new window.
Docker health uses the same fd gate, never contributes free positive proof.
CLI timeout does not establish remote exit or released lock. Failure diagnostics
use bounded own logs/marker/container metadata only, never another full probe.


### Q114-07 localized chart import refinement (accepted-design, implementation pending review)

[Decision](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7624263653).
Only charts.py lazily initializes Matplotlib/Agg/pyplot/DateFormatter inside its
existing single to_thread render closure; normal and existing fallback stay in
that same thread, with cleanup only of figures owned by that call. Public API,
series/padding/days/layout/fonts/DPI/PNG/caption/eligibility and actual task/cron/
60s budget remain. No new rendering executor/concurrency/cache env/warmup/assets/
dependencies/resource policy. Async cancellation propagates; it does not prove
thread death or permit a late send. This is not a new thread-safety guarantee.

Fresh-process actual WorkerSettings/functions/cron/no-channel/no-bot tests guard
against eager Matplotlib import; real decoded PNG/thread/Agg/normal/fallback/
cancellation/send/error controls preserve behavior. The owned artifact rehearsal
has a mandatory FIRST actual existing daily_graph_report ARQ job on a fresh helper
under the same0.25CPU/384MiB/PIDs128/health/filesystem policy. All real registered
functions/cron and default queue remain; empty fresh Redis before any business
fixture, one oldest unique job and one-job burst bound. Collection, first import/
font setup/render/controlled typed Bot.send_photo must fit the actual60s job budget.
A real decoded normal PNG + exact expected send + completed job and no task/worker
error are required; ARQ complete/None alone cannot pass. Record measured elapsed,
PNG hash/bytes/dimensions, outcome and observed container caps. Failure returns for
a decision before changing caps/cache/timeouts.

Only this NEW own sandbox prepares the candidate immutable cache/known image
before the helper; no shipping Target/source/backup/plan gate is bypassed, no Run
STAGED/ACTIVE/Verification is invented. Later Native.stage re-attests those exact
known bytes rather than repeating an OCI import. Helper identity is durable before
create; successful stopped helper removed by its acknowledged exact ID before
later helpers, retaining max16containers/max4runs. Uncertain failure is reported,
not assumed stopped. Both genuine A(code)/B(docs) snapshots must contain revised
probe+lazy charts; full unchanged native protocol/code/final CI/review still gate.

### Q152-CI-01: owned cold-chart command window (accepted exception)

[Decision2026-12-14](https://github.com/nmetluk/whois-watcher/issues/123#issuecomment-7683831902)
permits a named135s bound only for `OwnedSandbox.first_chart` passing the
`chart_first` command to `Runner.execute` in the isolated artifact rehearsal.
It is one command window, not a fresh135s per stage or retry: cold container
startup, the existing ARQ job and confirmed command exit must fit together.
The ARQ job still has60s for collection/first imports/font initialization/render/
controlled real send. Generic Runner, readiness/smoke120/10/20/3FULL, other helper
operation bounds, total CI60/55min and CPU/memory/Pids/ownership remain unchanged.

Two d9712f3 runs had valid PNG/final records and loop closure but no confirmed
exit at120s. Four other runs observed5.295/6.134/7.073/8.747s from loop closure to
controller acknowledgement; one later failed elsewhere. These are measurements,
not minimums/SLA or proof of the particular process/thread/Compose delay. The
135s bound is an approved experiment in bounded waiting, not a claim that the
cause is fixed or related to orjson. Record actual acknowledgement time and
whether it exceeded120s; success before120s does not exercise the extra15s.

Success still requires Runner acknowledgement, the exact owned stopped helper
with exit0, original job/PNG/send/identity/caps checks and removal of only that
confirmed ID. A valid final record or loop_closed alone cannot pass. No ack at135s
remains native_outcome_unknown, without inferred exit/kill/adoption/replay. Both
genuine source snapshots must contain the same revised cap and accepted probe
observations. Full unchanged native/code/final CI gates implementation acceptance;
a further135s failure returns measured stages/outcome for a new decision.

### Q114-08: closed fresh-owned runtime/helper CPU allocation

[Decision](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7627849802)
permits only newly allocated OwnedSandbox long-lived bot/worker/scheduler0.40CPU
each (actual NanoCpus400000000),384MiB/Pids128 unchanged. No live update/adoption,
shipping Target/operator Compose or runner/daemon/cgroup policy change. The normal
Native adapter retains its same compose compilation/validation and argv.

All separately-created helper containers remain explicit0.25CPU/384MiB/Pids128:
chart, manual backup/dump, migration/schema/reset and baseline round-trip. A private
owned adapter selects the closed helper configuration only after matching the
fresh in-memory allocation to its persisted owner/root/network IDs/nginx/run IDs,
private root, target/store and unchanged compiled full configuration. Unknown or
changed context fails closed. Helpers copy that same configuration, changing only
the three role CPU entries to0.25 before the same sealed image override; other
services, identities, mounts, env, networks and caps remain. No manifest-controlled
flag/public resource override or fallback. Lost-ack rehearsal actors retain this
same bound adapter. Actual helper caps and runtime caps are independently checked
from Docker metadata in every distinct creation/observation path.

Exec inspectors/continuity/metadata stay processes inside existing role/data
containers and share their quota; there is no separate per-exec0.25 guarantee or
new cgroup/pool/container. Original120/10/smaller callers, single20s renewal
including TTLwait,3FULL total perrole, lock/identity/health predicates are unchanged.
First cold chart remains0.25/60s and its acknowledged stopped helper is removed
before normal roles. Both genuine revised-source images and the complete native
matrix/code/final CI remain mandatory; allocation is not itself a measured fix.

Accounting: steady configured sum3x0.40+PG0.50+Redis0.10+Nginx0.10=1.90CPU;
existing single concurrent backup helper adds0.25, giving configured2.15CPU.
The exact per-container approval includes that existing bounded overlap, not new
helper counts/concurrency or a new global budget. Native phase metadata records
actual running container IDs/quotas plus the observed helper, not a steady sum
presented as peak. Existing runner-unit CPUQuota200%/MemoryMax6G/TasksMax2048 and
controller limits remain. Source does not prove Docker container ancestry under
that unit, so no combined host-wide2CPU hard ceiling or CPU SLA is claimed.

### Q114-09 resident FULL refinement (accepted-design, implementation pending review)

[Decision](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7630239268)
supersedes only Q6 FULL lock location/lifecycle. The same external CLI reads the
same managed configuration, but performs FULL over the existing role's private
Unix listener. Complete explicit environment uses only stdlib; partial environment
retains Settings/dotenv resolution for configuration, never a cold FULL fallback.
Schema/reset/dump remain standalone. Every FULL freshly reads Manifest/Marker/
process identity, uses the existing repository/get_session with a NEW session on
the borrowed role engine, checks Redis PING/PTTL and bot loopback HTTP. It neither
caches observations nor disposes/replaces the shared engine/sessionmaker.

Wire v1 is one request per connection, a four-byte network-order length followed
by strict JSON1..4096 bytes in each direction. Closed request keys are version,
method=inspect, requestId (fresh32hex), deadline_ns, budget_ms and identity. Closed
identity has role/pid/start/nonce/source/payload/release/health_key; the latter is
null for bot or the exact instance health key. Closed reply is version/requestId/
status/body, echo-bound to the request and original ProbeSnapshot/ProbeNegative.
Duplicate/extra keys, bool integers, wrong types, versions, methods, status-body
mismatches, bad identity, trailing data and missing EOF fail closed. Client sends
frame then write-half-close; server requires EOF before FULL, replies once/closes;
client requires reply EOF. No replay/reconnect/capacity-busy outcome is invented.

Absolute deadline_ns is on the SAME Linux monotonic_ns clock and includes all
client configuration/lock/connect/read/parse/output work; budget_ms1..10000 cannot
extend it. Server uses min(accept+10s,client deadline), including framing, work,
send and cleanup initiation, with no phase reset or late positive. Native original
120s/smaller callers/10s clamp/one20s renewal including TTLwait/3FULL total remain.
Only actual missing marker or valid fd conflict certifies starting/busy; malformed,
overflow, transport, expired or uncertain work remains charged/fatal as before.

The client validates/releases the SAME .probe.lock cheap precheck before IPC.
The role also pins an UNLOCKED FD of that same file for its listener lifetime;
its parent/metadata/inode checks precede admission and every positive send. A
replacement file, even owned regular0600, cannot open a second FULL while the
original inode remains locked. This is inode identity retention, not another
lock/file, flock or open-description/FD handoff. Each FULL still independently
opens/acquires the authoritative same-file fd and owns it through actual cleanup.
Server independently acquires and owns its authoritative noninherited fd through
actual work, strict result/send and SQL/session/Redis/HTTP cleanup AND already
running to_thread completion. A cancelled asyncio await/future is not thread death.
Probe-local strong Work/thread tickets retain the independent real-completion
event, task, handler slot and fd; uncertain join retains UNKNOWN/no new FULL, never
force-unlocks or disposes the role engine. No new executor/pool/SQL/parser change.
At most two live handler slots are reserved synchronously BEFORE scheduling tasks;
backlog2/one FULL/no FULL queue, including framing/EOF/cleanup lifetime. Overflow
closes without granting a free busy. The same gate also governs Docker health.

Private fixed inspect.sock is bound without unlink/adoption in the validated
private parent, mode0600, socket path inode distinct from FD inode. Linux
SO_PEERCRED binds UID/server PID plus /proc start; server checks same-UID kernel
peer and its OWN captured instance tuple. Socket/marker/parent/lock inode and
metadata checks reject replacements, even matching JSON. This is diagnostic
ownership, not a new same-UID or runner security boundary. No stale unlink/path
fallback/SCM_RIGHTS/lock transfer. The typed aiohttp/ARQ owner captures its handle
before first startup await; listener precedes atomic no-replacement marker
publication, and no FULL is accepted before its exact publication inode exists.
Shutdown marks closing, removes its exact marker, stops accepts, cancels and
actually joins owned work, unlinks only its exact socket, then permits ordinary
owner resource disposal. Partial startup cancellation joins late publication
threads before exact cleanup; uncertainty retains/reports ownership. Unmanaged
configuration and admin eligibility remain unchanged, including both ARQ roles.
The managed aiohttp shutdown join is registered before SimpleRequestHandler's
Bot-session close and setup_application's Dispatcher/FSM callbacks, not merely
before the application's last dispose_engine call. UNKNOWN prevents that entire
later chain; unmanaged callback ordering remains the original ordering.

Linux actual CLI/listener/PG/Redis/process/thread/slot/path/deadline/mutation
components precede heavy native proof. Both genuine revised A/B images must own
this listener; no test-only server/cache/source replacement mounts. Existing
OCI/Compose/Nginx/schema/047/048/recovery/rollback/actualcaps/cold-chart0.25/60s and
full code/final CI gates remain. Local macOS kernel doubles are not Linux proof;
historical db6a UNKNOWN is not resolved by another run's successful cleanup.

### Q114-10 CI-only total window (accepted-design, implementation pending review)

[Decision](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7635486694)
supersedes historical Q4 total CI timing only: Release contract hard50min and
work_budget default45min. Work includes bootstrap/download/build/tests. The
50−45 gap is NOMINAL; setup/controller startup reduces it, not a minimum reserve.
Record setup/work/signal-or-no-signal/cleanup/exit/job completion before hard bound.
Existing timer/signal restore/guardian/pidfd/namespace/tracking-ID cleanup and
bounded0.03s behavior controls stay. No other job/resource/pin/operation/probe/HTTP/
TTL/cold-chart bound, cache, parallelism, artifact trust or shipping policy changes.
Both full lost-ack/recovery/rollback/047/048/roles/smoke/continuity paths remain
mandatory with real revised paired artifacts. No claim that45min guarantees fit.

Owned Nginx projects the SAME documented URI cache-control map/header always, so
the real unchanged401 JSON carries the already-required API no-store rule. This
fix changes no product auth/normal host Nginx/Target or strict smoke predicate.
Previous277/native public_auth failure was natural, not a controller timeout;
the window change itself does not fix that defect or prove native acceptance.

### Q114-11 consumer/CI entry refinement (accepted-design, implementation pending review)

[Explicit decision](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7637552254):
actual intent consumer defers SAME lookup import until successful existing SQL
Receipt claim; no protocol/policy/registration/30s consume/20s nested change.
CI entry explicitly owns INT/TERM, restores handlers and defers repeated cleanup
cancellation without success/replay/detach. Existing timer/pidfd/exact identity/
waits/resources remain; component actual entry/child/signal controls precede app
builds. No deliberate heavy cancel experiment/queued-intent absence assumption.
Historical db6a and253d75f cancellations remain separately UNKNOWN; component
proof does not certify GitHub cleanup/SIGKILL survival. [Implementation evidence](sessions/2026-12-12_task-0114-consumer-signals.md).

### Q114-12 CI window/live progress refinement (accepted-design, implementation pending review)

[Decision](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7641711659)
supersedes historical Q4/Q10 total windows: only Release contract hard60/work55.
Work includes all bootstrap/download/build/tests; nominal5min is reduced by setup,
not a minimum cleanup reserve or guaranteed fit. Every smaller deadline, resource,
transport/ARQ connection policy and full BOTH-scenario native proof stays unchanged.
The SAME pytest child uses `-u` and `--capture=tee-sys`, preserving strict warnings,
full reports and error exits. Python sys streams are captured and forwarded; this
is not arbitrary descriptor/grandchild/lossless logging. Existing explicit capture,
privacy/byte/file caps remain. Console stages never replace durable release proofs.
Actual-entry live marker-before-parent-gate plus expected RuntimeError/exit1 must
pass in the cheap pre-app Linux controls, alongside all original signal/pidfd cases.
The prior e01 real45min cutoff establishes neither a native phase nor Redis repair;
historical db6a/253d75f cancellation UNKNOWNs remain separate. Full revised genuine
A/B artifacts and exact-head native/code/final CI are still mandatory.

### R114-01/02 D2/D6 safety correction (implementation awaiting review)

[Review6310138129](https://github.com/nmetluk/whois-watcher/pull/114#pullrequestreview-6310138129)
found concurrent ownership takeover and stale live-index acceptance despite the
native happy/recovery matrix passing. Target-local `ownership.guard` is one
persistent private regular inode, never unlinked during run unlock. Nonblocking
fd flock covers public apply preflight/plan/current/backup checks and all resume/
rollback reconciliation/claim/drive. Fresh Run must equal the supplied journal
record under exclusion; current/owner/process/daemon-child evidence is rechecked.
Loser fails without journal/target effects. Invalid guard metadata fails closed;
exact fd closes on exceptions/cancellation. Kernel exclusion is not durability:
the existing run/owner/children files still retain uncertainty after process death.
Readonly recover creates no guard, claims nothing and writes no journal. This is
the Linux target's existing exclusive-ownership contract, not a new control
transport/platform service or automatic stale-lock repair.

Smoke/gate_off recovery additionally observes the current local live index with
bounded bytes/exact expected size/hash/regular-file and inode consistency. Valid
old receipts plus healthy roles do not certify replaced/missing/unsafe live bytes.
Rejecting recovery neither replays static publish nor spends another HTTP/FULL
attempt; unchanged receipts, journal and owner remain intact. Terminal ACTIVE and
pending smoke/gate_off all require this current-pair evidence before acceptance/
unlock. Existing known-not-switched static classification and rollback's previous
index check stay. No resource/deadline/backup/source/schema/probe-policy expansion;
new concurrent-process and changed-live-index controls plus full CI are required.
