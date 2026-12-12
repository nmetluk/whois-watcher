# TASK-0127 — phase2 implementation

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
