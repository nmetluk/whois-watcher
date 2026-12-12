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
