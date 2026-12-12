# TASK-0127 — source/design gate, phase1

Дата:2026-12-12 Europe/Moscow. Исполнитель codex. **CLAIMED / draft PR /
ADR050 PROPOSED**, dependent implementation stopped until written architect gate.
[Task](../../handoff/tasks/TASK-0127-backup-restore-drill.md),
[canonical Issue115/gate links and exact CI](https://github.com/nmetluk/whois-watcher/issues/115),
[proposal](../restore-drill-design.md), [ADR050](../decisions.md#050-disposable-postgresql-restore-verification-task-0127).
Exact PR/docs head and completed checks are recorded in the single Issue115 gate
comment after publication, not invented here before the PR exists. This phase
uses no submit/in_review/done/validated_head_sha or production execution.

## Start and inventory

Separate fresh clone /tmp/ww-task-0127-executor from current origin/main
**0c85e946d690d6bb4eaf64a28d1870cbdfae4ee3**; previous0114/foreign checkouts and
services preserved. Read AGENTS/CLAUDE/handoff contract/EXECUTOR/ACTIVE/current
STATE/task/Issue and plan19. Frozen3.12.13 environment/hooks installed. CLI claim
--owner codex created expected task/0127-backup-restore-drill; claim **e42d3ae**
committed/pushed. One draft PR opened with complete proposal, avoiding an extra
claim-only native run/active-docs cancellation. No new/changed runnable files.

Read actual backup_postgres/hourly_ops_report/ARQ callers+global60s timeout,
Settings/Limits/compose/Dockerfile/AlertService and existing unit tests; accepted
ADR042/047/048/049, release-design/lib/operational repository, models/migrations,
deployment/manual backup and existing PG/native tests. Source-backed inventory
and primary PG16 documentation links are in design sections1/7. This is not a
production snapshot: no real dump/store/user data/probes or external services.

Read-only existing alembic heads gives **20261211_freshness (single head)**;
no DDL/migration/database created or executed. Main last numbered ADR049; patches
of all open PR29/44/45/46/47/48/60 inspected, no050 reservation. ADR050 proposed,
not accepted. New docs preserve historical ADR/0114 evidence, not rewrite it.

## One concrete recommendation and decisions for architect

D1 immutable completed custom archive/sidecar, source snapshot+bounded full-row
HMAC oracle, pin FDs versus rotation, explicit producer changes and unchanged36
retention; legacy/ineligible honest, manual049 backup/3600/original snapshot
separate. D2 one new isolated PG16 target via closed existing private-agent
transport, no source credentials/network/mount or Docker socket in app. D3 fixed
fd ownership/journal/child barriers/exact CID,900s agent/work840+cleanup60, unknown
retained/no replay/guess cleanup. D4 actual restore+NEW connection/full supported
schema+bounded full-content/FK/ownership/sequence/047+048 oracle, no schema repair
or timestamp/backfill invention. D5 default-off daily schedule, typed async DI,
last dispatch/agent attempt/verified success distinct, Redis loss/stale/unavailable
and real RU/EN/privacy/dedup. D6 synthetic proof/rollout matrix and explicit G1
SSH/runtime metadata, G2 PG image/isolation/resources, G3 new per-function/CI
budget admission BEFORE those edits/execution. No undeclared installer/privilege/
resource/window expansion, all0114 matrix/policies retained.

G1 exact package pin and future full-schema reference hash are deliberately not
fabricated: primary metadata/approved synthetic baseline must establish them at
the specified gate. Proposal chooses one mechanism and fixed checks, not a menu
for implementation. Unknown capability fails unavailable, no fallback path.
D1–D6 plus these explicit gate prerequisites await architecture decision in115.

## Validation and limitations

Existing bounded offline tests only:
backup_postgres_task/hourly_ops_report/release_state/release_contracts
**74passed5.46s**. These use existing subprocess/DB boundaries; NOT actual new
restore proof, Linux/capability/resource experiment or production validation.
No tests/code/helpers/DDL/cron/compose/workflows/tooling/dependencies changed.
Frozen uv sync preserved both locks; all normal CI/native baseline must run on
published exact docs SHA. All-files hooks/handoff/links/diff results and final
workflow links are recorded in Issue gate comment when actually available.

Task metadata only own claim/ADR/session, INDEX via CLI; STATE own checkpoint.
PR stays draft, ADR proposed, task claimed. Original0114 cancellation/helper
UNKNOWNs remain separate, not inspected/cleaned/adopted. No source/production
restore, SSH/probes/user dumps/volume deletion/new services/manual resources.
0065/offsite/crypto,0128/independent0129,conditional143/147 not taken. After gate
publication stop; phase2 only explicit written approval in same task/branch/PR.
