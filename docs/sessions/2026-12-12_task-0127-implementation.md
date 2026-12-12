# TASK-0127 — phase2 implementation

## Review handoff — implementation code CI verified

Task **in_review**, PR116 **ready**, CLI submit completed2026-12-12 after ALL8
checks of published code/docs head
`3fcbd27415bc59197a956677550b7ad2a01f6af3` succeeded.
`validated_head_sha` remains that exact code head. This separate status/session
commit requires ALL exact-final checks after push; receipts/results are tracked
in the [canonical Issue evidence](https://github.com/nmetluk/whois-watcher/issues/115#issuecomment-7648490022)
and [PR116 checks](https://github.com/nmetluk/whois-watcher/pull/116/checks).
Do not repeat submit for the status SHA. No self merge/done/deploy.

[Code CI49008109180](https://github.com/nmetluk/whois-watcher/actions/runs/49008109180),
[Handoff49008109179](https://github.com/nmetluk/whois-watcher/actions/runs/49008109179),
[VDS49008109178](https://github.com/nmetluk/whois-watcher/actions/runs/49008109178).

| Exact-code gate | Actual result |
| --- | --- |
| Backend150740421359 | 2884passed/27dedicated-native skips589.21s; Ruff/Black/mypy217/PG/Redis/baseline migrations success |
| Frontend150740421511 | 25files/417tests; lint0/types/build/icons success |
| Restore150740421629 | 204passed396.32s, including TWO actual serial EMPTY/POPULATED native cases |
| Release150740421585 | 25native passed2955.51s, full unchanged two-loss/recovery/rollback/047/048/roles/smoke/continuity/OCI/readback/Compose/Nginx matrix |
| Handoff +3VDS smoke | All SUCCESS;8exact-head check-runs SUCCESS |

Actual corrected restore proof: Source STILL
`sha256:2e57bb06fb1d3d12668d877bfd5924f17e47acd8eb284d13870e7e661c7c1171`;
normalized target matches it twice in EACH case. The reference was not
rewritten to force acceptance. Actual custom dump SAME exported snapshot,
NEW independent pinned PG16.16/C cluster, actual pg_restore, NEWconnection full
18-relation schema/COPY-HMAC/count/FK/ownership/sequence/047+048 checks passed.
Nonempty case covers IDN/original+parent, Unicode/arrays/JSONB/70KiB row/null/
partial/no_https/legacy metadata/retention gap, and a real SOURCE commit AFTER
snapshot export/before dump. Archive correctly represents the older snapshot;
no RPO0 live-equality claim. Full SOURCE oracle/sequence and pinned archive
preservation checked after target cleanup; no application/network jobs run in
restored DB. Repeated run is status-only.

VERIFIED markers: empty18:13:11.738260UTC, populated18:16:14.249022UTC.
Own controller cleanup CONFIRMED18:16:33.406972UTC/controller exit
18:16:33.407294UTC. Release4pidfd descendants exited19:01:42.395279UTC,
normal controller exit19:01:42.969817UTC before hard60. No cancellation.
Duplicate pytest captured-output markers are not extra runs.

R127-01/02/03 addressed in publisheda0ac7a8 and actual Linux current checks:
real journal→RPC/frame after VERIFIED/next run/later failure; wire+Redis receipt
verification-date coherence and truthful RU/EN output; real public ordinary
backup/TOC>128 default-off succeeds independently of drill eligibility.
Corrupt archive/empty TOC/cancel/unknown cleanup remain controlled failures.
Scoped exact-pair normalization also passed ACTUAL PG DDL reparse equality,
raw-metadata difference, CHECK weakening/index-predicate negatives, null and
boundary truth tables, identity/form guards and malformed-shape rejection.
Definitions/flags outside the two proved pairs are checked unchanged.

Focused guard sensitivity is documented below: archive hash, target identity,
FD exclusion, full oracle, cleanup absence and status freshness; R127 wrong
pointer, three independent receipt-date guards, and ordinary-cap coupling.
All mutants were process-local, restored/no mutant source published. Frozen
3.11/3.12 unit/fresh signed strict-warnings histories remain below; Mac skips
are not Linux/native proof. This code's actual Linux/PG jobs are the authority.

Boundaries/limitations for review: default-off v1; actual native admission only
linux/amd64, arm64 metadata is not execution proof. Registered operator endpoint/
server/key/policy admission and production enable remain separately authorized.
Fresh verified MANUAL backup049/3600s gate remains mandatory before production
work. No production/user dump/live SSH/keys/host edits/production migration or
deploy performed. No schema/migrations/locks/override/auth/rate/SDK/assets or
unassigned tasks changed beyond this task's explicit touch list.

Exact G1 clientu10 and actual139→144 OS inventory/SSH-V/offline-G proof remain
below. G1-R01(CVE2026-60002)/R02(negotiation) are accepted unresolved residuals,
not security-clean; independent0129 must receive them. MarkerTTL970 for ALL
ARQ jobs (including default-off) remains the explicitly accepted upstream
coupling; global execution60/other schedules/queues/retries and047 lease120
unchanged. Known143/147 and frozen graphs preserved.

Historical db6a/253d75f UNKNOWNs are NOT closed by these later successful runs;
no guessed cleanup/adoption performed. Remaining decision: architect code
review/acceptance. ADR050 is accepted-design, not self-accepted implementation.

## Historical implementation checkpoints (preserved)

2026-12-12 Europe/Moscow. Same claim e42d3ae, branch task/0127-backup-restore-drill,
[draft PR116](https://github.com/nmetluk/whois-watcher/pull/116). Ordinary merge
approval main f126adfc2d66e45a483527812d52d10da762b162; claimed metadata preserved.
[Gate6311607906](https://github.com/nmetluk/whois-watcher/pull/116#pullrequestreview-6311607906).
Phase1 report preserved. ADR050/design accepted-design with all normative task/
Issue amendments; implementation not accepted. Frozen dependencies/hooks retained.

## Boundaries and plan

Implement producer safe ordinary/atomic/mixed keep36 and opt-in same-snapshot
repository oracle; closed portable control/private agent with exact owned PG
profile/child/journal/isolation/restore/new-session verification; typed async
source dispatcher/settings/limits/ARQ/ops. Actual approved synthetic capability
and migration baseline must supply catalog hash; do not invent one. Source and
target independent, no network jobs in restored DB. Preserve full0114 matrix.

G1 clientu10 G1-R01/02 are accepted residuals, not security-clean. G2 native
amd64 only; arm64 metadata is not execution proof. Explicit .50CPU/1GiB target,
source .50/512MiB and Redis .10/64MiB, Pids128; source/Redis own ordinary bridge
loopback, target none. G3 backup660/restore960/agent900/CI30-25 and all-jobs970
ARQmarker timing are explicit; ordinary execution60/SQL047lease120 remain distinct.

No production/real stores/dumps/SSH/server/key provisioning/host changes/schema/
migrations/other tasks. Historical0114 UNKNOWNs remain separate, not repaired.
No submit until complete implementation+full green code CI. Subsequent status
commit gets full exact-final checks without repeated submit/validated-head drift.

## Validation/evidence

Pending implementation; old c1 baseline2647/417/25native is not new restore proof.


### Local foundation checkpoint (not implementation acceptance)

Implemented bounded COPY-byte HMAC/parser/closed records, fixed repository SQL
projection/catalog/invariants, exported-snapshot repository, safe ordinary store/
optional private metadata/mixed keep collection and pin/rotation handling. Added
owned thread/task joins and async pre-exec child barrier/pidfd executor; shared
049 barrier/exclusion primitives extracted without changing release behavior.
Config defaults/caps and optional producer are local; task/agent/dispatcher/CI
integration still pending. No new resource allocation/services/DB/SSH execution.

Local Mac frozen3.12:29 targeted controls passed,5actual Linux pidfd controls
skipped honestly;24 existing release-state/thread controls passed. New typed
source modules pass targeted mypy/Ruff/Black. Linux producer tests and real
PG16.16 capability/migration catalog capture/restore are still pending. No
catalog digest invented, no restore_schema_profile.json accepted yet. This is a
local component checkpoint, not codeCI green/ready/submit/full feature proof.

### Native capability preparation checkpoint

Local frozen3.12:110 selected backup/oracle/transport/target-repository and
existing049 runtime/state tests passed. Full `mypy src`213 modules, `ruff check
src tests` and `black --check src tests`401 files passed. Fresh stdlib-only
private-control import passed. Linux pidfd/process execution remains pending CI.

Added the approved separate CI30/25 controller reusing existing signal/work-budget
and pidfd ownership primitives. This first native checkpoint only admits exact
PG16.16 image/readback, source/target non-root/C/resource/network capability and
captures the schema after actual fresh migrations. It does NOT implement or
certify the final restore matrix. Missing committed schema reference deliberately
fails after emitting `RESTORE_SCHEMA_CAPTURE`; that actual capture must be
inspected and committed before final oracle validation, never invented or taken
from arbitrary input. No feature readiness/submit claim at this checkpoint.

Default-off backup task now calls the typed producer, with ordinary fallback and
one dump, while the feature dispatcher/agent journal/ARQ/ops integration and full
real restore/adversarial matrix are still being implemented. New fixture is
CI-only and never imported by the shipping agent. Docker environment preserves
existing HOME/endpoint paths without reassignment or credential copying; SSH's
closed environment remains separate. No local Docker/PG/Redis/SSH was executed.

### Exact fbee2a6 first native result and next checkpoint

[CI48953571706](https://github.com/nmetluk/whois-watcher/actions/runs/48953571706),
exact `fbee2a64eeed9ac4fced23a7695bbb5c6f5ffa14`, completed without cancellation.
Backend2718passed/26dedicated-native skips654.39s; frontend417passed; full existing
[Release contract150566220833](https://github.com/nmetluk/whois-watcher/actions/runs/48953571706/job/150566220833)
25passed2706.00s, cleanup4pidfd exits09:27:08.998Z/controller exit09:27:09.556Z.
Handoff and all3 VDS smoke checks succeeded. Overall CI is FAILURE because the
new restore job failed, not green/ready/submit evidence.

[Restore drill150566221129](https://github.com/nmetluk/whois-watcher/actions/runs/48953571706/job/150566221129):
42pre-app/component tests passed; actual stock pinned PG16.16/C/nonroot999,
independent clusters, exact resources/mounts/target-none/source-owned-bridge/
loopback bindings/tools/graph admission passed. Source+target cleanup and parent
reconciliation were CONFIRMED, exit1. First failure before migrations/catalog
capture was strict Alembic `path_separator` DeprecationWarning. Fixed only the
fixture Config with `path_separator=os`; no warning filters/global Alembic config,
resources, tools or deadlines changed. No actual restore or catalog hash yet.

Next code checkpoint `c16365de6474b3b3ef2434b58d45366f7467f0cf` adds the private
journal/closed receipts, strict pipe/frame/source pin controls, typed response
binding, joined checkout/rollback/pool-return ownership and same-parent image
readback through recorded async CLI children. It does NOT finish the dispatcher/
agent operation routing/ARQ/ops integration or actual restore matrix. That new
readback path requires fresh native proof; old fbee capability evidence is not
transferred to changed code. CI guardian now binds source/target run identities
to the controller's actual job UUID and retains unknown preallocation children;
recorded cleanup cannot recreate missing child evidence. No guessed cleanup.

Source ordinary backup still accepts0755 and runs once; empty TOC rejects, and
an unknown companion blocks further enrichment while ordinary keep remains
usable. A regression was red before the orphan-admission guard and green after.
Source/target SQL shares literal fixed projections/settings. Catalog signatures
cover full structural sections and reject extra namespaces/types/casts/LO/RLS/
inheritance/auxiliary objects; SHA256 of each complete section keeps metadata
bounded without truncation. Uses [core PG16 sha256(bytea)](https://www.postgresql.org/docs/16/functions-binarystring.html),
not a new extension/schema. Actual migrated baseline must still capture the
committed reference. Source and target connection budgets/policy remain unchanged.

Local selected new/existing tests157passed/7Linux-only skips; full strict
mypy213, Ruff/Black and all-files hooks passed. Skips are not Mac/Linux proof. In-memory
mutations (no source-file edits) independently removed only response binding and
only child flock: their targeted tests failed for accepted wrong reply and two
concurrent OWNED entries respectively. Original positive controls pass. Full
final gates and all implementation work remain pending; CLAIMED/DRAFT maintained.

### Exact0239 result and lifecycle checkpoint

[CI48962438548](https://github.com/nmetluk/whois-watcher/actions/runs/48962438548),
exact0239c0eb43fe8bb9f25bdcf62b34f18e35bc0dda, completed without cancellation.
Backend/frontend succeeded. Release failed before builder/app with the unchanged
120s `tool_download_deadline`; no runtime verdict or increased bound. Restore
[150594505147](https://github.com/nmetluk/whois-watcher/actions/runs/48962438548/job/150594505147)
passed86 controls, then SOURCE host connection failed because initdb's default
HBA contains only loopback while Docker forwards through the owned bridge.
Fixture and controller cleanup both CONFIRMED. No schema capture/restore proof.

Code checkpoint ffce811 adds only the CI SOURCE's own database/user SCRAM rule
for directly connected interfaces (`samenet`), after exact owned-network check.
Shipping TARGET retains no host rule/listener/network. Also adds the fixed
source-authorization child, actual private journal last-attempt/physical identity,
and one restore lifecycle with shared deadlines, retained uncertain spool,
joined receive/cleanup and cancellation propagation. Container/repository boundary
unit doubles are autospec; actual journal/files/pipes run locally. Local selected
suite168passed/7Linux-only skips, strict mypy213 and hooks passed. This remains
incomplete: public operation routing, dispatcher/ARQ/ops wiring, compiled actual
catalog reference, actual dump/restore and the full native matrix are pending.
Task remains CLAIMED, PR DRAFT, no submit/validated head or production action.

### Exact729e52f result and next implementation pair

[CI48964323890](https://github.com/nmetluk/whois-watcher/actions/runs/48964323890)
completed normally: backend2775passed/26dedicated-native skips575.06s;
frontend417passed; old full Release25passed2792.69s,4pidfd exits at
11:26:51.993UTC. Overall FAILURE is the new Restore group only. No cancellation
or extra timeout/resource policy. Restore97passed then actual migrated PG16.16
catalog query failed: nonexistent `pg_language.lanhandler`. Both fixture and
parent cleanup CONFIRMED. No reference hash or restore proof was produced.
Fixed to actual PG16 `lanplcallfoid` per primary catalog; added real disposable
CI PostgreSQL query/extra-type rollback regression, not a string-only test.

Code A `6b564861f4aaa3e0e09d3900e293132de6198a38` connects closed private operation
routing, exact-run status-before-mutation dispatch, typed borrowed DI, joined
source pins/streams/cleanup, positive tightening-only wire bounds, terminal
metadata compaction intent, direct+cron660/960 registration, explicit970s marker
coupling controls and RU/EN timezone/privacy/dedup reporting. Real PG/Redis
normal-finish and own pidfd worker-loss/047lease120 tests are written but not yet
executed in current-code CI. Product/schema migrations/locks remain unchanged.

G1 after-pair B adds the single approved `openssh-client=1:9.2p1-2+deb12u10` line;
A intentionally lacks that line. Same existing two-bundle/role/lost-ack/recovery/
rollback/047/048 native matrix remains mandatory, with bounded read-only OS/dpkg/
offline client metadata from already-owned roles. No new helper container/FULL
probe/SSH connection or production keys. Actual dependency delta/pin/effective
options still require native evidence; known G1-R01/R02 explicitly remain open.

Local frozen3.12.13 full unit run with permitted own loopback sockets:
2587passed/29platform skips149.95s. Initial sandbox-limited run could not bind
sockets and is not correctness evidence. Subsequent targeted changed components:
174passed/7Linux-only skips, strict mypy217 and all-files hooks green. Separate
own frozen3.11.15 selected suite168passed/7Linux skips, fresh first signed typed
RequestKey strict-warning factories2passed. No skipped Mac/Linux control is
claimed as real pidfd/kernel proof. New schema capture/real restore/Redis fixture/
full matrix/G1 installed graph and final CI are still pending. CLAIMED/DRAFT;
no submit, validated head, merge, production data/access or deployment.

### Next local restore harness checkpoint (not native proof)

Exactfe40 CI48971476280 backend2820passed/26dedicated-native skips561.09s and
frontend417 passed. Restore138passed before `operational_profile`; actual fixed
catalog query now executes after fresh migrations. No catalog reference was
emitted yet. Both fixture and controller cleanup CONFIRMED. The initial Release
job failed at the unchanged120s tool download deadline before builder/app; after
workflow completion, the same SHA Release retry150627028233 was started. It is
not cancelled or treated as runtime success while still running.

The next local code preserves the unchanged049 PROFILE_QUERY/digest while
evaluating its deparser in its original public-visible context, then restores
the serializer's strict pg_catalog search_path. The pacing CHECK also contains
an interval constant: the metadata-only query explicitly uses original `postgres`
interval rendering, then restores COPY's required `iso_8601`. See primary
[PG16 IntervalStyle](https://www.postgresql.org/docs/16/runtime-config-client.html)
and [constraint deparsing](https://www.postgresql.org/docs/16/functions-info.html).
Neither COPY serialization nor049 signature is changed. This cause/fix needs actual
PG confirmation; the new integration regression uses the real migrated CI DB.
Independent schema capture is printed before subsequent compatibility controls,
so those failures cannot conceal its provenance. No hash is invented.

Added the approved own Redis fixture with persisted exact CID/network/image/
configuration and .10CPU/64MiB/Pids128/no persistence. Unknown or substituted
metadata never reaches removal; positive exact-owned cleanup and negative
foreign/ID/caps/ports/network/mount controls pass locally. Actual Redis admission
and real ARQ970s marker/normal-finish control are wired into the new native job,
not claimed as already executed. TARGET remains none/zero ports and is retired
before allocating the actual restore cluster.

The native round-trip harness now calls the real BackupProducer with actual
same-snapshot pinned PG16.16 tools through an explicit CI-only process boundary;
original producer marker/deadline/one-dump/publication code remains real. It seeds
all17 ORM relations with parent/original IDN, Unicode/controls/JSONB/arrays/nulls,
independent Wishlist/tracked ownership, a batch and expired047 worker lease,
legacy/DENIC and partial/no_https048 metadata and a genuine sequence gap. The
private execution core performs the actual restore/oracle/cleanup. Only external
shipping authorization of an unmerged source is an explicit autospec boundary
in this artifact rehearsal, not production admission. The compiled real catalog
reference and fresh native execution remain prerequisites; this is written
coverage, not a passed restore. A NEW source connection afterward compares full
HMAC rows/catalog/invariants, sequence values in the quiescent fixture and pinned
archive hash. Exact-run repetition is status-only.

Local frozen3.12.13 full unit run2604passed/29platform skips151.88s; additionally
the newly isolated archive-hash/independence and Redis controls passed. Strict
mypy217, Ruff and Black462files passed; all-files hooks pass including staged
new files. Frozen3.11.15 selected current components85passed2.33s. In-memory-only
mutants removing just final data-oracle comparison, just source/target cluster
independence, and just pinned archive SHA each fail the intended targeted test;
valid controls pass and no mutant source is published. The independence test
now keeps pre/post identity stable to isolate SOURCE reuse, rather than passing
because a different identity guard rejected it. No Mac skip is Linux proof.
CLAIMED/DRAFT maintained; no ready/submit/validated SHA or production action.

Exactfe40 same-SHA retry150627028233 completed FAILURE normally:22passed then
`package_role_identity` in the new read-only inventory hook (2587.02s). The
original schema-lost-ack cutover returned successfully, then the collector used
bootstrap's stale CID map after role recreation. It did not weaken a release
predicate or establish final native acceptance. Cleanup recorded4pidfd exits at
12:56:46.931UTC, controller exit12:56:47.501796UTC; old historical UNKNOWNs remain
separate. The fix reuses the already-returned exact typed RoleProof for the
recreated bot and still checks CID/image/source/release/payload/schema/profile/
owner/project/running before metadata exec. No extra FULL, label discovery,
recorded-map adoption or new resource. Local positive with deliberately stale
bootstrap CID and swapped-proof negative pass. Actual package graph/client
metadata and the complete native matrix still require a new run.

While exercising reviewed cleanup, a pure boundary regression showed that a
missing /proc identity plus unavailable kernel proof could reach Docker despite
an unconfirmed child wait. Fixed only restore's existing ownership contract:
persisted actual waits remain authority, otherwise reviewed cleanup/retire needs
a different known identity, kernel ESRCH or ready pidfd. Unknown/denied probe
retains resources; a live pidfd is not exit. No change to shared049 identity,
locks/deadlines/pins/daemon policy or process signaling. Red before the fix at
the Docker boundary, green afterward; real Linux live/own-child controls are
written and honestly skipped on Mac. All primitive callbacks remain owned.

An additional in-memory cleanup mutant removes ONLY final exact-CID absence
confirmation after rm rc0; the retained-container test fails as intended.
Staleness-bound removal separately fails both real RU/EN status controls. Along
with the earlier fd-exclusion/hash/independence/oracle mutants these cover the
design's intended sensitive guards. Mutants are process-local, never committed.

The next genuine A/B again isolates the approved client dependency: A contains
the revised implementation without the new SSH client (unshippable artifact
baseline, default-off); B restores EXACTu10 and this evidence. Final tree retains
the sole approved Dockerfile client line. This supplies an actual before/after
delta after fixing the collector; no production image/package is downgraded or
deployed. No new dependencies/lock/policy or bypass of full CI is introduced.

Code A:172d4a4. New native harness includes a real separate SOURCE transaction
committed AFTER export/before pg_dump: only user_domains changes in live SOURCE,
while the archive and SAME-snapshot source oracle must retain the old rows. The
actual target must match that old oracle. Before/after the drill, quiescent live
SOURCE (now legitimately newer than the backup), catalog/sequences and archive
FD/hash must remain identical. No RPO0 claim. Snapshot argv/file sink/TOC stream/
original marker identity and single dump are additionally tested at the recorded
process boundary. Fixed PG CLI C/UTC env makes locale-sensitive TOC metadata
deterministic without changing COPY settings or normal app environment.

Latest focused controls32passed/9Linux-only skips, additional metadata8passed,
source-boundary/guardian7passed and cleanup/hash/oracle/status44passed. These
overlap and are NOT summed as unique coverage. All-files hooks, Ruff and strict
mypy217 passed on staged A. Native revised harness, real Linux new exit controls,
compiled schema reference and actual dependency matrix remain pending.

### Actual66b reference capture and next local changes

[Restore150643014709](https://github.com/nmetluk/whois-watcher/actions/runs/48977739096/job/150643014709)
on exact66b06f0cba6bb136ca8089e1b163765153abd01f:158passed122.38s, then the intended
`schema_reference_missing_after_real_capture`. Actual fresh pinned PG16.16/C
migrations produced at13:08:07.095UTC:

- catalog `sha256:40338ba68f79e420939251b0a6307c8d6cd602544ee17b955f1237e593fb4ea3`;
- migrations `sha256:b3b73b373076a3186a1f65e131376407e8920b15798f6e7e06ee852411175a8b`;
- capture command `approved synthetic PG16.16: alembic upgrade head`;
- source66b06f0, single head20261211_freshness.

Both duplicate stdout/captured-log records agree. Parsed with strict
SchemaReference and compared to the local unchanged migration fingerprint before
writing the compiled JSON. No invented/arbitrary SOURCE hash. The JSON is now
included in agent_hash; actual file tamper changes that identity and migration
drift independently rejects. Image/runtime/metadata gates remain mandatory.
Actual owned Redis7/no-persistence/caps/bridge/loopback/970s marker+normal finish
and old049 operational signature under restored deparser context passed. Fixture
and parent cleanup CONFIRMED13:08:45.984896UTC. No actual dump/restore in this head:
reference admission blocked it before that stage, as intended.

[Backend150643014430](https://github.com/nmetluk/whois-watcher/actions/runs/48977739096/job/150643014430)
completed2failed/2843passed/26dedicated-native skips613.97s. Both new corpus tests
failed on the same INSERT fixture: ORM None omitted the server-defaulted
next_attempt_at, contradicting the terminal retained batch CHECK. Fixed fixture
to explicit SQL NULL; no model/default/CHECK change. Real DB tests exposed this
instead of weakening them. All new actual Linux pidfd controls passed, as did
the real operational-context regression. Frontend417passed. Release remains in
progress at this checkpoint, so no additional push/cancel is performed.

Closed completed-archive validation now also requires the unchanged047/048
operational signature, rather than accepting any SHA-shaped value. Independent
malformed-signature regression was red before that guard and green after it;
common positive unit fixture now uses the real fixed signature. No wire field,
schema or migration added. Local current frozen3.11.15 full unit2615passed/
31platform skips139.81s; current3.12 reference/portable/control60passed2.13s after
permitted localhost retry (initial sandbox bind denial is not a code result).
Still no full new restore/installed G1/final CI acceptance or submit.

Next native matrix explicitly has two SERIAL closed cases: empty application
tables (alembic row retained) and populated/concurrent snapshot. Each allocates
fresh independent SOURCE/TARGET/Redis under case-separated controller UUIDs;
all cleanup finishes before the next case, unchanged peak configured1.10CPU/
1600MiB and all per-container/operation/25min work bounds. Guardian knows only
these exact paths/IDs, rejects cross-case records/symlinks, no recursive
discovery/adoption. These cases are prepared, not yet passed native proof.

A bounded70KiB synthetic JSON row exposed a target stream bug in a boundary
regression: COPY was accidentally given the metadata64KiB transport cap. Red
`test_stream_hit_metadata_cap`, then green using ONLY the remaining shared data
budget already approved128MiB (SOURCE portion still deducted). Metadata64KiB,
row1MiB and diagnostics256KiB unchanged. The actual populated ORM corpus now
contains that row, so native Source→dump→Target must prove it, not just a double.
No source/target data is logged. Local oracle/execution12passed and focused
reference/guardian/store/stream26passed; overlap is not summed. Fresh separate
first-signed strict-warnings gates:3.11 2passed1.36s,3.12 2passed1.53s.

### Completed66b full Release/G1 evidence

[Release150643014731](https://github.com/nmetluk/whois-watcher/actions/runs/48977739096/job/150643014731)
SUCCESS:25native passed2938.60s, complete unchanged two-loss/recovery/rollback/
continuity/047/048/roles/strict smoke/OCI/readback/Compose/Nginx matrix.4pidfd exits
13:57:00.026UTC, normal controller exit13:57:00.660632UTC before hard cutoff.
No cancellation or changed resource/deadline. Overall workflow still FAILURE
because backend corpus fixture and missing-reference Restore gates above failed.
This successful Release does not certify the still-unexecuted new restore core.

Actual genuine A172d4a4→B66b06f0 package inventory139→144 nodes; no changed or
removed package. Added amd64 nodes:

| Package | Actual installed version |
| --- | --- |
| openssh-client | 1:9.2p1-2+deb12u10 |
| libedit2:amd64 | 3.1-20221030-2 |
| libfido2-1:amd64 | 1.12.0-2+b1 |
| libbsd0:amd64 | 0.11.7-2 |
| libcbor0.8:amd64 | 0.8.0-2+b1 |

Actual `ssh -V`: `OpenSSH_9.2p1 Debian-2+deb12u10, OpenSSL 3.0.22 25 Aug 2026`.
Actual fixed offline `-G` policy passed with output identity
`sha256:ec978749cc51712b40d3053f829d539dfaf2ffb1482d4e5266ccfcf795f91ff9`.
No SSH connection/key/server probe. Bookworm/amd64 matched, before client absent.
Before runtime manifest6747cce8538f193bda13b96e6765ac195c69c5ca7b6bcf76469503c0c998b169,
config625230e08c84dd9ad18fe808193d97720f5c1a358562c8591457236f9f36f614;
after manifest1fc9a619d230943786a611123169b79bdd2768367a838cf0539c5d42ba0dc5f5,
config3d99931928c6ecb2930148e669102222a36381a5df6d8bb3e6143ef9df9d7c77.
Both use accepted docker-containerd-platform-manifest-v1; config digest is
distinct. Raw bounded package records are in exact job stdout. G1-R01(60002)/
R02(negotiation) remain accepted, unresolved residuals for independent0129;
not security-clean, endpoint/server/key/policy admission still separately needed.

Next code C09f556d commits the actual captured reference/agent identity binding,
explicit SQL NULL corpus fix, fixed operational signature validation and existing
data-budget stream correction, with serial empty/populated small native cases.
Following docs D changes no runtime/package/workflow code; later package delta
may be empty honestly. Fresh full code/native checks still required before
ready/submit. Task remains CLAIMED/PR DRAFT, production untouched.


###67c first actual restore and follow-up (workflow still in progress)

Restore150659545678:163passed/1failed169.08s. The real same-snapshot producer
completed exactly one custom dump73621B, SOURCE full COPY oracle and eligible
publication. Real NEW-cluster pg_restore returned success, then INSPECTING
failed with the closed stage inspection_failed. Exact inner guard was not
observed in this head; no verified restore or populated-case success claimed.
Own cleanup CONFIRMED14:04:12.534394UTC. Release150659545461 is allowed to finish
normally; no active native is cancelled for this checkpoint.

Backend150659545718:2850passed/27skipped/1failed641.52s. New real-PG oracle
fault injection used unqualified ORM UPDATE after repo.configure intentionally
set search_path=pg_catalog. Fixture connection now translates ORM tables to
explicit public, leaving serializer settings unchanged. Existing explicit SQL
NULL corpus correction passed. Frontend150659545722 succeeded:25files/417tests, lint0/types/build/icons
confirmed in the actual log.

Source-backed catalog defect: accepted20260530 migration drops is_wishlist,
leaving physical attnum holes that logical pg_dump does not preserve. Full
column identity now uses visible ordinal order while retaining every name/type/
default/constraint/catalog check and raw attnum for joins. New real-PG control
compares DROP COLUMN vs logical recreation and rejects reordered columns.
This source counterexample is established; exact native failure causality
remains unconfirmed pending next diagnostics. Existing40338... reference is
historical capture and is expected to reject the normalized query. Replace
only after new real approved synthetic migration capture, never invent a hash.

Private CI diagnostics observe the actual repository with no additional SQL
and rethrow the original exception; only fixed allowlisted error codes may
be emitted. Real-repository/spec-transport controls verify exact query count,
restoration of the method and original exception identity, and redact arbitrary
ReleaseError/provider text. Target/oracle/source-admission production behavior
is unchanged. Local focused diagnostics/target/source adapter11passed1.44s;
strict mypy217 succeeded. These are not new native proof.

No ready/submit/status change until complete green code CI, including both
serial small restore cases and unchanged0114 full native. Historical UNKNOWNs,
accepted G1 residuals and no-production boundary remain.

Follow-up code39d8240 adds query-only physical-ordinal mutation evidence in
the real-PG regression: old physical catalogs must differ after logical
recreation, normalized catalogs must match, while reordered columns and changed
types still differ. The main semantic equality is checked before the mutant
negative, with no source-text precondition masking it. Execution awaits CI.

Private diagnostic pre-app controls now include unhashable arbitrary error args:
no diagnostic can mask the original exception. Current focused20passed0.50s
on3.12 and20passed0.58s on3.11; these overlap prior focused checks, not additive.
The same diagnostic controls are in the Linux pre-app Restore group.

A tiny actual corrupt-archive pg_restore control is added to the already-owned
capability target after actual image/caps/tools/isolation admission. Expected
nonzero tool exit must leave physical identity and full empty catalog unchanged.
No extra container/helper/concurrency or resource/deadline is introduced; that
capability target still retires before the real restore target is allocated.
Local collection2skipped (dedicated Linux-only), NOT executed or claimed passed.


### Completed67c workflow; publication may proceed without cancellation

[CI48982859344](https://github.com/nmetluk/whois-watcher/actions/runs/48982859344)
completed normally overall FAILURE. Release150659545461 SUCCESS25native2869.77s
with unchanged complete matrix.4pidfd-bound descendants exited14:49:03.569155UTC,
normal controller exit14:49:04.214367UTC before hard60min. No cancellation.
Actual package inventory144→144, no added/changed/removed nodes; exact u10,
SSH-V and offline-G policy remained correct. Earlier66b genuine before/after
package addition proof remains the recorded G1 delta, not recreated here.
Handoff plus all three VDS smoke checks succeeded; backend/Restore failures
above are the only failed checks. All417 frontend tests/lint0/types/build/icons
passed. This does not certify the still-unverified new restore oracle.

Next genuine pair: code39d8240 plus this docs-only child. Compiled old schema
reference is deliberately not rewritten from inference; next Restore must
produce the independently observed normalized catalog and reject an old
compiled hash. Only that actual capture may authorize the follow-up reference
commit, after the next started workflow finishes normally. No weakened gate,
extra resource, timeout expansion, submit or production operation.


###9ea actual normalized reference and real-PG guards

[Restore150675648447](https://github.com/nmetluk/whois-watcher/actions/runs/48987944912/job/150675648447)
167passed/1expected-reference-failure129.86s. Actual corrupt-archive pg_restore
rejected in the already-admitted capability target; physical identity and full
empty catalog stayed identical. Actual PG16.16/C/nonroot999/none/ports/caps/tools/
full image graph and owned Redis970/normal-finish controls passed.

Fresh accepted migrations emitted two identical parsed capture records:

- capture source9ea99dabc753151853b3cddf6fba3e3b2ab1ccc1;14:54:10.671741UTC;
- catalog sha256:2e57bb06fb1d3d12668d877bfd5924f17e47acd8eb284d13870e7e661c7c1171;
- head20261211_freshness; unchanged migration fingerprint
  sha256:b3b73b373076a3186a1f65e131376407e8920b15798f6e7e06ee852411175a8b;
- command approved synthetic PG16.16: alembic upgrade head.

Only failed assertion is the intended old40338 compiled catalog vs new2e57
comparison. No restore-core/populated success claimed for this capture head.
Cleanup CONFIRMED14:54:50.296710UTC/controller exit14:54:50.296924UTC. Both actual
records/current migration fingerprint/closed reference were validated before
local code5446d1d changed only the two JSON values, preserving readable format.
No invented hash, runtime source-learning fallback or schema migration.
Focused reference/actual-repository diagnostic/target12passed0.62s confirms
reference tamper still changes agent identity and migration drift rejects.

[Backend150675648220](https://github.com/nmetluk/whois-watcher/actions/runs/48987944912/job/150675648220)
SUCCESS2856passed/27dedicated-platform/native skips627.83s, Ruff/Black/mypy217.
Real-PG visible-order dropped-hole/logical recreation equality, physical-query
mutant mismatch, changed-type/reordered-column negatives all passed. Explicit
public ORM fault injection, real full COPY HMAC, source ownership/registrable
negative controls and all existing PG/Redis contracts passed. This establishes
the logical catalog counterexample and guard sensitivity; exact prior67c inner
inspection failure remains unobserved, and new complete restore proof is still
required using the now-captured compiled reference.

Release150675648452 continues normally. Reference follow-up/doc child will not
be pushed until that started workflow completes, then full code/native CI is
required again. Task CLAIMED/PR DRAFT/no submit/validated head or production.


### Completed9ea Release failure; normalized-reference pair prepared

CI48987944912 completed normally overall FAILURE. Release150675648452:
22passed/1failed1309.79s. Actual first-cold existing ARQ chart passed: normal
decoded PNG57096bytes/1428×918, expected controlled photo1, elapsed28202ms within
unchanged60s/.25CPU/384MiB/Pids128. Later initial worker bootstrap failed:
worker ExitCode1/OOMKilledfalse; actual ARQ Redis connection raised TimeoutError
with arqConnectTimeout1/mainElapsed9605ms/processCpu15591ms. Scheduler was running.
A concurrent probe CLI returned137/empty body and was correctly rejected as
probe_protocol. This is not a controller timeout or OOM proof; underlying
connection-timeout cause is unknown. No claim that a catalog/reference change
fixes Redis or that earlier native passes certify this failed head.

4pidfd-bound descendants exited15:15:38.757338UTC; normal controller exit
15:15:39.364013UTC before hard60. No cancellation/foreign cleanup. Runtime
.40/helper.25/memory/Pids/ARQ connection policy/120-10-20-3 budgets and all other
limits stay unchanged. Current source compiled reference follow-up5446d1d
contains only the actual normalized catalog and capture-source JSON changes.
This docs-only child preserves genuine A/B topology. Publish only after the
completed workflow check (confirmed), then require ALL new code/native checks
including both restore cases and the full unchanged0114 matrix.

Normalized-reference focused controls also passed frozen3.11:12passed0.62s.
All-files hooks/handoff146/diff succeeded. No submit/validated-head change;
Task CLAIMED/PR DRAFT. Historical UNKNOWNs remain separate.


### R127-01/02/03 intermediate review fixes (same task/claim/PR)

[Review6313704473](https://github.com/nmetluk/whois-watcher/pull/116#pullrequestreview-6313704473)
and [assignment](https://github.com/nmetluk/whois-watcher/issues/115#issuecomment-7654398221)
remain canonical. Received during current a8e CI, which is not cancelled.

R127-01 red:6 real private-RPC framed-decoder cases failed AttributeError on
LatestSuccess.profile: latest, completed success and NEW run, before/after
a subsequent FAILED attempt. Tests create real private DrillStore, use ordinary
finish/receipt/hash/journal path, then actual rpc.rpc and typed frame reader.
Status now obtains target/profile from the receipt, rechecks its VERIFIED state/
digest/time against last-success and journal, and keeps status readonly. Same
6cases pass, historical success retained and next-run preflight available.
No receipt/journal schema or protocol fields added.

R127-02 red: actual frame→decode_response→report accepted a modified recent
last_verified timestamp for the SAME48h-old run/receipt.2RU/EN cases failed,
6fresh/stale/another-run FAILED positives passed. Shared typed coherence now
requires matching run/receipt/verification instant in wire AND saved telemetry.
Formatter validates before displaying a verification date; contradictions show
unavailable with no invented recent confirmation. Legitimate previous success
of a different run survives subsequent failure. Existing future-time and
request-binding controls were given internally coherent fixtures, preserving
their intended rejection rather than unrelated receipt mismatch.

R127-03 red: public backup_postgres with diagnostic128 discarded readable
ordinary backup both default-off and unavailable-enrichment (2failed). Ordinary
TOC is now an owned-thread incremental count/hash/nonempty stream with no
complete listing retained. Existing TOC60s/source600s/actual child join/cancel
are unchanged. Shared executor accepts no total stdout cap ONLY with a sink;
the sole production caller is ordinary TOC. All other stdout caps and hard
stderr256KiB remain unchanged. Drill-specific TOC byte ceiling is enforced for
eligibility afterward; oversized listing leaves ordinary archive readable,
marks drill-ineligible and skips expensive oracle. Empty TOC/tool failure and
cancellation still cannot publish or record Redis success. No second dump.

Public-entry controls cover off/on unavailable enrichment, valid exported
snapshot with ineligible TOC/no oracle, empty/corrupt/failure/cancel and ordinary
rotation/status. Actual pinned PG/public-entry/real TOC>128 control is added to
BOTH existing owned native cases; no extra container/helper/concurrency/cap or
new services. Test adapter preserves both buffered and streamed TOC semantics,
actual bytes/markers/deadlines/snapshot identity. Linux pre-app group includes
ordinary task, adapter, RPC and receipt-coherence regressions. Real Linux pidfd
stream control checks no retained listing and rejects missing sink before spawn.
Actual new native execution still pending, not inferred from Mac unit results.

In-memory-only sensitivity: R1 wrong pointer fails6; R2 wire guard, saved Redis
guard and formatter validation removal EACH fail intended2cases with6positives
passing; R3 coupling ordinary TOC to diagnostic128 fails3 public-entry cases.
No mutant source written/published. Logs remain local diagnostics, not artifacts
claiming external/production proof.

Local broad intermediate verification: frozen3.12 unit2642passed/32platform
skips150.75s; frozen3.11 same2642/32 in135.99s. Final small formatter/adapter
refinements checked by58focused tests on3.12(0.84s) and3.11(1.82s), overlapping
counts not summed. Fresh separate signed strict-warnings auth:3.12 2passed1.38s;
3.11 2passed1.25s. Ruff/Black477/all-files hooks/mypy217/handoff146/diff pass.
Mac Linux skips do not count as actual pidfd/PG/ARQ/native proof.

Current a8e actual backend2856passed/27skips665.67s, frontend success. Restore
150687668630167passed/1failed174.35s: actual compiled normalized reference
matched fresh migrations, ONE real same-snapshot dump and actual NEW-cluster
pg_restore succeeded; original repository reports exact schema_profile mismatch.
Cleanup CONFIRMED15:33:26.263222UTC. Therefore physical ordinal normalization
alone is NOT claimed to fix full restore fidelity. Follow-up private CI
observation logs fixed section HEX HASHES from SAME existing source/target
queries, no added SQL/raw schema/row/provider text, original exception/query
count preserved. Source profile/migrations remain unchanged. Need actual
section evidence before choosing the next narrow logical-catalog correction;
no invented hash or weakened fidelity gate.

Prepared codea0ac7a8 includes these fixes and diagnostics. Current Release
150687668649 is still running; no push until workflow completes normally.
Task CLAIMED/PR DRAFT/no submit/validated-head change. Historical UNKNOWNs,
G1-R01/02 residuals, all047/048/049/auth/rate/locks/assets/tool/resource/runner
guards and no-production boundary remain.


### Completeda8e checkpoint and R127 publication

[CI48991739400](https://github.com/nmetluk/whois-watcher/actions/runs/48991739400)
completed normally overall FAILURE solely on Restore catalog mismatch.
Release150687668649 SUCCESS25native2965.29s, complete unchanged matrix.
4pidfd-bound descendants exited16:22:59.305351UTC; normal controller exit
16:22:59.930861UTC before hard60. Backend2856passed/27skips665.67s, frontend/
Handoff/all three VDS smoke checks succeeded. No started run was cancelled.

Prepared R127 codea0ac7a8 and this docs-only child can now be published together.
They do not change the remaining catalog-comparison predicate, schema reference
or accepted resources/deadlines/pins; metadata-only fixed section hashes will
identify the mismatch using existing queries. R127 real-PG TOC/native Linux
stream regressions and ALL current-head gates remain pending. No ready/submit/
validated-head update; Task CLAIMED/PR DRAFT until full green implementation CI.


###47b Linux R127 proof and remaining object-catalog mismatch

[Restore150705387043](https://github.com/nmetluk/whois-watcher/actions/runs/48997280895/job/150705387043)
199passed/1failed179.80s. Actual Linux pre-app confirmed all6 real journal/RPC
R127-01 cases; all8 actual wire/Redis/report RU/EN R127-02 cases; public ordinary
backup off/on/ineligible-snapshot tests; real pidfd time-bounded streaming/no
retained listing and missing-sink rejection. Actual pinned PG16.16 public
backup_postgres default-off with diagnostic128 succeeded at16:26:12.673496UTC,
ONE actual dump plus real TOC>128 asserted, archive published/ineligible. This
is the promised real TOC regression, not a byte-returning double.

The main actual restore still rejects schema_profile. Both actual section
records occur twice identically in the log; all sections match EXCEPT:

| Section | SOURCE hash | TARGET hash |
| --- | --- | --- |
| constraints | 865afe369cdceccffd93c2106758791c5022f3e64663e68ade9bacda6f5ac359 | 2deeffc2f9af6705afaf76e240dc8db18dc8e7a670cba1db2c9bb6f7385071b1 |
| indexes | 8fee40955da29f4b32b5d576a841b2bcf29cd68f1fa242d3f0603ab7223e408a | 2c6ef7d385378808ec15ce7160dd72b85629db5b825a2525917dcf507aa96f6e |

Columns/relations/sequences/ownership/languages and every other fixed section
match. Actual dump and new-cluster pg_restore completed; no final oracle/
populated success claimed. Cleanup CONFIRMED16:27:28.935153UTC/controller exit
16:27:28.935322UTC. Current Release150705387379 continues normally.

Prepared codee23234b adds a FIXED repository-owned read-only object diagnostic
for only these two sections, preserving the original catalog query/hash and
all comparison predicates. Names are restricted to the known18table set and
safe PG identifiers; definition and other fields are SHA256 separately, plus
definition length. No raw definition/row/provider/secret text is emitted.
Unlike the earlier section observation (no extra queries), this follow-up
uses ONE existing-connection SOURCE metadata read and ONE TARGET read only on
actual schema_profile failure. Same5s statement/lock,64KiB metadata and existing
parent source/inspection/agent deadlines. SOURCE borrows its existing
connection; TARGET makes one normal serial read-only psql connection through
the same owned CLI path. No new engine/pool/helper/container/resource/budget. Diagnostic failure cannot replace the original exception;
cancellation still propagates. No shipping RPC accepts arbitrary SQL; only a
fixed internal repository constant is whitelisted. Runtime normal verification
does not run this CI-only observation.

Actual own-PG syntax/shape/bounded-read test is added to existing integration
fixture, still pending next CI. Local diagnostic/original-exception/query-count/
privacy/stdlib-reader controls15passed0.61s on3.12; broader40passed0.64s on3.11.
Ruff/Black/hooks/mypy217/diff pass. No guessed canonicalization, new schema,
inferred replacement digest or weakened original fidelity guard. Concrete
object evidence is required before choosing a correction; material protocol/
schema departure would first be raised in Issue115.

SourceCodee23234b is local only until current started workflow completes, then
a genuine docs-only child/push. Task CLAIMED/PR DRAFT/no submit/validated head.

The same section observer additionally emits the independently computed full
catalog digest (hash only), so any further decision can cite actual target
provenance instead of reconstructing it from partial metadata. It changes no
comparison/receipt/profile field. Focused3.12 reader/privacy/exception controls
15passed0.67s after this small addition; mandatory commit hooks passed.

Current47b full backend150705387305 SUCCESS2877passed/27skips673.89s,
Ruff/Black/mypy217 and all existing PG/Redis contracts. R127 inline replies
were updated with actual Linux/real-PG results; none self-resolved. Full new
Restore fidelity remains independently blocked, and current Release continues.

Final local diagnostic codee23234b also explicitly enforces64KiB on SOURCE
object metadata before observation (TARGET already enforces it in _json),
with an oversized negative/no-output control.3.12 focused15passed0.59s and
mandatory commit hooks green. No changes to the verified schema comparison.


### Completed47b full R127 compatibility checkpoint

CI48997280895 completed normally overall FAILURE solely on remaining Restore
catalog mismatch. Release150705387379 SUCCESS25native2724.09s, complete
unchanged matrix.4pidfd descendants exited17:13:08.366049UTC; normal controller
exit17:13:08.971242UTC before hard60. Backend2877passed/27skips673.89s, frontend/
Handoff/all3VDS checks success. No started run was cancelled. This confirms
R127 code compatibility and real Linux/TOC controls, not final full restore
fidelity or architecture acceptance.

Diagnostic codee23234b plus this docs-only child can now be published together.
Current full catalog comparison remains strict; next data must identify the
constraints/indexes object differences before selecting a narrow correction.
No new profile hash inferred, no timeout/resource expansion, no ready/submit/
validated-head change. Task CLAIMED/PR DRAFT, historical UNKNOWNs unchanged.


###c8 exact cause: two pg16 dump/reparse deparser spellings

[Restore150722577714](https://github.com/nmetluk/whois-watcher/actions/runs/49002587016/job/150722577714)
201passed/1failed192.61s, cleanup CONFIRMED17:22:28.973921UTC. Actual metadata
shows66constraints/54indexes in BOTH schemas. Only these definitions differ;
their names/type/validation/deferrability/valid-ready fields match exactly:

| Object | Source length / definition SHA | Target length / definition SHA |
| --- | --- | --- |
| whois_check_intents.ck_intent_target | 131 / ec2dccf87a298a7fecae5d99bee0efb653c5492048b4520d3013d3cacd0f0ab6 | 129 / 8c59b9f23ca8525d4a3b923e1e7e6604f122de35b51bdc89bd601487fe7744e1 |
| system_events.ix_system_events_severity_created | 213 / 177cfcdcf28f9ac8a5c1d732df6ac2f34030d15389519ded9ee8ae412bba1057 | 219 / f0ac13aa9a2b485bf754ddeac475e3c16e74e2941a3c87a4e0397b085e1f7b17 |

Source full digest2e57...; raw restored digest
sha256:d786a8105fbb8c3d86a621ee4f397f61e6c49bb3659e2e6c46a640e94cbad7b7.
The FOUR exact strings reconstructed from PUBLIC accepted migration expressions
each match the observed JSON-string SHA and length. No raw runtime SQL/schema
payload was printed. CHECK nested immutable AND from BETWEEN is flattened on
reparse; the fixed varchar-array→text[] cast is distributed over literal
elements in the partial index. Source code/structured observation fixture bind
these facts to exactc8 source, PG160016/head/migration fingerprint/job.

Selected narrow correction within existing literal logical catalog: exact
equivalence pairs scoped ONLY to those two known object identities. Both known
forms map to original SOURCE definition; unknown definitions stay verbatim and
are still rejected by full hash. All inventories/order/types/defaults/flags and
remaining definitions remain hashed unchanged. No general SQL/whitespace/cast
stripping, no schema/migration/protocol/ref fields, no new hash or trust input.
Compiled source2e57 is expected unchanged and MUST be reconfirmed by next actual
fresh capture; target then must match it AND full data oracle. This is not a
claim of already passing restore fidelity.

Prepared codedd4b0b9 includes actual own-PG DDL reparse equality for full catalog
with raw metadata difference, upper-bound weakening/index predicate negatives,
AND/null/domain-boundary and severity/null truth tables. A pure fixed SQL
projection control requires exact table/object/form, preserves empty null
arrays and rejects malformed scalar shape. All DDL stays in own synthetic
transaction/savepoints and rolls back; no shipping DDL/migration. These PG
controls await CI. Independent observed4hash/length/identity unit fixture
passes on frozen3.12/3.11 with40other reader/privacy/stdlib controls (41total,
0.55s/0.64s); Ruff/Black/hooks/mypy217/diff green. No arbitrary-source learning.

C8 full backend150722577586 SUCCESS2880passed/27skips579.22s; new actual own-PG
object-hash syntax/shape/64KiB test passed. Frontend success; current Release
150722577296 continues normally and is not cancelled. No push until completion,
then genuine code/docs pair and full CI. Task CLAIMED/PR DRAFT/no submit/validated
head; historical UNKNOWNs and G1 residuals remain.


### Completedc8 checkpoint; exact-pair correction publication

CI49002587016 completed normally overall FAILURE solely on remaining Restore
raw definition mismatch. Release150722577296 SUCCESS25native2773.08s, complete
unchanged matrix.4pidfd descendants exited18:03:27.725274UTC; normal controller
exit18:03:28.357637UTC before hard60. Backend2880passed/27skips579.22s, frontend/
Handoff/all3VDS checks success. No started run cancelled.

Prepared codedd4b0b9 plus this docs-only child can now be published together.
Next actual Source capture MUST retain source2e57 and actual normalized target
must match it; no signature is replaced from an inference. Both actual full
empty/populated data oracles/source preservation/cleanup and all new code CI
remain mandatory before ready/submit. Task CLAIMED/PR DRAFT, no validated-head
update/merge/deploy or historical UNKNOWN repair.
