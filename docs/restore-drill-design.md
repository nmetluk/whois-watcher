# Restore drill v1 — accepted design (TASK-0127)

**Implementation accepted in main on 2026-12-13.** The design gate below records the earlier decision. [Implementation review](https://github.com/nmetluk/whois-watcher/pull/116#pullrequestreview-6315971590) · [Final CI](https://github.com/nmetluk/whois-watcher/actions/runs/49027405335).
[Gate6311607906](https://github.com/nmetluk/whois-watcher/pull/116#pullrequestreview-6311607906)
and [phase2 task](../handoff/tasks/TASK-0127-backup-restore-drill.md) authorize only
the bounded synthetic implementation. Production remains separately prohibited.
Inspected main `0c85e946d690d6bb4eaf64a28d1870cbdfae4ee3`, after accepted0114.
[Task](../handoff/tasks/TASK-0127-backup-restore-drill.md),
[Issue115](https://github.com/nmetluk/whois-watcher/issues/115),
[ADR050](decisions.md#050-disposable-postgresql-restore-verification-task-0127).
The gate accepts the specification with binding amendments in section9 below.
Those amendments supersede phase1 wording in sections2–8 where it differs.
Accepted design is not implementation acceptance or actual restore evidence.

## 1. Source inventory and trust boundary

| Tracked source | Actual contract / consequence |
| --- | --- |
| [backup_postgres.py](../src/tasks/backup_postgres.py) | Async `pg_dump -Fc -f final ww-TIMESTAMP.dump`; no partial→complete publication, content hash/DB identity/schema/oracle sidecar or rotation pin. rc0/minimum size/TOC means backup-readable, not restore-verified.600s dump wait/60s list wait; timeout comment does not terminate/join the child. CancelledError is not ordinary Exception; no durable completion is inferred. |
| [settings.py](../src/config/settings.py) | BACKUP_DIR=/backups, KEEP=36, MIN_BYTES=1024. No restore settings. No assumption that configured directories/credentials exist in production. |
| [arq_config.py](../src/tasks/arq_config.py), [worker.py](../src/worker.py) | Both roles use WorkerSettings; --scheduler is ignored. Both register the same cron/functions. Backup and hourly report minute0; global job_timeout60, keep_result0.600s inner backup bound is not an actual660s ARQ allowance. No cron-role redesign here. |
| [docker-compose.yml](../docker-compose.yml), [Dockerfile](../Dockerfile) | Worker/scheduler share ww_backups:/backups. PG16 client present; runtime install list has no OpenSSH client/server. No Docker socket supplied to application. Do not mount one for drill. |
| [hourly_ops_report.py](../src/tasks/hourly_ops_report.py), [alerts.py](../src/services/alerts.py) | ops:last_backup JSON expires7200s; no Redis value defaults to no data. send_ops is hourly/no dedup; critical/anomaly paths have Redis dedup. Existing raw backup error formatting is not new drill's error contract. |
| [ADR042](decisions.md#042-админops-слой-бекапы-отчёты-аудит-лог-v015), [0065](../handoff/tasks/TASK-0065-offsite-backup-hardening.md) | Source is custom archive, not extra gzip despite historical ADR wording. Local36 retention retained. Offsite/crypto/0065 nits are separate, not implemented or closed here. |
| [release design](release-design.md), [release_lib](../scripts/release_lib/), [operational repository](../src/db/repositories/release_operational.py) | Reuse identity, bounded framing, immutable hashes, atomic files, fd exclusion, PID/start/child barriers and exact-own cleanup. Release Backup/3600s/manual/original snapshot is a separate type. Existing profile digest covers047 tables and048 columns, not all application data. |
| [models](../src/db/models.py), [head migration](../migrations/versions/20261211_freshness.py) | Read-only `alembic heads`: exactly20261211_freshness.047 header/intents and048 five nullable columns already exist. No migration/new table proposed. |
| [backup tests](../tests/unit/test_backup_postgres_task.py), [ops tests](../tests/unit/test_hourly_ops_report.py), [native profile](../tests/release/test_native_profile.py) | Existing backup tests use subprocess doubles; list success is not restore.0114 real PG/migration/receipt matrix is preserved, not rebranded as this drill. |

This is source evidence, not a production inventory. No dump/restore/helper,
production/store access or resource experiment was run in phase1.
ADR050 was free in main and patches of open PR29/44/45/46/47/48/60 inspected
2026-12-12; historical049 introduction is design history, acceptance is task114.

## 2. Recommended execution model and closed interfaces (D2/D5)

Use the existing portable stdlib control + **fixed private Linux release agent**
transport, adding only closed drill operations; no second generic deployment
framework, SQL console, arbitrary command/DSN/target selection or Docker socket
in bot/worker. A thin default-off ARQ dispatcher uses async subprocess/streaming
SSH transport to the already separately provisioned managed host. Linux agent
alone owns its existing rootless Docker endpoint and creates the disposable PG.
Portable Windows/macOS/Linux control does not become a portable Linux executor.

Future interface names, not implemented commands:

| Fixed operation | Accepted input / effect |
| --- | --- |
| drill | v1/run32hex/registered targetId/producer manifest + bounded private archive/key frames; allocate only a new owned PG target |
| drill-status | v1/run32hex or latest; read-only journal/status, no restore or SQL probing |
| drill-retire | v1/run32hex/ack=reviewed; reconcile and remove only persisted exact-own resources after confirmed child exit; NEVER replay restore |

Use shared Record/unique-key JSON/framing/path/hash primitives, not Release Run,
Plan or Backup codecs. New closed DrillRun/DrillReceipt types have distinct
`kind=restore_drill_v1`; no caller can pass one to release apply/renewal.
The private operator-installed profile is fixed to a registered049 target and
agent source/hash/SSH host key/forced command. It adds approved PG image ID,
UID/GID, supported locale contract and private drill root. Not user/WebApp input.
Host path, Docker endpoint and source database connection are NOT request fields.
Partial/unknown profiles fail unavailable, never cold fallback/adoption.

SSH client/key mount is a **new requirement, not assumed present**: gateG1 in
section8 must precede runtime/Dockerfile/provisioning changes. No installer,
credential copying or new SSH daemon on an application container. A dedicated
forced-command key can invoke only these validated operations; no shell, forward,
agent/X11 forwarding, PTY or general release apply capability. Private host key
pin and key file remain outside git, never in receipts/argv/error strings.
Production installation/key provisioning requires separate owner authorization.

Admission uses existing049 source authorization and fd exclusion only to read a
stable managed source identity/current release, reject active release transition,
and bind the producer contract. It releases that exclusion before the lengthy
drill; a drill must not block emergency release for15min or alter release state.
Execution holds a separate persistent private drill fd guard throughout its
lifecycle. Concurrent cron/manual requests lose before target effects; Redis TTL
or ARQ uniqueness is not ownership. An unresolved previous UNKNOWN blocks a new
execution. Source can continue ordinary writes or later release after snapshot;
receipt certifies its archive snapshot, not an eternally current production pair.

Source authorization uses the same fail-closed six-check shipping policy as
[release admission](release-design.md): latest successful completed exact-SHA
GitHub Actions results for backend, WebApp build, browser scenarios, release
contract, restore drill contract and handoff validation. Missing historical browser
or restore results are a denial, not an exception for an older installed source.
Bounded complete pagination and source/merged-PR identity checks apply here too.
This authorization does not replace the separate archive/producer/profile/target
and exact-owned execution guards. Synthetic pre-merge artifact rehearsal remains
separate from authorizing an installed source for operational restore.

## 3. Completed archive and rotation-safe source (D1)

Do not infer completion from filename/mtime/legacy Redis ok or silently accept
old dumps. Introduce a versioned **hourly producer completion sidecar**, keeping
manual predeploy backup independent. With restore_drill_enabled=False there is
no new source oracle/snapshot workload, SSH attempt or restore. Atomic completion
and actual-child cleanup are explicit producer safety changes; enrichment is
opt-in, ineligible sidecars cannot pass drill selection. Necessary changes:

1. One random producer UUID; same-hour collisions cannot overwrite. Create only
   own private `.ww-TIMESTAMP-UUID.partial`, not a visible final candidate.
   Directory0700/files0600, regular/no symlink/hardlink, own UID; unsafe existing
   store is unavailable, not automatically chmod/chown/repaired.
2. A new repository-owned source snapshot context uses existing async engine/
   credentials, REPEATABLE READ READ ONLY and fixed table ACCESS SHARE locks
   (bounded lock wait5s). Capture identity/head/schema, export snapshot and keep
   the transaction open through one pg_dump and the source oracle. pg_dump uses
   that exported snapshot; normal application writes need not stop. Lock list is
   static, includes alembic_version; fresh post-check rejects concurrent schema
   drift rather than assigning new schema to old bytes. No new advisory-lock
   policy/migration coordination protocol is introduced.
3. Exactly one async pg_dump, custom format as before, and TOC gate. Stream file
   hash/size; source oracle below uses SAME exported snapshot. No second dump
   after an unknown first outcome. If enrichment cannot start, an ordinary dump
   may still be made ONCE with eligible=false; absent/failed oracle never becomes
   verified drill eligibility. Source schema drift/oracle limit leaves a readable
   ordinary backup but no eligible snapshot. Dump failure/unknown never publishes
   completed sidecar. Actual child terminate/wait on timeout/cancel; cancellation
   propagates after cleanup, no successful status or lingering overwrite.
4. Fsync archive, rename to `ww-TIMESTAMP-UUID.dump`, fsync directory; publish
   sidecar last by atomic rename+directory fsync. Sidecar is the completion marker.
   Crash between renames leaves an ineligible orphan, not a completed candidate.
5. Producer publication/rotation use one private inode flock. Exporter opens
   archive, manifest and oracle-key FDs together under shared exclusion, validates
   identity/length/hash then releases it. Reads use pinned FDs, no reopen by name;
   a normal rotation unlink after pin does not invalidate already opened bytes.
   Stream hashes/stat before/after detect rewrite/truncation; nlink1→0 from normal
   rotation is allowed after pin, rewriting an inode is not.
6. Keep36 newest completed archives by original completion/mtime ordering;
   remove matching sidecar/key only for that selected exact regular file under
   producer lock. No drill retention pin indefinitely blocks rotation. Partial/
   malformed/symlink/legacy entries are not silently promoted; orphan cleanup
   needs exact producer record, not prefix/age guessing. Existing retention count
   and ordinary ok=rc+size+TOC semantics remain; new `drill_eligible` is distinct.

Private closed source manifest (bounded64KiB): format/kind, producerUUID,
producer source SHA/release/runtime identity, registered source targetId,
source cluster system_identifier/database/PG16 version/encoding/locale,
startedAt/completedAt/snapshotTakenAt UTC, head/migration fingerprint,
operational profile digest/full schema signature, archive basename/size/SHA256/
TOC hash, oracle algorithm/version/keyId/per-table row counts+HMAC, eligible/error
code. HMAC key is a separate private0600 companion, never a public receipt/log.
No notes/domains/user IDs/WHOIS/contact/DSN/password in sidecar summaries or ops.
Missing/wrong/mutable/sourceGone/legacy manifest gives a truthful non-verified
result; no fallback to another candidate after target execution starts.

Select latest eligible completed snapshot, age<=26h, deterministic completion +
producerUUID tie-break. Reject future completion beyond explicit30s tolerance;
age uncertainty/clock contradiction is unavailable, not a fresh success.
`ops:last_backup.ok` stays a readable-dump status. A drill receipt cannot replace
fresh MANUAL release pg_dump/Backup049 age3600 or original recovery snapshot.

## 4. Fresh isolated destination and hard limits (D2/D3)

One PG16 container only per admitted drill. Exact immutable preloaded image ID
and its vendor/version/UID/GID/locale contract come from the approved private
profile. `--pull=never`; no tag-only authority/auto install/store change. Unknown
image/locale/capability fails closed before archive execution. CI may resolve the
existing PG16 fixture image once and record actual ID/version; floating fixture
tag is not a production pin. GateG2 must supply exact admitted metadata before
implementation uses new tooling/capabilities.

Create intent contains random name/run nonce, approved image ID, exact config
hash and expected UID/GID BEFORE Docker create. Persist returned exact CID and
validate actual image/config/labels before start. Lost create acknowledgement or
record-write failure means UNKNOWN/retain/report; no further start or discovery
by name/time/label/cardinality. No adoption of an existing container/volume.

Destination contract:

- network=`none`, zero published ports/extra networks; Unix socket only,
  listen_addresses empty. PostgreSQL container has no source PG/Redis/bot/WHOIS/
  Internet connectivity. No application/ARQ/scheduler process is launched.
- read-only root filesystem, user from approved non-root postgres UID/GID,
  cap-drop ALL, no-new-privileges, no host network/privilege/daemon socket/host
  credentials mounts; normal process sandbox. No shared source/data volume.
- New PGDATA tmpfs512MiB, socket tmpfs8MiB, /tmp16MiB; source archive is a
  separate exact-own read-only spool bind, never the source backup volume.
  Fresh random database/role/password, secret persisted0600 before start but
  absent from public journal/receipts/logs; sanitized exec env target-only.
- PG max_connections4/shared_buffers64MiB, fsync/synchronous_commit ON. V1 supports
  UTF8/libc and exact matching installed locale C, C.UTF-8 or en_US.utf8/provider
  version; unsupported aliases/provider/version are not silently normalized.
  No application extensions/jobs/network checks. Source/target system_identifiers MUST differ;
  target socket/database/role/containerId/run nonce must all agree before restore.
- Actual inspect must show CPU0.50/NanoCpus500000000, memory1GiB, Pids128 and the
  exact tmpfs/network/mount/security configuration. Requested argv is not proof.
  Unsupported rootless tmpfs/UID/security capabilities fail, no unsafe fallback.

Limits are small, explicit and may reject a real large archive honestly. No
promise they fit every portfolio: default input64MiB/source logical DB128MiB,
source+target oracle stream128MiB/1,000,000rows total, per-row1MiB; physical512MiB
PGDATA hard stop can still fail from expansion/WAL/indexes. No whole archive/
rowset in memory;64KiB chunks, bounded metadata. Over-limit is NOT verified.
Raising hard caps/new storage provider is another reviewed gate, not retry tuning.
Host spool hard byte cap64MiB (one execution), metadata cap1MiB per record;
free-space admission>=256MiB plus provider-confirmed private capacity. No shared
filesystem filling, new loop device/mount/privileged quota setup or host policy.

### Fixed deadlines and process lifecycle

New constants require G3 approval; current0114/ARQ global bounds stay unchanged.
Agent absolute900s includes receive/create/start/restore/checks/cleanup. Work
ends by840s, reserves at most60s bounded cleanup; each phase also min(remaining,
its cap): receive120/create30/start60/restore360/inspection120/status emit5.
No fresh full budget per poll/frame/reconnect; no guarantee the sum fits/SLA.
Producer absolute work600s includes snapshot/dump/hash/TOC/oracle; each old dump
600/list60 is also limited by remaining work, source oracle aggregate60s/query5s.
Source child cleanup60s, specific backup ARQ timeout660s ONLY after G3 approval.
Drill dispatcher specific timeout960s; global60 and every other function unchanged.

Async dispatcher owns one real SSH subprocess, drains bounded stderr concurrently,
streams private frames with backpressure and actual join on cancel/timeout.
Agent is stdlib fixed Linux control, borrowing proven049 atomic/hash/child/pidfd/
tracking primitives; no blocking DB calls in app event loop, no fork-from-thread
adapter. Every external child intent/barrier/PID+start is recorded before effects;
RUNNER_TRACKING_ID preserved unchanged where present, no other GH/token/SSH env
forwarding. No remote process death inferred from local SSH exit/deadline.

Cancel/signal/deadline stops only owned local child and proven exact destination
CID: stop10s, then exact-own kill/wait10s if needed, inspect stopped, remove that
CID without broad force/prune. Wait actual child exit and container outcome;
unknown/live/blocked cleanup keeps ownership/UNKNOWN, no detach-as-success.
SSH disconnect can leave unknown host progress; no automatic resend/restore.
Agent writes final receipt before emitting result; lost result is read via status.
Source file hashing uses an owned to_thread operation where needed: cancelling
its await is not actual thread completion; retain FDs/ownership through actual
join or record UNKNOWN, never close/reuse a still-owned descriptor.
Hard crash/SIGKILL may prevent cleanup; this is retained evidence, not a promise.

## 5. Restore and independent bounded oracle (D4)

Chosen operation: PG16 pg_restore to new destination via Unix socket, no-password
prompt/target-only secret env, custom archive, `--single-transaction`,
`--exit-on-error`, `--no-owner`, `--no-acl`, no parallel jobs, --clean/--create/
disable-triggers or source connection. Full archive, not table/data-only filters.
Restore rc0 alone is insufficient; COMMIT ambiguity remains UNKNOWN until actual
read-only destination observation, never replay. No Alembic upgrade/repair.

New connection after restore, default_transaction_read_only ON. A fixed
repository-owned RestoreInspectionRepository is the sole SQL/profile whitelist,
shared async source adapter / stdlib psql target adapter (like operational repo),
not caller SQL/DSN. Queries have statement/lock deadlines and bounded results.
Expected profile is versioned for exactly20261211_freshness. Phase2 synthetic
fresh baseline migrations derive and publish the full canonical catalog hash;
none is invented here without executing a new DB. Existing047/048 digest
`sha256:bdc0ec2d64e554dd61eb50458be22f54e1aa58a5f9d1633f2a1eb782621e659f`
remains required but is not advertised as a full-schema oracle.

Required evidence, all checks boolean/digests/counts, no raw row output:

1. Exactly one expected alembic_version row and all17 application tables plus
   alembic_version; columns/types/defaults/nullability/PK/UNIQUE/FK/CHECK/indexes,
   validation flags and allowed extensions match the compiled reference AND
   source snapshot signature. Canonical catalog records use semantic names and
   definitions, not cluster-local OIDs/relfilenodes/statistics. Source backup role
   must actually permit identity/full-row/snapshot reads (row_security=off); no
   silent privilege grant or partial RLS-filtered oracle. Owner/ACL/tablespace/global-role fidelity excluded
   explicitly because no-owner/no-acl is chosen. UTF8 and supported matching
   source/target locale/provider; unsupported head/profile/locale => not verified.
2. Exact snapshot table content oracle for users,user_domains,domain_group,
   user_domain_group,whois_cache,sent_notifications,domain_changes,system_events,
   audit_log,ssl_cache,dns_cache,email_intel_cache,email_deep_cache,wishlist,
   subdomain_enum_cache,whois_check_download_batches,whois_check_intents and
   alembic_version. Fixed column order + deterministic PK order (text PK C
   collation), UTC/ISO session settings. Stream PG16 COPY TO STDOUT of text
   row_to_json with binary framing, HMAC-SHA256 with private per-backup key;
   bytes hashed without lossy client JSON/float conversion. Count/digest match
   source oracle in SAME exported snapshot. Whole rowset is covered within caps,
   not a sample; exceeding a cap is not a successful partial proof. CI must cover
   numeric/arrays/JSONB/bytea/null/timestamp/Unicode representations.
3. All FK validation flags and indexed orphan/ownership checks: user_domains,
   groups,wishlist reference users; membership group.user_id==domain.user_id;
   intent exactly one tracked/wishlist owner, matching source kind, cache target
   and applicable stored registrable parent, no cross-user links. Full stream
   comparison also preserves original/parent identities without new network/PSL
   discovery. Sequence structure plus safe next-candidate high-water > restored
   MAX(id), read-only (no nextval/setval). Sequence values are non-MVCC: do NOT
   compare separately sampled source last_value as an exact snapshot datum.
4.047: existing state/outcome/finish/lease field contracts, nonnegative epochs/
   attempts, unique owner; composite batch id/size/ordinal relation, unique/ranged
   ordinal and persisted anchor/cursor/accepted/slot checks from models/migration.
   Do NOT require current intent row count==initial_count: deletion/retention can
   leave gaps. Expired leases are not corruption, no consumer/publisher launched.
   A completed receipt does not have to equal the cache's LATEST observation.
5.048: closed codes/required attempt/success presence and email pair checks from
   actual migration, timestamps and retained snapshots copied exactly. NULL legacy
   and partial/no_https remain legal; no backfill/reset/now stamps or chronological
   CHECK across clocks. Schema/data fidelity is not a claim that a cache is fresh.
6. Source preservation: source archive FD/hash unchanged and no source write
   path/DSN available to target. In quiescent synthetic proof, source data/catalog/
   sequences/backup files identical before/after. Live source normal concurrent
   writes after snapshot are legitimate, not something a drill can freeze or
   certify absent; receipt names snapshot time, not live equality/RPO0.

PG restore can execute source-superuser code: use only the trusted producer/
managed schema contract, but isolate even then. No source env/key/credentials or
network exposed to restored SQL. Extra unsupported schema/functions/extensions
are not silently restored as an approved app profile; resource/egress guards
remain mandatory, not a new general security boundary for a malicious host owner.

## 6. State, cleanup, receipts and truthful ops (D3/D5)

Fixed timeline (not a pluggable second release engine):

ADMITTED → RECEIVING → SOURCE_PINNED → ALLOCATING → ALLOCATED → STARTING →
RESTORING → INSPECTING → DATA_VERIFIED → CLEANING → VERIFIED.
Known failure/cancel → CLEANING → FAILED/CANCELLED only after confirmed cleanup;
ambiguous create/exec/commit/cleanup/owner loss → UNKNOWN. DATA_VERIFIED with
unknown cleanup is NOT VERIFIED. Last verified success advances only after the
actual data oracle AND proven cleanup; failure keeps previous success intact.

Atomic0600 journal under0700 private drill root records format/kind/run/sequence,
source manifest/hash/producer identity, owner PID/start, planned resource/config
nonce, confirmed CID/image, destination DB identity, child PID/start/outcome,
phase intent/observed result, UTC phase times, bounded error code, cleanup proof
and final receipt hash. Secrets (target password/oracle key) are separate0600
files, not journal/status/receipt fields. Fsync before effects, confirmed CID
before attached start, final receipt before last-success pointer. No TTL unlock.

Read-only status classifies dead owner/nonterminal evidence as UNKNOWN; it never
resumes/recreates resources. Explicit reviewed retire requires original exact CID
and matching nonce/image/config/empty owned work, actual children joined; only
then remove own CID/spool/private secret paths and record retirement. Recorded
ID absent is not a name replacement lookup. Lost CID/no exact record => retain/
report UNKNOWN, separate operator decision, no broad scan/prune/guess repair.

Final private receipt fields: format/kind/run/producer manifest+archive hashes,
source identity digest/head/snapshotTime, target cluster identity/CID/image,
reference profile/version, per-table counts/HMAC, invariant result codes,
started/finished/verifiedAt, termination+cleanup evidence/receipt digest. No raw
SQL/stderr/row/domain/note/contact/DSN/password/key. Retain terminal receipts30d/
max128 plus latest success receipt until replaced; unresolved UNKNOWN and its
private recovery material never age-pruned. Overflow/unavailable capacity blocks
new executions. Archive copy/key/password removed after known cleanup; source
36-file rotation remains independent. No DB table/Redis durability invention.

### Default-off periodic dispatcher and summary

Settings proposed: restore_drill_enabled=False; restore_drill_control_profile=None
(required private absolute profile only when enabled); restore_drill_hour_utc=2,
restore_drill_minute_utc=30 (daily), restore_drill_stale_after_seconds=129600(36h).
Limits fields (all names below have prefix `restore_drill_`; defaults and hard
v1 ceilings are identical unless noted):

| Field suffix | Default/ceiling |
| --- | --- |
| max_archive_bytes | 67108864 |
| max_source_db_bytes | 134217728 |
| max_oracle_bytes | 134217728 |
| max_oracle_rows | 1000000 |
| max_row_bytes | 1048576 |
| max_metadata_bytes | 65536 |
| max_diagnostic_bytes | 262144 (not oracle row stream) |
| source_max_age_seconds | 93600 |
| clock_skew_seconds | 30 |
| receive_timeout_seconds | 120 |
| restore_timeout_seconds | 360 |
| inspect_timeout_seconds | 120 |
| total_timeout_seconds | 900 |
| cleanup_timeout_seconds | 60 |
| source_timeout_seconds | 600 |

Hour/minute validated0..23/0..59, positive numeric limits, cross-field bounds
must leave the stated cleanup reserve. Settings stale-after129600 must exceed
schedule24h; no zero/negative cap or hidden override. Hard ceilings equal this v1 profile;
configuration can tighten, cannot silently raise resource/operation capabilities.

New registered function restore_drill default-off/no run_at_startup/no automatic
retries (max_tries1), per-function960s only underG3. Existing backup function660s
only underG3, all other job60/cron/consumer/delivery untouched. Both actual ARQ
roles may observe cron; deterministic daily admission ID and host fd journal
ensure one actual run, not queue dedup alone. Automatic run ID is the first32hex
of SHA256(profileId + UTC schedule day); random resource nonce is independent.
Repeated ID returns existing status only, even after known failure; a new manual
run requires explicit operator intent and no unresolved UNKNOWN. Same explicit run ID after lost ACK
permits status ONLY; a new request must not replay old UNKNOWN. Async typed
RestoreDrillService/dispatcher injected once in lifecycle, borrowed Redis/Bot,
no per-attempt pool. Thin imports when disabled preserve cold WorkerSettings.

Redis ops:restore_drill:v1 TTL172800 is telemetry, not ownership. Closed summary:
asOf/configured, lastDispatch(at/run/error), agentLastAttempt(at/run/state/error),
lastVerifiedSuccess(at/run/receiptHash)|null. Dispatch failure is NOT an invented
agent attempt. Hourly report reads cached value; when enabled it may refresh via
one fixed read-only agent-status call with total5s cap, never new restore/Docker/
SQL work. Missing/down/malformed/expired Redis or unreachable agent is unavailable;
known previous success can be displayed as historical, not a current green tick.
Agent journal survives Redis loss; next authenticated status refresh restores
known dates, no backfill from backup ok. Future/contradictory status clocks unknown.

Typed RU/EN t() line: disabled / never / running / verified age / failed(last
attempt + previous verified date) / UNKNOWN / unavailable / stale(>36h).
Last success and last attempt remain distinct. New restore error details use
closed classes only, never str(exc)/raw stderr/SQL/DSN or exception payload.
Drain/discard stdout/stderr with caps; query-row bytes go only to HMAC, never log.
AlertService dedup by stable error class/profile (existing dedup TTL), recovery
one summary; hourly no-dedup report stays hourly. No channel/bot => reporting no-op,
not execution proof or success. No general hourly stats/legacy0065 cleanup.

## 7. Primary documentation and scope of guarantees

[PG16 pg_dump](https://www.postgresql.org/docs/16/app-pgdump.html): one database,
custom archive and exported-snapshot support. [Snapshot synchronization](https://www.postgresql.org/docs/16/functions-admin.html#FUNCTIONS-SNAPSHOT-SYNCHRONIZATION):
exporter transaction remains open while importing snapshot. [PG16 pg_restore](https://www.postgresql.org/docs/16/app-pgrestore.html):
list is TOC; single-transaction implies exit-on-error and excludes parallel jobs;
no-owner/no-acl deliberately exclude role/grant restoration, and archive SQL can
execute source-superuser code. [COPY](https://www.postgresql.org/docs/16/sql-copy.html):
query-to-STDOUT supports bounded streaming; cross-version/architecture binary
portability is not promised, so versioned PG16 text-row oracle is tested explicitly.
These are protocol design inputs, not evidence that the proposed mechanism ran.

Verified means this identified archive restored application schema/data within
this supported profile/caps at a recorded time. Not physical/PITR/WAL/global-role/
ACL/tablespace/offsite/encryption/full production disaster recovery/RPO/RTO proof.
Actual production execution/data/access/adoption is separate authorization;
fresh manual predeploy backup/3600s/recovery snapshot049 remains mandatory.
Historical0114 cancellation/helper UNKNOWNs are neither probed nor cleaned here.

## 8. Exact decisions, future admission gates and touch/test matrix (D6)

Architect decision requested: approve D1 completed archive/shared snapshot/oracle
and explicit producer changes; D2 isolated host-agent PG16 model; D3 fixed
ownership/limits/UNKNOWN/retire; D4 exact bounded full-content+schema oracle;
D5 default-off schedule/status/privacy; D6 following prerequisites and proof plan.
No mutually exclusive alternative is delegated to implementation.

**G1 — transport/runtime gate before relevant edits.** Publish primary exact
OpenSSH-client package/source/engine/image metadata and forced-command/host-key/
private-key mount contract. Only needed client in paired runtime, async dispatcher
and closed existing-agent operation. No new SSH server/daemon/host policy/Docker
socket in app; missing prerequisite fails unavailable. Exact package pin is NOT
invented in phase1. Material tool conflict requires evidence + written decision
before change; no auto installer or fallback transport.

**G2 — image/resource capability gate before executable restore.** Publish exact
approved PG16 image digest/ID/vendor/UID/GID/locale/tool versions and prove on
fresh synthetic resources: network none/no ports/no source mounts/security flags,
actual0.50CPU/1GiB/Pids128/tmpfs512+8+16MiB, private spool caps, independent cluster.
No production probe/ad-hoc resource exhaustion/new provisioner/rootless daemon/
AppArmor/sysctl/store/privileged workaround. This is a requested new profile,
not inherited permission from0114 .40/.25 caps or proof of host-wide quotas.

**G3 — duration/CI gate before registrations/workflow edits.** Approve ONLY new
restore function960, existing backup specific660 with source total600/cleanup60,
new agent900 and listed lesser bounds; global ARQ60/0114 health/FULL/HTTP/TTL/job/
60-55/native matrix unchanged. One new Restore drill contract CI job hard30min/
work25min, same VDS/fork routing/permissions/concurrency/tracking/resource policy,
no deploy credentials/publish/privilege. Includes setup/source+destination/tests;
all sub-operations min(parent remaining), so no guarantee all maxima fit. Preserve
current release-contract job and its complete native matrix, not skip/replace it.
Existing control signal/ownership helpers may be reused, no new timer framework.

Proposed phase2 touch list (not permission before gate): backup_postgres + new
repository-owned snapshot/oracle adapter; restore dispatcher/service/types +
Settings/Limits/ARQ registration/lifecycle; fixed release-agent/transport closed
operation with narrow restore control module using049 primitives; hourly ops new
typed line/locales; explicitly approved Dockerfile client/profile/CI job; focused
unit/PG/native tests/docs. No models/migrations/new tables/locks/dependency refresh/
worker cron split/auth/rate/SDK/047/048 protocol change or0065 work.

| Future ordinary synthetic test | Positive + intended negative / sensitivity |
| --- | --- |
| Producer | Real PG16 dump and source oracle SAME snapshot; concurrent source writes still match snapshot. Crash/timeout/cancel before publish, hash/TOC/oracle fail, wrong schema, legacy/missing marker, partial path, collision; no false eligible/child leak. |
| Rotation | Export opens manifest/key/archive FDs, rotate unlinks after pin, copy remains exact; delete-before-pin/source rewrite/truncate/foreign hardlink/symlink rejected. Keep36 unchanged, no unsafe orphan/name guessing. |
| Target | Independent system_identifier, correct major/locale/image/UID; actual no-network/no-port/no-source mount/caps before restore. Wrong CID/name reuse/config/image/identity/source DSN injection rejected before first DB restore command. |
| Actual restore | New independent PG16 cluster, actual pg_restore, NEW connection, exact schema/content HMAC/count/FK/ownership/sequence/047+048 checks. Nonempty defaults/null/Unicode/JSONB/arrays/bytea, empty portfolio, all source scopes, original/parent rows, active/terminal intents/batch gaps, legacy/partial metadata. |
| Failure | Truncated/corrupt archive, unsupported head/catalog/locale, wrong oracle/key, count/hash mismatch, malformed completed lease/batch/user link, malicious extra schema. No implicit migrations/repair, no PII output, no false verified. |
| Lifecycle | True two processes/exclusive fd, actual child PID/start barrier; timeout/cancel during receive/create/restore/check/cleanup. Lost create/commit/cleanup ACK, dead owner/live child, record write failure; UNKNOWN/no automatic replay/TTL unlock/guess discovery. |
| Cleanup | Exact CID removal after child join, positive absent recorded ID; foreign/swapped ID or missing record never rm/stop/adopt. Actual owned resources removed, no --clean/prune/foreign volume mutation. |
| Status | Last verified success survives failure; Redis loss/down/malformed/stale, SSH loss and late results, no-channel, disabled; real RU/EN t() and bounded dedup. Logical success + cleanup unknown is not green. |
| Guard mutants | Remove completion/hash guard, target identity/namespace guard, fd exclusion, oracle comparison, cleanup confirmation or status freshness: each targeted test must fail on its intended invariant; restore mutants, publish none. |
| Regression | Full PG/Redis/backend/frontend/handoff/0114 native incl cold chart/current ownership/live index/047receipt/048 remains green. No old test removal/skip/xfail; source unchanged verified on quiescent synthetic fixture. |

Rollout: phase1 proposed docs only → written architect decision on D1–D6 and
G1–G3 → phase2 in same claim/branch/PR with bounded synthetic proofs → full code
CI/submit/status-final CI/review. Only then separate operator deployment/adoption
and fresh verified manual backup; enable false until private source/image/agent
contracts are actually provisioned and synthetic admission verified. Feature off
returns disabled; rollback disables dispatcher/summary while preserving archives,
manual049 receipts and unresolved journals, never deleting UNKNOWN by age.
0128/independent0129/0065/conditional143/147 stay separate and unassigned here.


## 9. Binding accepted-design gate amendments

The following phase1 review responses are accepted by the unified gate. Their
original pending/request language records review history, not a new permission
gate: the normative current authorization is TASK-0127 phase2 at main f126adf.
Actual capability/compatibility proofs are still required before restore; only
linux/amd64 native execution is admitted. No production enable/host edits.

### D1 — default-off, legacy0755 and ONE keep36 collection

Ordinary-store admission is separate from enrichment. An owned real directory with no group/other write, including0755, remains admissible for ordinary backup. Missing companions/private0700 metadata directory/disabled or unavailable enrichment must NOT stop ordinary backup. New own partial/archive files are0600 and atomically published; legacy files are not chmod/chown-repaired. Enrichment uses a separate owned0700 metadata directory and private0600 companion/key; its absence/unsafe permissions/unavailable snapshot yields a readable ordinary dump with drill_eligible=false, at most ONE pg_dump. No second fallback dump after an attempted/unknown dump. A missing sidecar means ineligible, not ordinary failure. Directory with group/other write, symlink/foreign owner remains unavailable without automatic repair.

There is exactly ONE ordinary rotation collection: owned, no-follow regular nlink1 archive files matching the closed legacy `ww-YYYYMMDD-HHMMSS.dump` OR new `ww-YYYYMMDD-HHMMSS-<32hex>.dump` names under the admitted ordinary directory. Include legacy (no sidecar), new noneligible and eligible archives together, regardless of optional enrichment companions. Keep36 by original descending mtime_ns, deterministic basename tie-break; no separate eligible36 bucket and no unlimited legacy exemption. Under producer/publication exclusion, pin/revalidate exact dev/inode/UID/type before removing selected archive. Safe legacy0644 may be rotated but is never drill-eligible; new archive0600 is required for eligibility. Symlink/hardlink/foreign/malformed names are excluded+retained/reported, not counted as safe candidates, followed or guessed-deleted. New partials are not final candidates. A final archive orphan after sidecar crash still enters the ordinary collection but remains ineligible. Optional matching companion/key disposal requires its exact validated producer/archive binding, safe private path/type/owner; absent companion is fine, unsafe/mismatched retained/reported. Rotation does not fail merely because enrichment is absent. Normal pinned export may survive unlink; no reopen by name. Required controls: off+owned0755 legacy, enabled-but-enrichment-unavailable one dump/ordinary ok, mixed eligible/noneligible/legacy >36, missing/unsafe/swapped companion, safe rotation versus unsafe-entry retain.

### D4 — `pg16-rowjson-copy-v1` bytes, not server defaults

Both SOURCE oracle connection (inside SAME exported snapshot) and TARGET NEW read-only connection explicitly SET/verify: client_encoding=UTF8, TimeZone=UTC, DateStyle='ISO, YMD', IntervalStyle=iso_8601, extra_float_digits=3, bytea_output=hex, lc_numeric=C, lc_monetary=C, lc_time=C, standard_conforming_strings=on, row_security=off. search_path is pg_catalog; all application objects fully qualified. Require matching exact server_version_num within PG16 and the approved source/target locale profile; unsupported version/type/profile is ineligible/not verified, no implicit conversion/fallback. No source defaults/session inheritance. No change to source database global settings.

The supported compiled schema has a literal ordered column list and ordered PK list for each of the18 relations (17 app + alembic_version); never SELECT*, catalog enumeration order or caller SQL. Future synthetic baseline publishes that exact profile and hash. Projection template is fixed `COPY (SELECT pg_catalog.row_to_json(r, false)::text FROM (SELECT <explicit columns> FROM public.<fixed table> ORDER BY <explicit PK components>) AS r) TO STDOUT (FORMAT binary)`. Every PK component is ascending NULLS FIRST, composite PK components in declared constraint order; text/varchar PK explicitly COLLATE pg_catalog."C", integer/UUID natural ordering. PK is unique/non-null so there are no unresolved ties. Column names/order and per-column SQL types/typmods are profile-bound. No per-row client JSON parsing or reserialization.

For each table, HMAC-SHA256(key, domainPrefix || u32be(tableIdByteLength) || UTF8(qualifiedTableId) || raw32byte(schemaProfileDigest) || exactCopyBytes), domainPrefix is ASCII `ww-restore-oracle/pg16-rowjson-copy-v1` followed by NUL. exactCopyBytes include the PostgreSQL binary COPY signature, zero flags/zero extension-length, each row's int16 field-count=1, int32 nonnegative UTF8 text length, row_to_json UTF8 bytes, and final int16=-1 trailer. No trailing bytes/extra fields/NULL top-level field/unknown flags/extensions; malformed lengths or unexpected framing fail. The COPY transport may split arbitrarily; network/client chunk boundaries do NOT enter HMAC. There is no second invented per-chunk frame or whole-rowset buffering. Row count is parsed tuple count; independent per-table count MUST equal manifest count. Empty table has valid header+trailer and count0/HMAC, not missing oracle.

Caps count actual COPY bytes including header/lengths/trailer, across all tables; row cap counts each row's field UTF8 bytes; total tuple count <=1m; per-row<=1MiB; total<=128MiB. Domain-prefix/profile bytes are fixed small metadata, bounded separately; not miscounted as row bytes. NULL columns become JSON null, empty string/array/object remain distinct; embedded controls/newlines/backslashes are escaped by row_to_json inside a length-delimited UTF8 field. Arrays preserve dimensional/order/null representation; JSONB uses that exact matched PostgreSQL version's JSON output, including numeric rendering; numeric scale/float round-trip representation and nonfinite JSON strings are hashed literally without Python float/Decimal conversions. Bytea is explicit hex; dates/timestamps/intervals use the fixed settings. Supported built-in type codec list/profile is closed; unknown custom types/domains/enums/output functions are unsupported, never str()/best-effort. Equality proves matching captured bytes in this defined profile, not a cross-version JSON canonicalization standard. Required future actual-PG controls: differing initial settings overridden identically, UTC/DST, composite/text-C ordering, Unicode/null/empty/control chars/JSONB key+numeric forms, arrays/bytea/floats/intervals where supported, empty table, one-byte/framing/count/type mismatch and cap boundaries. No new DB experiment now.

### G3 — actual direct AND cron route, pinned ARQ0.28

Proposed exact registrations: `_build_functions` replaces only bare backup with `func(backup_postgres, name="backup_postgres", timeout=660)` (preserve direct retry/keep-result inheritance), adds `func(restore_drill, name="restore_drill", timeout=960, max_tries=1)`; `_build_cron_jobs` adds `timeout=660` to existing named backup cron(minute={0}, all other scheduling/retry/result options unchanged), and new named restore cron at proposed02:30UTC/second0/current default microsecond, timeout=960/max_tries=1/run_at_startup=False. Same name/callable as direct route, existing queue/roles untouched; no scheduler split. Global WorkerSettings.job_timeout=60 and every unrelated Function/CronJob execution timeout/retries/schedules remain unchanged. Restore entry default-off and daily persistent run-id/ownership remain authoritative; ARQ uniqueness is not durability.

Read actual installed pinned source: worker.py builds functions with map(func,...), then updates with CronJobs by name; thus a same-name cron OVERWRITES direct Function, and run_job chooses function.timeout_s unless None. Both registrations must be configured and tests must inspect the EFFECTIVE Worker.functions mapping as well as both builder outputs, not merely a func wrapper. Both roles use same registry, retained deliberately.

One unavoidable upstream-derived metadata effect is explicit for architect/G3 decision: ARQ0.28 computes `in_progress_timeout_s=max(registered timeout)+10`, so registering960 gives970s marker TTL (previous unqualified60 gives70). This is not a change to unrelated jobs' execution timeout60, retry policy or SQL ADR047 lease/receipt protocol; no private ARQ override/reset is proposed. Please confirm this inherent TTL effect as part of the proposed registration gate rather than silently claiming every ARQ field unchanged.

Future controlled real-Redis/actual Worker test enqueues and executes both direct and actual cron-generated backup/restore entries using autospec short bounded payload doubles at the source boundary. A call-through spy at actual worker asyncio.wait_for asserts the supplied effective timeout660/960, then forwards SAME timeout to real wait_for and completes tiny work; no660/960s sleep, no replacing timeout by tiny test value, no fake Worker/result-only proof. Assert actual invocation/completion + metadata, run unrelated short control with supplied timeout60, keep original queue/retry/result semantics. Mutating only direct or only cron timeout must fail the corresponding registration/effective-path guard; actual >60 configured dispatch must not be inferred from constants alone. New restore func960/backup660/CI30-25 and all G1/G2 tools/resources remain requested, not approved by this response.


## Concrete metadata-only G1/G2 proposal (pending approval, no edits/execute)

### G1: Debian Bookworm OpenSSH client only

Tracked paired runtime is python:3.12-slim-bookworm, UID/GID1000 app, PG16 client already installed from PGDG; no OpenSSH client/server in current Dockerfile. Propose ONLY adding exact `openssh-client=1:9.2p1-2+deb12u10` to the existing runner apt install, --no-install-recommends, same signed Debian Bookworm repositories. No apt upgrade/new repository/new SSH server/runtime Python dependency/installer/service. Missing exact package or incompatible solver fails build; no range/latest fallback. Existing release source/artifact gates still resolve and seal actual Python base/image and runtime metadata; the default tag is not falsely called immutable.

Primary Debian package metadata: [package](https://packages.debian.org/bookworm/openssh-client), [amd64](https://packages.debian.org/bookworm/amd64/openssh-client/download), [arm64](https://packages.debian.org/bookworm/arm64/openssh-client/download). Version1:9.2p1-2+deb12u10, source openssh; amd64 size993532/SHA25642c250b8b9110382488c53c066a960bc564ddac2cb9e449f47b6cdbb5fc1cb60; arm64 size934580/SHA25672f7cb7eb432038a62cd89e0552b352a514e880fe3907e73dc50ca2ef6d088d7. Only HTML/metadata read, not downloaded/installed/executed deb. Declared dependencies include libc6>=2.36,libedit2,libfido2-1,libgssapi-krb5-2,libselinux1,libssl3>=3.0.19,passwd,zlib1g,adduser. This is not a tested solved runtime graph: future build must record actual apt dependency delta/version and demonstrate all existing runtime/transport contracts; unexpected runtime shared-library conflict returns to gate, no blind downgrade/override. No recommends xauth/askpass, no ssh-agent process.

Closed `RestoreControlProfileV1`: targetId, fixed registered SSH host/port/user, absolute0700 private directory with0600 identity file/known_hosts, exact expected Ed25519 host public-key SHA256 and agent code/release identity, fixed operation allowlist, PG descriptor profile below. Operator supplies actual host key/keypair privately; no invented production fingerprint. Missing/mismatched profile/file/permissions => unavailable before SSH. Runtime app1000 gets only dedicated read-only private key/known_hosts/profile mounts after separate operator permission; no source DB credential forwarding, agent/auth socket or parent HOME mount. Normal config/compose stays unchanged until such operator deployment; default-off requires none.

Proposed argv uses fixed /usr/bin/ssh, -F /dev/null, -T, BatchMode=yes, IdentitiesOnly=yes, IdentityAgent=none, PreferredAuthentications=publickey, PasswordAuthentication=no, KbdInteractiveAuthentication=no, StrictHostKeyChecking=yes, UserKnownHostsFile=<fixed file>, GlobalKnownHostsFile=/dev/null, UpdateHostKeys=no, VerifyHostKeyDNS=no, ClearAllForwardings=yes, ForwardAgent=no, ControlMaster=no, ControlPath=none, ProxyCommand=none, ProxyJump=none, PermitLocalCommand=no, ConnectTimeout=5, ConnectionAttempts=1; total5s status/parent remaining limits still dominate. No shell/config Include/Match/interactive fallback. Remote command is one fixed drill-agent entry, operation/payload only closed framed stdin, not arbitrary command interpolation. Existing already-provisioned host sshd gets a dedicated key restriction `restrict,command="<fixed entry>"`; entry ignores/rejects arbitrary SSH_ORIGINAL_COMMAND and accepts only drill/status/retire. No production host/user/authorized_keys change now or by automatic installer. [Primary client](https://man.openbsd.org/ssh_config), [authorized_keys restrictions](https://man.openbsd.org/sshd#AUTHORIZED_KEYS_FILE_FORMAT).

Before future gate acceptance: actual installed dpkg version/ssh -V on both build platforms, ssh -G effective fixed options, missing/unsafe key/known-host/wrong-host rejection before connect, bounded controlled existing local transport double (no live SSH), full runtime tests. Networked SSH server/host bootstrap is not smuggled into this proposal.

### G2: one exact PG16.16 Bookworm profile; unsupported source stays unsupported

Recommend Docker Official Image postgres16.16-bookworm, NOT changing existing app Compose postgres:16-alpine or current0114 fixture. Public registry metadata fetched with anonymous read-only manifest/config requests (<=1MiB/request); NO layers/pull/load/container/build/service/probe. Index digest sha256:cd0e9518bda5f2ea667ff84d22795d089720c883f288e215d97ce57437e8ef37. [Official manifest source](https://github.com/docker-library/official-images/blob/master/library/postgres) selects Dockerfile revision `ac9627dcf544a8454f212a12ddeebfcdc0803d3e`, [immutable Dockerfile](https://github.com/docker-library/postgres/blob/ac9627dcf544a8454f212a12ddeebfcdc0803d3e/16/bookworm/Dockerfile). Current index is metadata evidence, not the execution reference: per-platform exact direct manifest is mandatory below.

| Platform | Direct manifest (OCI) | Config SHA256 / bytes |
| --- | --- | --- |
| linux/amd64 | sha256:d755a91aff87574a57060f86ecc0d55f83ccb51ceec6ec6f904c1210d018d998 (3453 bytes) | sha256:76500a7555b1f245546af93974bb208366013cf537fa3038f0bdd493efe0c612 /10165 |
| linux/arm64/v8 | sha256:a5891b08b971e6763d167887261f5586089a91ca57443437ba73cfbf72ac7776 (3455 bytes) | sha256:7c95c8328f1eee2ceb332c907cdb390e0375ed12fe12d35d64a3a3a124bcec66 /10179 |

Raw config bytes independently fetched and hash/size matched to descriptors on BOTH architectures; initial CDN config timeouts were retried only as bounded metadata reads, not a permission/tool fallback. Config Env says PG_MAJOR16,PG_VERSION16.16-1.pgdg12+1,LANG=en_US.utf8,PGDATA=/var/lib/postgresql/data; Entrypoint docker-entrypoint.sh,Cmd postgres,StopSignal SIGINT, image ExposedPorts5432 and VOLUME data. These declarations do not imply actual published port/extra volume; proposed create MUST explicitly mount exact tmpfs over declared data path and publish none.

Pinned Dockerfile declares UID/GID999, Debian Bookworm/glibc, generated en_US.utf8, PostgreSQL package16.16-1.pgdg12+1 and PG16 bin PATH. Selected DB profile v1 is UTF8,locale=C/libc for the small initial supported synthetic profile, exact server_version_num160016, same source and destination; no alias/provider conversion. C.UTF-8/en_US profiles from original proposal remain unavailable until their exact provider-version match is admitted/proved; they are not silently claimed usable from ENV LANG. Actual libc package/pg_collation_actual_version/locale -a/postgres+initdb+pg_restore+psql --version must be captured in approved capability test before this profile can verify anything. Metadata alone does not establish those runtime results. Production current server/version/locale/image are UNKNOWN, not inspected: different source major/minor/provider/locale returns unsupported; no production image upgrade or switch to Bookworm is proposed. New restore-specific synthetic source may use this SAME immutable Bookworm image/C profile; whole existing0114 remains unchanged.

Explicit image admission: registered platform+direct manifest+config digest, approved existing daemon/store adapter docker-containerd-platform-manifest-v1; actual image.Id==Descriptor.digest==expected direct manifest runtime ID, config separately bound/verified using existing identity primitives, never OR config/manifest or tags. Unknown daemon/store/platform/missing image fail unavailable. Provisioning exact image on real host is separate operator action, no agent pull/registry fallback. Future CI may fetch only this admitted public fixture under its own existing endpoint/caps; no daemon/builder/provisioner change. Existing execution tooling is Docker/Compose/Python stdlib and tools shipped INSIDE this PG image, no new host PG/psql/SSHD.

Proposed fixed create runs non-root999:999 with read-only rootfs/cap-drop ALL/no-new-privileges/network none/zero ports/no extra network, exact own labels/nonce/CID, .50CPU/NanoCpus500000000,1GiB/Pids128; data tmpfs512MiB/socket8MiB/tmp16MiB owned999 mode0700 plus only the exact own sealed archive FILE mounted read-only. The target copy is sealed0444 under an agent-owned0700 host spool directory so999 can read that single bind without host chown or exposing the parent directory; original backup/key remain0600 and are never permission-changed/mounted. Verify file dev/inode/hash/nlink and parent0700 before bind; no whole spool directory mount. Only this owned-copy seal may change its mode; no ownership repair of existing stores. No anonymous volume, root entrypoint chown/gosu, host chown/sudo, shared backup/data mount or source credential. Explicit controlled init/start entry overrides stock root-init entrypoint: initdb as999 in fresh data, random DB/role/password, UTF8/C, local+host SCRAM, listen_addresses='', fixed private Unix socket, max_connections4/shared_buffers64MiB/fsync+sync_commit on. Secret bytes go stdin to one fixed owned writer producing0600 target tmpfs credentials/init pwfile as999, never argv/env/log; no user-supplied shell/script/path. Fixed tool argv only; credentials/spool removed only exact-own after actual child joins. Actual create/mount/network/caps/no anonymous volume/UID/init/tool/locale proof BEFORE restore. Missing capability fails, not a root/privileged/host-network/locale-relaxation fallback.

Future dedicated CI minimal extra resources are explicit, not inferred from runner-unit quota: one own synthetic SOURCE using same pinned PG image/.50CPU/512MiB/Pids128/data tmpfs256MiB and one above TARGET .50CPU/1GiB/Pids128, never multiple targets. Actual ARQ tests need one own Redis fixture at existing0114 .10CPU/64MiB/Pids128/maxmemory32MiB/no persistence/own tmpfs, closed recorded ID. No bot/scheduler/source network jobs. Per binding review7646790951, source/control use ONE new owned ordinary bridge (NOT internal-only+published ports) with random127.0.0.1 source/Redis bindings for host tests; target is NEVER a member and has no binding. Exact networks/CIDs recorded before attached start, only own cleanup. Proposed configured concurrent DB+Redis sum1.10CPU/1600MiB, not a host-wide hard guarantee; parent process/inherited runner limits unchanged. Full new job30/25 and target caps still REQUESTED G2/G3, no running experiment/new allocation occurred.

Minimal future diff for approval: exact SSH client Dockerfile line + typed default-off config/closed dispatcher/agent profile and repository oracle already described; isolated restore module using existing identity/journal/child primitives, fixed PG profile constants, bounded synthetic tests/new dedicated CI job. No ordinary application Compose resource/image/engine/locks/PG schema or runtime Python graph changes. Please approve/revise THIS G1/G2 package/profile/isolation proposal explicitly; metadata is not actual capability/security/full restore evidence.


## G1 primary client triage delta — limited residual decision requested

Read-only sources/metadata only; no install/build/SSH/PoC/probes/services/resource experiment/source edit/docs push. Exact Debian Bookworm u10 remains the single recommended MINIMAL variant, CONDITIONAL on architect accepting the explicit60002/negotiation residual below and future effective-option/profile tests. This is not a claim that u10 has zero advisories. No replacement repository/source build/mixed-distribution dependency graph is proposed silently.

[Current Debian source tracker](https://security-tracker.debian.org/tracker/source-package/openssh) marks u10 vulnerable for the open entries below; these package records are not incident counts or proofs of our path's exploitability. Use distro backports, not upstream version-number comparison alone. Five open2026 records concern ssh client code (60002,73282,106582,106583,106585); one older unimportant negotiation record14145 also applies to client analysis. Other listed components are separated below.

| Client record / primary affected→fixed evidence | Closed-path precondition and disposition |
| --- | --- |
| [CVE-2026-60002](https://security-tracker.debian.org/tracker/CVE-2026-60002): upstream<10.4; Debian unstable fixed1:10.4p1-1, bookwormu10 still vulnerable. [Upstream10.4](https://www.openssh.org/txt/release-10.4), [lifetime fix e8bdfb151a356d0171fea4194dd205fbb252be23](https://github.com/openssh/openssh-portable/commit/e8bdfb151a356d0171fea4194dd205fbb252be23) | Server changes host key during rekey after an initially authenticated connection. **NOT proven unreachable and NOT fixed by StrictHostKeyChecking=yes/pin/UpdateHostKeys=no.** Those prevent accepting an initially untrusted endpoint or automatic key learning, not rekey state lifetime. A compromised/malicious initially pinned server could still trigger the client path. Explicit residual requires architecture acceptance; short/deadlined sessions do not prevent server-initiated rekey. |
| [CVE-2026-73282](https://security-tracker.debian.org/tracker/CVE-2026-73282): upstream<10.5, unstable fixed1:10.5p1-1, u10 vulnerable; [upstream10.5](https://www.openssh.org/txt/release-10.5) | Needs remote-forward addition via local multiplexing socket while remote-forward open pending. Fixed argv/profile forbids remote/local/dynamic/tunnel forward flags, ClearAllForwardings=yes, ControlMaster=no/ControlPath=none/no mux socket. Feature precondition excluded by contract, enforcement pending ordinary argv/effective-config negative controls; no blanket package-fixed claim. |
| [CVE-2026-106582](https://security-tracker.debian.org/tracker/CVE-2026-106582): upstream<10.6 LZ77 shared-compression context; unstable fixed1:10.6p1-1, u10 vulnerable; [upstream10.6](https://www.openssh.org/txt/release-10.6) | Explicit **Compression=no**, no -C/config injection; fixed no multiplexing/forwarding single-command channel. Primary closure is no negotiated compression, not the weaker assertion that one channel is always safe. |
| [CVE-2026-106585](https://security-tracker.debian.org/tracker/CVE-2026-106585): upstream<10.6 decompression packet bound; unstable fixed1:10.6p1-1,u10 vulnerable; same upstream10.6 | Same explicit Compression=no excludes the required compressed-data path; future tests must preserve it. Byte/operation caps do not independently fix a native decompressor bug. |
| [CVE-2026-106583](https://security-tracker.debian.org/tracker/CVE-2026-106583): upstream<10.6 command-line username `$`/backslash into shell contexts, fixed10.6; u10 open in [source tracker](https://security-tracker.debian.org/tracker/source-package/openssh), [upstream10.6](https://www.openssh.org/txt/release-10.6) | Registered non-user-input endpoint, strict username/host/port types below; -F/dev/null, no ProxyCommand/ProxyJump/Match exec/LocalCommand and no shell interpolation. Excludes input/exec preconditions; not a claim arbitrary ssh CLI is safe. |
| [CVE-2020-14145](https://security-tracker.debian.org/tracker/CVE-2020-14145): Debian all current branches unimportant/unfixed, upstream does not plan full behavior change | Negotiation discloses information, principally useful for targeting first contact without cached host key. Required pinned known_hosts/strict rejection has NO trust-on-first-use, and fixed HostKeyAlgorithms=ssh-ed25519 avoids adaptive known-host ordering across algorithms. No promise of zero passive SSH fingerprinting/metadata disclosure; retain documented limited residual, no network PoC. |

**60002 source inference, not exploit proof:** V_9_2_P1 sshconnect2.c caches connection host/address/info pointers for verify_host_key_callback; ssh_login frees host after authentication, and a changed key does not take verify_host_key's cached-equal-key shortcut. The upstream fix duplicates/preserves connection state for callback lifetime. Neither this fix nor callback lifetime is controlled by options.update_hostkeys. [Original callback](https://github.com/openssh/openssh-portable/blob/V_9_2_P1/sshconnect2.c), [original login/verify path](https://github.com/openssh/openssh-portable/blob/V_9_2_P1/sshconnect.c), immutable fix above. Therefore I withdraw any interpretation of earlier pin/UpdateHostKeys requirements as complete60002 mitigation. They narrow trust to a pre-authorized server but do not patch memory safety. Endpoint/host-key compromise is an explicit reachable/unknown residual, not assumed impossible because endpoint is private.

Additional client-relevant resolved distro distinctions: [2026-35386](https://security-tracker.debian.org/tracker/CVE-2026-35386) username shell metacharacter fix IS backported in exactu10 (u9 affected), while2026-106583 later restriction remains open; keep validation anyway. [2025-26465](https://security-tracker.debian.org/tracker/CVE-2025-26465) VerifyHostKeyDNS fixedbookwormu5 and thereforeu10, also explicitly disabled here. [2026-55653](https://security-tracker.debian.org/tracker/CVE-2026-55653) DH-GEX FIPS-patch double-free is not affected in Debian/upstream (foreign FIPS patch absent), not a new u10 vulnerability. [2026-55654](https://security-tracker.debian.org/tracker/CVE-2026-55654) RedHat GSSAPI indicators patch likewise not affectedbookworm; do not infer safety from a coarse resolved table without this distinction. [Exact Debian patch series](https://sources.debian.org/patches/openssh/1:9.2p1-2%2Bdeb12u10/) remains source evidence; no locally patched client binary is proposed.

### Binding closed argv/profile delta

Add to G1 mandatory options: **Compression=no, GSSAPIAuthentication=no, GSSAPIKeyExchange=no (Debian extension), GSSAPIDelegateCredentials=no, HostbasedAuthentication=no, EnableSSHKeysign=no, HostKeyAlgorithms=ssh-ed25519, PubkeyAcceptedAlgorithms=ssh-ed25519, ForwardX11=no, Tunnel=no, RequestTTY=no, CanonicalizeHostname=no, KnownHostsCommand=none**. Keep prior publickey-only/no-agent/no-mux/no-forward/no-exec/DNS-off/pinned strict host options. Unsupported option fails unavailable, not silently omitted. Fixed SSH binary/argv, no -A/-X/-C/-M/-S/-O/-L/-R/-D/-W/-w flags, no certificate/PKCS11/FIDO helper or SFTP/SCP/ssh-keygen/ssh-add/agent invocation. Dedicated private Ed25519 key only. Parent env allowlist excludes SSH_AUTH_SOCK/Kerberos credentials/unrelated GH secrets; fixed config has no Includes/Match exec or LocalCommand. Future ssh -G checks run offline and assert effective options, not infer them from constants alone.

Endpoint syntax is CLOSED before first command: username ASCII `[a-z_][a-z0-9_-]{0,31}`, host a registered normalized ASCII DNS name with validated labels or parsed literal IP (no zones/URI/bracket or option injection/whitespace/control/%/$/backslash/shell chars), port strict integer1..65535/no bool. No username@host or ssh:// URI assembled from arbitrary text, no public API input. Use separate typed -l/-p and one validated host argv operand; reject leading-dash host/user. Command is literal fixed agent entry, not untrusted substitution. The hash of a private operator-owned profile identifies these fields and exact permitted operations, not a mutable user-supplied path. No new signing framework is proposed.

### Server/forced-command assumptions, not an installed host finding

No sshd/server is added to runtime. Existing production sshd/version/effective policy is UNKNOWN and was not probed. **Enable admission stays false/unavailable until separately authorized operator verifies** registered endpoint identity and exact server package/backport/effective account/authorized-key contract. The private key holder must only reach fixed agent drill/status/retire, no arbitrary command/subsystem/PTY/forward/tunnel/agent/X11. Require explicit effective account DisableForwarding=yes, PermitTunnel=no, AllowTcpForwarding=no, AllowStreamLocalForwarding=no, AllowAgentForwarding=no, X11Forwarding=no, PermitTTY=no, GSSAPIAuthentication=no plus fixed forced command, not `restrict` alone. Relevant existing-host package/backport/residual acceptance must be supplied, not guessed from a version banner. No automatic server upgrade/key install/host policy change is authorized by implementation approval.

Primary counterexamples make this distinction necessary: server [73283](https://security-tracker.debian.org/tracker/CVE-2026-73283) <10.5 and distinct [106586](https://security-tracker.debian.org/tracker/CVE-2026-106586) <10.6 show restrict/tunnel gaps; [59999](https://security-tracker.debian.org/tracker/CVE-2026-59999) <10.4 requires explicit PermitTunnel=no rather than relying solely on DisableForwarding; [106587](https://security-tracker.debian.org/tracker/CVE-2026-106587) <10.6 requires review of effective server disable/list values, no assertion client options alone patch server. Other open server records106553/106555 GSSAPI state,60000/60001 authentication behavior,59998 AD GSSAPI and123158 musl/Linux-server path are **not new app-client execution paths**, but are not waved away for an UNKNOWN production server. Operator gate must classify them for actual host before enabling. No general production security audit/update is performed here.

Not-invoked components: open sftp106552/59995,scp59996/2020-15778/2019-6110,agent73281,ssh-keygen106584; closed command protocol does not invoke those binaries/services even though client package ships some. Older server-only enumeration/OPIE/PAM/X11 records2016-20012/2018-15919/2008-3234/2007-2768/2007-2243 are not reclassified as new ssh-client flaws or tested/exploited here. They remain source-package inventory with actual host applicability to establish separately.

**One recommendation/request:** retain the exact minimal Bookworm u10 client ONLY with above enforced closed path and explicit architectural acceptance of60002 and limited negotiation/fingerprinting residual; default-off until actual endpoint package/policy/key and capability contracts verified under separate permission. Do not call graph/security clean, not a promise a malicious authenticated peer is safe. No supported patched Bookworm replacement has been established by this metadata pass; I do not silently add sid/trixie/backports or build upstream. If residual is unacceptable, stop this package path and return one exact patched-tool/runtime proposal before any code/tool change. Ordinary unit/typed argv/effective-config/privacy/lifecycle tests later, no exploit or external test now.

G3 matrix refinement accepted from7646635657 will be carried to eventual docs: actual unrelated Redis marker PTTL near970s with elapsed tolerance; normal real Worker finish clears marker; controlled own-worker loss stays non-success while marker remains, no970sleep/fake success/foreign key delete/force-reset. ADR047 SQL lease120 and receipt/epoch/reconcile are separate authoritative mechanisms; delayed ARQ marker expiry may affect recovery timing, absence/expiry never equals SQL completion or70s SLA. Both execution timeouts660/960+unrelated60 and actual effective direct/cron paths must be asserted. G2 source+Redis topology is ONE ordinary owned bridge/random loopback as corrected above; target none/zero ports/no membership, no change to0114/production.


Architect preliminary decisions now recorded: [D1/D4/G3](https://github.com/nmetluk/whois-watcher/issues/115#issuecomment-7646635657), [G2 topology/metadata](https://github.com/nmetluk/whois-watcher/issues/115#issuecomment-7646790951), [G1 residual decision](https://github.com/nmetluk/whois-watcher/issues/115#issuecomment-7646930840). G1-R01=60002 remains unpatched by pin/UpdateHostKeys; G1-R02=negotiation residual, not security-clean or proven unreachable. Preserve OS dependency delta/residual matrix for independent0129. Operator-controlled single registered049 endpoint only; host/server/key/policy actual admission separate/unavailable when unknown. Profile hash is private file identity, NOT a new signing framework. G2 v1 native execution/evidence only actual-tested linux/amd64; arm64 metadata confirmed but execution unproved, no new QEMU/binfmt/emulators/runners. G1/G2 numerical/profile decisions remain subject to the unified full gate/task; no phase2 before that written decision and completed c1 baseline. No more triage/new package variant required without material facts.

## Phase2 implementation notes (unreleased v1, still in review)

The approved phase2 gate above supersedes dated phase1 pending-gate notes. Current
code is not accepted implementation and the task remains claimed/draft.

The closed `drill` request carries a required `DrillBounds` record copied from
active Limits. Every field is positive and at most the approved v1 ceiling;
read-only/retire requests carry null bounds. These fields only tighten existing
byte/row/metadata/diagnostic/phase/total/cleanup/age limits, never select resource
shape, paths, SQL, commands or tools. The agent validates before allocation and
uses the same absolute total/work instants throughout. Source oracle eligibility
reserves half the combined source+target stream/row budget. No DB/schema change.

Before a mutation, the source dispatcher queries status for that exact run ID.
Any existing attempt, including FAILED/UNKNOWN, returns status without pinning or
transferring another archive. Failure/ambiguity of this read does not authorize a
mutation. The separate host fd guard/journal remains authoritative if contenders
race after an absent read. Automatic IDs bind profile+UTC day on both sides;
manual new IDs require explicit intent. Redis is disposable telemetry only.

Terminal metadata compaction uses a private typed exact-inode/hash intent,
written before any metadata unlink and resumed after interruption. It never
runs a process/Docker command or removes live resources. The terminal receipt
must already prove data/cleanup outcome; unknown entries, replacement inodes and
all nonterminal/UNKNOWN recovery material remain retained. Receipt age/count
retention remains distinct from ordinary36-file backup rotation.

G1 code adds only the approved exact apt line. Existing genuine A/B release
rehearsal additionally reads bounded dpkg/OS metadata from its already-owned bot
role and, when present, offline `ssh -V/-G` using null config/identity/known-host
paths. No SSH connection/key generation/new container or managed FULL probe.
The first pair intentionally has A before this single apt line and B after it,
so actual OS package delta can be recorded; later status/docs pairs may have
zero delta. A missing client in that before-image is not called client proof.
Candidate B must have exact u10 and effective closed options. This is not a
production endpoint admission or a security-clean verdict; G1-R01/R02 remain.

Catalog language-handler projection uses PG16 `lanplcallfoid`, not nonexistent
`lanhandler` ([primary PG16 catalog](https://www.postgresql.org/docs/16/catalog-pg-language.html)).
The exact compiled reference must still be captured from the approved own
PG16.16/C migrated baseline, never invented. Actual dump/restore/new-session
oracle/cleanup and the complete native negative matrix remain pending.


Catalog fidelity clarification from phase2 source review: the full column
section records visible ordinal order, names/types/defaults/nullability and all
existing fields. Physical pg_attribute.attnum holes after DROP COLUMN are not
logical dump identity: accepted20260530 migration drops is_wishlist, whereas
pg_dump recreates only visible columns. Catalog joins retain raw attnum; the
ordinal comparison preserves relative order and rejects reordered columns.
No actual schema/migration or serializer bytes change. The independently
captured reference must be recaptured on the approved fresh PG16.16/C baseline
when this query changes; neither a SOURCE-derived runtime reference nor a
manually invented replacement digest is allowed.

The normalized profile was subsequently captured from exact9ea99dabc753151853b3cddf6fba3e3b2ab1ccc1
approved fresh PG16.16/C migrations: catalog
`sha256:2e57bb06fb1d3d12668d877bfd5924f17e47acd8eb284d13870e7e661c7c1171`,
head20261211_freshness, unchanged migration fingerprintb3b73b... .
[Actual capture job](https://github.com/nmetluk/whois-watcher/actions/runs/48987944912/job/150675648447)
failed at the intended old compiled-reference comparison, with confirmed cleanup.
This is independent reference provenance, not successful restore/oracle proof.
The full compiled-reference roundtrip and all final checks remain mandatory.

D1/D5 implementation review clarifications (R127-01/02/03, no wire/schema change):
last-success is a pointer; target/profile come from its verified bound receipt.
One repeated run/receipt cannot have two verification instants across response/
saved telemetry; invalid data cannot supply a displayed verified date. Ordinary
backup readability is successful pg_restore-list exit plus nonempty TOC, not
restore success and not a drill diagnostic-size gate. TOC is hashed/counted
incrementally under the existing60s/source600s time bounds without retaining a
whole listing; absent total stdout cap is legal only with a sink. The drill
profile's TOC byte ceiling controls eligibility after ordinary readability.
All other byte/deadline/ownership/cancellation bounds remain unchanged.

PG16 logical-catalog implementation addendum: native c8 fresh-migration→dump→
restore exposed two byte-different deparser spellings with identical remaining
metadata: ck_intent_target nested immutable AND (131→129chars), and the fixed
severity partial-index varchar-array/text-array coercion (213→219). All FOUR
strings are bound to actual observed hashes/lengths in
[the structured fixture](../tests/fixtures/restore/pg16-definition-observations.json).
The literal profile canonicalizes only these exact forms at their exact two
object identities to the SOURCE spelling. All other fields/definitions remain
fully hashed, unknown forms reject; no general normalizer or new schema/ref
field. The compiled source signature is not rewritten from inference; actual
next Source capture must still equal2e57..., and actual full target/data oracle
must pass. Real-PG DDL reparse/semantic negative/truth-table controls accompany
this correction. Mechanism implementation remains under review, not accepted.
