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
