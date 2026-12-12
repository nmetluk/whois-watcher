"""One explicit, journaled cutover; no unknown action is automatically replayed."""

from __future__ import annotations

import dataclasses
import os
from typing import Protocol

from scripts.release_lib.bundle import Bundle
from scripts.release_lib.contracts import (
    Backup,
    Database,
    Plan,
    ReleaseError,
    Verification,
    canonical,
    digest,
    require,
)
from scripts.release_lib.gates import SourceGate, backup, verification
from scripts.release_lib.state import Action, Run, State, Store, process_identity

STEPS: tuple[tuple[State, Action, State], ...] = (
    ("PREPARED", "stage", "STAGED"),
    ("STAGED", "gate_on", "INGRESS_CLOSED"),
    ("INGRESS_CLOSED", "stop", "OLD_STOPPED"),
    ("OLD_STOPPED", "migrate", "SCHEMA_READY"),
    ("SCHEMA_READY", "reset", "SCHEMA_READY"),
    ("SCHEMA_READY", "workers", "WRITERS_READY"),
    ("WRITERS_READY", "bot", "BACKEND_READY"),
    ("BACKEND_READY", "static", "ENTRY_ACTIVE"),
    ("ENTRY_ACTIVE", "smoke", "VERIFIED"),
    ("VERIFIED", "gate_off", "ACTIVE"),
)


class Operations(Protocol):
    def inventory(self) -> str: ...
    def preflight(self, bundle: Bundle) -> None: ...
    def database(self) -> Database: ...
    def toc(self, receipt: Backup) -> str: ...
    def children_stopped(self, run: Run) -> bool: ...
    def execute(self, action: Action, run: Run, bundle: Bundle) -> None: ...
    def confirmed(self, action: Action, run: Run, bundle: Bundle) -> bool: ...
    def not_started(self, action: Action, run: Run, bundle: Bundle) -> bool: ...
    def rollback(self, run: Run, previous: Bundle) -> None: ...


