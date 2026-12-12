# Restore drill v1 — proposed contract (TASK-0127 phase1)

**PROPOSED, 2026-12-12. No implementation/production permission.**
Inspected main `0c85e946d690d6bb4eaf64a28d1870cbdfae4ee3`, after accepted0114.
[Task](../handoff/tasks/TASK-0127-backup-restore-drill.md),
[Issue115](https://github.com/nmetluk/whois-watcher/issues/115),
[ADR050](decisions.md#050-disposable-postgresql-restore-verification-task-0127).
One recommended variant below; approval of the concrete design and the explicit
admission gates in section8 is required before dependent implementation. This
file is a specification, not a runnable helper or evidence of actual restore.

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
