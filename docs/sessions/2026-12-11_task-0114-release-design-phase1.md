# TASK-0114 — phase1 release contract proposal

Inspected fresh main **eb79f07758fae4ad71516455e3d78a1fa51a80a7** in a new
separate clone. [Canonical task](../../handoff/tasks/TASK-0114-unified-release.md)
and [Issue113](https://github.com/nmetluk/whois-watcher/issues/113) authorize only
phase1. Prior0113/other checkout and foreign materials preserved. Frozen Python3.12
uv sync and hooks installed before claim. CLI claim --owner codex created the
expected branch task/0114-unified-release; claim8610726 committed/pushed.
One [draft PR114](https://github.com/nmetluk/whois-watcher/pull/114) for the entire task; no new parallel claim or agent delegation.

## Source inventory and recommended result

[Concrete release design](../release-design.md) inventories tracked deploy/build/
static/backup/migration/health/tests/CI and accepted047/048 contracts. Backend
script's mutable latest/pull-main/migration/recreate has no machine backup gate;
separate static helper checks a dump/retains assets/replaces index but lacks
paired identity. No tracked .dockerignore. Current worker/scheduler both run the
same cron/consumer settings, --scheduler ignored; process exit0 and /health ok
are insufficient readiness. Existing lifecycle calls Telegram/drop_pending_updates
and cannot support a zero-update-loss claim. No production state inferred.

One recommended protocol, proposed **ADR049** (main last048; open PR list inspected,
no newer release-design assignment): sealed build-once platform OCI+frontend
bundle with two-level non-circular identity; cross-platform stdlib Python control
and protected Linux agent, persistent lock/journal/manual unknown-outcome recovery;
separate fresh manual dump/source-DB/previous-release/hash/nonempty/list gate;
maintenance barrier and all-old-writer stop, identified one-shot migration,
coordinated writer/reader/static cutover, bounded private role/readiness/static/
API smoke; explicit compatible app rollback/048 metadata reset and HOLD for
unknown/incompatible state. No destructive DB rollback/restore automation.

The design contains concrete manifest fields/canonical hashing/path/size rules,
future CLI verbs/default deadlines/lock state machine, backup renewal and disk
policy, role readiness evidence, failure/recovery table, adoption prerequisites,
future touch list and behavior-driven test matrix. No new executable, SQL/DDL
file or product/test change created. ARQ0.28 public health-key parameters/TTL
implementation read from frozen installed dependency only; no runtime experiment.

## Six decisions requested

D1 sealed OCI/frontend/schema identity and isolated source export; D2 Python
control/Linux agent+explicit recovery; D3 fresh3600s manual backup/identity/disk
gate; D4 maintenance/all-real-writer cutover and retained frontend compatibility;
D5 minimal private role/nonce/probe+native ARQ health key diagnostics, not health
color or lookup jobs; D6 compatible app rollback/048 reset-before-re-enable,
UNMANAGED/adoption/HOLD policy and no automatic DB restore/downgrade.

Each recommendation is exact in design§9. No material runtime departure was
implemented; these choices and future touch/test boundary require an architect's
written approval before phase2. Restore0127/e2e0128/independent0129 remain separate.
Source/target assumptions and limitations are explicit, not unanswered guesses
about production topology or a generic menu of options.

## Verification and boundaries

Docs-only permitted diff: release-design, proposed ADR049 in decisions, this
session, own task metadata/CLI INDEX. Hooks, handoff validation, links/diff and
full exact docs-head automatic baseline CI are required before gate handoff;
actual run/SHA evidence is published in the single canonical Issue gate comment.
Baseline CI runs existing2241 backend/417 frontend/PG/Redis/migrations and
lint/types/build/icons; it is NOT verification of the proposed release protocol.
No local deploy/release/migration/restore helper, production SSH or application
network probe was run. No new runnable tests/experiments/DDL, release build/image publish,
product/config/scripts/compose/Dockerfile/workflows/locks/assets/models/migrations
changes. Existing CI/VDS/fork routing/permissions/timeouts/random ports/tmpfs,
auth/admission/active Limits/SDK/047/048/runtime compatibility remain intact.

Task remains **CLAIMED**, PR **DRAFT**, ADR **PROPOSED**; no submit/in_review/done/
validated_head_sha. Phase1 stops after architectural gate submission. Phase2
requires separate written scope approval in the same task/branch/PR; this proposal
is not task completion and must not be merged as done0114. Production remains a
separate owner instruction plus fresh verified manual pg_dump; no self merge or
following tasks, conditional143/147 unchanged.


## Local publication checks

Full all-files pre-commit hooks PASS (including unchanged source checks),
handoff validate146 PASS, local relative link targets PASS, git diff --check PASS.
ADR049 absence verified in current main and current open-PR decision patches;
no reservation collision found. Allowed cumulative diff is exactly five files:
release-design, decisions, this session, own task and CLI-generated INDEX.
Product/scripts/config/workflows/locks/assets/tests/schema remain byte-identical
to inspected main. Frozen environment installed only for existing hooks/CLI.
The final docs head/automatic baseline run URLs/counts belong to the single
canonical Issue113 gate comment; no proposed release protocol test was executed.


Final source-backed refinement: service start explicitly uses no-deps/no-build/
pull-never to prevent Compose's current worker→bot dependency from bypassing the
writer-first order or recreating data services. Manual live dump has an explicit
post-snapshot-write/RPO limitation. These are documentation only; baseline CI is
rechecked for the resulting exact docs head before the one canonical gate comment.