class Engine:
    def __init__(self, store: Store, ops: Operations, source: SourceGate) -> None:
        self.store, self.ops, self.source = store, ops, source

    def _backup(self, run: Run, target_head: str) -> None:
        latest = run.renewals[-1] if run.renewals else run.original_backup
        database = self.ops.database()
        require(
            database.cluster == run.plan.database.cluster
            and database.name == run.plan.database.name,
            "database_changed",
        )
        expected = (
            run.plan.database.head
            if run.state in ("PREPARED", "STAGED", "INGRESS_CLOSED", "OLD_STOPPED")
            else target_head
        )
        require(database.head == expected, "backup_schema_state")
        require(
            latest.database.cluster == database.cluster
            and latest.database.name == database.name
            and latest.database.head in (run.plan.database.head, target_head),
            "backup_database",
        )
        # A fresh original pre-migration snapshot remains valid after expansion.
        backup(latest, run.plan, run.id, latest.database, run.plan.previous, self.ops.toc(latest))

    def begin(self, plan: Plan, evidence: Verification, receipt: Backup, bundle: Bundle) -> Run:
        # Shipping always refreshes real merged-source checks; no profile/test flag can skip it.
        for source in dict.fromkeys((bundle.manifest.payload.source, plan.control_source)):
            self.source.shipping(source)
        with self.store.exclusive():
            self.ops.preflight(bundle)
            return self._begin_verified(plan, evidence, receipt, bundle)

    def _begin_verified(
        self, plan: Plan, evidence: Verification, receipt: Backup, bundle: Bundle
    ) -> Run:
        verification(bundle, evidence, plan.control_source)
        require(plan.verification == digest(canonical(evidence.data())), "plan_verification")
        require(
            plan.release == bundle.manifest.release
            and plan.runtime_identity == bundle.manifest.runtime_identity
            and plan.engine == evidence.image_proof.engine,
            "plan_release",
        )
        return self._begin_locked(plan, receipt, bundle)

    def _begin(self, plan: Plan, receipt: Backup, bundle: Bundle) -> Run:
        with self.store.exclusive():
            return self._begin_locked(plan, receipt, bundle)

    def _begin_locked(self, plan: Plan, receipt: Backup, bundle: Bundle) -> Run:
        # Shared mechanics only: shipping uses begin above. Artifact rehearsal calls
        # this solely after allocating a NEW OwnedSandbox, never an operator Target.
        require(
            plan.release == bundle.manifest.release
            and plan.runtime_identity == bundle.manifest.runtime_identity,
            "plan_release",
        )
        current = self.store.current()
        require(
            current.target == plan.target
            and current.release == plan.previous
            and current.inventory == plan.inventory
            and self.ops.inventory() == plan.inventory,
            "plan_inventory",
        )
        require(current.active_run is None, "unfinished_current")
        identity = process_identity(os.getpid())
        require(identity is not None, "owner_unknown")
        run = Run(
            1,
            receipt.run,
            plan,
            "PREPARED",
            0,
            os.getpid(),
            identity,
            None,
            (),
            receipt,
            (),
            False,
            current.tainted,
            None,
            bundle.manifest,
        )
        self._backup(run, bundle.manifest.payload.schema_head)
        require(self.ops.children_stopped(run), "child_alive")
        require(not self.store.path(run.id).exists(), "run_already_used")
        self.store.acquire(run.id)
        self.store.save(run)
        self.store.update_current(dataclasses.replace(current, active_run=run.id))
        return run

    def renew(self, run: Run, receipt: Backup) -> Run:
        # Original recovery snapshot remains immutable, including after migration.
        require(run.action is None and receipt.run == run.id, "renewal_state")
        backup(
            receipt, run.plan, run.id, self.ops.database(), run.plan.previous, self.ops.toc(receipt)
        )
        return self.store.advance(run, run.state, renewals=(*run.renewals, receipt))

    def drive(self, run: Run, bundle: Bundle) -> Run:
        require(run.action is None and run.state != "HOLD", "recovery_required")
        require(not run.reset_confirmed or not self.store.current().tainted, "reset_evidence")
        for before, action, after in STEPS:
            if run.state != before or action == "reset" and run.reset_confirmed:
                continue
            self._backup(run, bundle.manifest.payload.schema_head)
            run = self.store.advance(run, before, action=action, error=None)
            try:
                self.ops.execute(action, run, bundle)
                require(self.ops.confirmed(action, run, bundle), "unconfirmed_action")
            except Exception as exc:
                code = str(exc) if isinstance(exc, ReleaseError) else "operation_failed"
                self.store.advance(run, "HOLD", error=code)
                raise ReleaseError(code) from exc
            # BaseException/cancellation leaves the exact pending action durable; never unlock.
            if action == "reset":
                current = self.store.current()
                self.store.update_current(dataclasses.replace(current, tainted=False))
            run = self.store.advance(
                run, after, action=None, reset_confirmed=run.reset_confirmed or action == "reset"
            )
        require(run.state == "ACTIVE", "unfinished_run")
        current = self.store.current()
        self.store.update_current(
            dataclasses.replace(current, release=run.plan.release, inventory=self.ops.inventory())
        )
        self.store.release(run)
        return run

    def recover(self, run: Run, bundle: Bundle) -> State:
        # Readonly: classification never steals the lock or invokes an action.
        self.store.assert_recoverable(run)
        require(self.ops.children_stopped(run), "child_alive")
        self._current_recovery(run)
        return self._classify(run, bundle)

    def _current_recovery(self, run: Run) -> None:
        current = self.store.current()
        require(current.active_run in (None, run.id), "current_run")
        if current.active_run is None:
            require(
                run.state in ("PREPARED", "ACTIVE", "ROLLED_BACK")
                and run.action is None
                and current.release
                == (run.plan.release if run.state == "ACTIVE" else run.plan.previous)
                and current.inventory
                == (run.plan.inventory if run.state == "PREPARED" else self.ops.inventory()),
                "current_run",
            )

    def _classify(self, run: Run, bundle: Bundle) -> State:
        if run.action is None:
            if run.state in ("ACTIVE", "ROLLED_BACK"):
                if run.state == "ACTIVE":
                    require(
                        self.ops.confirmed("smoke", run, bundle)
                        and self.ops.confirmed("gate_off", run, bundle),
                        "outcome_unknown",
                    )
                else:
                    previous_bundle = self.store.bundle(run.plan.previous)
                    require(self.ops.confirmed("rollback", run, previous_bundle), "outcome_unknown")
                return run.state
            require(run.state != "HOLD", "manual_recovery_required")
            if run.state == "PREPARED":
                require(self.ops.inventory() == run.plan.inventory, "inventory_changed")
                return run.state
            previous = next(
                (
                    action
                    for _, action, after in reversed(STEPS)
                    if after == run.state and (action != "reset" or run.reset_confirmed)
                ),
                None,
            )
            require(
                previous is not None and self.ops.confirmed(previous, run, bundle),
                "outcome_unknown",
            )
            return run.state
        observed_bundle = (
            self.store.bundle(run.plan.previous) if run.action == "rollback" else bundle
        )
        confirmed = self.ops.confirmed(run.action, run, observed_bundle)
        if not confirmed and self.ops.not_started(run.action, run, observed_bundle):
            previous_state = next(
                (before for before, action, _ in STEPS if action == run.action), None
            )
            require(previous_state is not None, "outcome_unknown")
            return previous_state
        require(confirmed, "outcome_unknown")
        if run.action == "rollback":
            return "ROLLED_BACK"
        matching = next((after for _, action, after in STEPS if action == run.action), None)
        require(matching is not None, "outcome_unknown")
        return matching

    def resume(
        self, run: Run, bundle: Bundle, expected: State, renewal: Backup | None = None
    ) -> Run:
        for source in dict.fromkeys((bundle.manifest.payload.source, run.plan.control_source)):
            self.source.shipping(source)
        return self._resume(run, bundle, expected, renewal)

    def _resume(
        self, run: Run, bundle: Bundle, expected: State, renewal: Backup | None = None
    ) -> Run:
        with self.store.exclusive():
            require(self.store.read(run.id) == run, "run_changed")
            return self._resume_locked(run, bundle, expected, renewal)

    def _resume_locked(
        self, run: Run, bundle: Bundle, expected: State, renewal: Backup | None = None
    ) -> Run:
        observed = self.recover(run, bundle)
        require(observed == expected, "recovery_state_changed")
        identity = process_identity(os.getpid())
        require(identity is not None, "owner_unknown")
        if renewal is not None:
            backup(
                renewal,
                run.plan,
                run.id,
                self.ops.database(),
                run.plan.previous,
                self.ops.toc(renewal),
            )
            run = dataclasses.replace(run, renewals=(*run.renewals, renewal))
        self._backup(dataclasses.replace(run, state=observed), bundle.manifest.payload.schema_head)
        # Rebind ownership only after BOTH process and daemon children were reconciled.
        from scripts.release_lib.state import atomic

        atomic(
            self.store.root / "lock/owner.json",
            {"run": run.id, "pid": os.getpid(), "start": identity},
        )
        if self.store.current().active_run is None:
            self.store.update_current(dataclasses.replace(self.store.current(), active_run=run.id))
        if run.action == "reset":
            self.store.update_current(dataclasses.replace(self.store.current(), tainted=False))
        run = self.store.advance(
            run,
            observed,
            action=None,
            owner_pid=os.getpid(),
            owner_start=identity,
            reset_confirmed=run.reset_confirmed or run.action == "reset",
            error=None,
        )
        if observed == "ROLLED_BACK":
            self.store.update_current(
                dataclasses.replace(
                    self.store.current(), release=run.plan.previous, inventory=self.ops.inventory()
                )
            )
            self.store.release(run)
            return run
        return self.drive(run, bundle)

    def rollback(self, run: Run, bundle: Bundle, previous_id: str) -> Run:
        require(run.state not in ("ACTIVE", "ROLLED_BACK"), "rollback_requires_unfinished_run")
        require(previous_id == run.plan.previous, "rollback_identity")
        previous = self.store.bundle(previous_id)
        for source in dict.fromkeys((previous.manifest.payload.source, run.plan.control_source)):
            self.source.shipping(source)
        return self._rollback(run, bundle, previous_id)

    def _rollback(self, run: Run, bundle: Bundle, previous_id: str) -> Run:
        with self.store.exclusive():
            require(self.store.read(run.id) == run, "run_changed")
            return self._rollback_locked(run, bundle, previous_id)

    def _rollback_locked(self, run: Run, bundle: Bundle, previous_id: str) -> Run:
        # Shared fresh-sandbox mechanics; the public shipping entry above always
        # checks merged source authorization. No request/profile can select this.
        require(run.state not in ("ACTIVE", "ROLLED_BACK"), "rollback_requires_unfinished_run")
        require(previous_id == run.plan.previous, "rollback_identity")
        previous = self.store.bundle(previous_id)
        self.store.assert_recoverable(run)
        require(self.ops.children_stopped(run), "child_alive")
        self._current_recovery(run)
        self._backup(run, bundle.manifest.payload.schema_head)
        identity = process_identity(os.getpid())
        require(identity is not None, "owner_unknown")
        from scripts.release_lib.state import atomic

        atomic(
            self.store.root / "lock/owner.json",
            {"run": run.id, "pid": os.getpid(), "start": identity},
        )
        run = self.store.advance(
            run, "HOLD", action="rollback", owner_pid=os.getpid(), owner_start=identity
        )
        try:
            self.ops.rollback(run, previous)
            require(self.ops.confirmed("rollback", run, previous), "unconfirmed_rollback")
        except Exception as exc:
            self.store.advance(run, "HOLD", error="rollback_failed")
            raise ReleaseError("rollback_failed") from exc
        self.store.update_current(
            dataclasses.replace(
                self.store.current(), release=previous_id, inventory=self.ops.inventory()
            )
        )
        run = self.store.advance(run, "ROLLED_BACK", action=None, error=None)
        self.store.release(run)
        return run
