"""Durable ownership/backup/source controls, no production or Docker process calls."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import create_autospec

import pytest

from scripts.release_lib import state
from scripts.release_lib.contracts import (
    Backup,
    Database,
    Deadlines,
    Plan,
    ReleaseError,
    canonical,
    digest,
)
from scripts.release_lib.engine import Engine, Operations
from scripts.release_lib.gates import CORE_CHECKS, SourceGate, backup
from scripts.release_lib.state import Child, Current, Store, atomic
from tests.release_helpers import SOURCE, bundle, receipt

NOW = datetime(2026, 12, 11, 12, tzinfo=UTC)


def controls(tmp_path, monkeypatch):
    artifact = bundle(tmp_path)
    store = Store(tmp_path / "private")
    previous = digest(b"previous")
    inventory = digest(b"inventory")
    store.update_current(Current(1, "owned", previous, inventory, False, None))
    proof = receipt(artifact)
    db = Database("123456", "synthetic", artifact.manifest.payload.schema_head)
    plan = Plan(
        1,
        artifact.manifest.release,
        "owned",
        previous,
        db,
        inventory,
        digest(canonical(proof.data())),
        SOURCE,
        Deadlines(1800, 900, 600, 300, 90, 120),
        artifact.manifest.runtime_identity,
        proof.image_proof.engine,
    )
    path = tmp_path / "manual.dump"
    path.write_bytes(b"owned snapshot")
    stamp = datetime.now(UTC).isoformat()
    snapshot = Backup(
        1,
        plan.identity,
        "1" * 32,
        db,
        previous,
        str(path),
        digest(path.read_bytes()),
        path.stat().st_size,
        stamp,
        stamp,
        digest(b"TOC"),
        "a" * 64,
        "pg_dump (PostgreSQL) 16.11",
        "pg_dump-custom",
    )
    ops = create_autospec(Operations, instance=True)
    ops.inventory.return_value = inventory
    ops.database.return_value = db
    ops.toc.return_value = "TOC"
    ops.confirmed.return_value = True
    ops.not_started.return_value = False
    ops.children_stopped.return_value = True
    gate = create_autospec(SourceGate, instance=True)
    identity = create_autospec(state.process_identity, return_value="boot:1")
    monkeypatch.setattr(state, "process_identity", identity)
    from scripts.release_lib import engine

    monkeypatch.setattr(engine, "process_identity", identity)
    return artifact, store, plan, proof, snapshot, ops, gate


def test_source_checks_not_artifact_receipt_and_no_lock_before_rejection(tmp_path, monkeypatch):
    artifact, store, plan, proof, snapshot, ops, gate = controls(tmp_path, monkeypatch)
    gate.shipping.side_effect = ReleaseError("source_not_approved_merged")
    with pytest.raises(ReleaseError, match="source_not_approved_merged"):
        Engine(store, ops, gate).begin(plan, proof, snapshot, artifact)
    assert not (store.root / "lock").exists()
    ops.execute.assert_not_called()


@pytest.mark.parametrize("bad", ["age", "future", "hash", "database", "previous", "toc"])
def test_backup_guards_have_valid_control(tmp_path, monkeypatch, bad):
    artifact, store, plan, proof, snapshot, ops, gate = controls(tmp_path, monkeypatch)
    stamp = NOW.isoformat()
    snapshot = replace(snapshot, started=stamp, completed=stamp)
    backup(snapshot, plan, snapshot.run, plan.database, plan.previous, "TOC", NOW)
    if bad == "age":
        snapshot = replace(
            snapshot,
            started=(NOW - timedelta(hours=2)).isoformat(),
            completed=(NOW - timedelta(hours=2)).isoformat(),
        )
    if bad == "future":
        snapshot = replace(snapshot, completed=(NOW + timedelta(seconds=1)).isoformat())
    if bad == "hash":
        snapshot = replace(snapshot, sha256=digest(b"changed"))
    if bad == "database":
        snapshot = replace(snapshot, database=replace(plan.database, cluster="999"))
    if bad == "previous":
        snapshot = replace(snapshot, previous=digest(b"foreign"))
    if bad == "toc":
        snapshot = replace(snapshot, toc=digest(b"empty"))
    with pytest.raises(ReleaseError):
        backup(snapshot, plan, snapshot.run, plan.database, plan.previous, "TOC", NOW)


def test_exact_order_and_terminal_unlock(tmp_path, monkeypatch):
    artifact, store, plan, proof, snapshot, ops, gate = controls(tmp_path, monkeypatch)
    engine = Engine(store, ops, gate)
    run = engine.begin(plan, proof, snapshot, artifact)
    done = engine.drive(run, artifact)
    assert done.state == "ACTIVE" and not (store.root / "lock").exists()
    assert [call.args[0] for call in ops.execute.call_args_list] == [
        "stage",
        "gate_on",
        "stop",
        "migrate",
        "reset",
        "workers",
        "bot",
        "static",
        "smoke",
        "gate_off",
    ]
    assert store.current().release == artifact.manifest.release
    assert store.read(run.id).original_backup == snapshot


@pytest.mark.parametrize("diagnostics", ["available", "unavailable"])
def test_worker_failure_reaches_actor_through_drive(tmp_path, monkeypatch, diagnostics):
    from scripts.release_lib import probe_observation as observation

    artifact, store, plan, proof, snapshot, ops, gate = controls(tmp_path, monkeypatch)
    engine = Engine(store, ops, gate)
    run = engine.begin(plan, proof, snapshot, artifact)
    failure = observation.probe_failure(ReleaseError("probe_protocol"), 137, b"", b"private-raw")
    worker = {
        "role": "worker",
        "state": "exited",
        "exit": "nonzero",
        "oom": False,
        "cause": "unknown",
        "capture_state": "read",
        "records": [],
    }
    failure.role_observations = [worker, {**worker, "extra": "private-field"}]
    failure.add_note("private-note")
    failure.detail = "private-attribute"

    def execute(action, current, sealed):
        if action == "workers":
            raise failure

    ops.execute.side_effect = execute
    with pytest.raises(ReleaseError, match="^probe_protocol$") as caught:
        engine.drive(run, artifact)
    saved = store.read(run.id)
    assert (saved.state, saved.action, saved.error) == ("HOLD", "workers", "probe_protocol")
    assert store.current().active_run == run.id and (store.root / "lock").is_dir()
    assert [call.args[0] for call in ops.execute.call_args_list].count("workers") == 1
    assert ops.execute.call_args.args[0] == "workers"
    assert caught.value.__cause__ is failure
    status = observation.actor_failure_status(caught.value)
    assert observation.actor_failure_code(status) == "probe_protocol"
    path = tmp_path / "outcome"
    if diagnostics == "unavailable":
        path = tmp_path / "absent" / "outcome"
        with pytest.raises(ReleaseError, match="^unsafe_state$"):
            observation.write_actor(path, caught.value)
        assert observation.read_actor(path) is None
        assert observation.actor_failure_code(status) == "probe_protocol"
        return
    observation.write_actor(path, caught.value)
    assert observation.read_actor(path) == {
        "version": 1,
        "code": "probe_protocol",
        "probe": {"exit_status": "other", "stdout": "exit_body_mismatch", "stderr": []},
        "roles": [worker],
    }
    assert b"private-" not in path.read_bytes()
    assert b"private-" not in store.path(run.id).read_bytes()


@pytest.mark.parametrize("kind", ["failure", "cancellation"])
def test_unknown_or_cancelled_action_keeps_lock_and_receipt(tmp_path, monkeypatch, kind):
    artifact, store, plan, proof, snapshot, ops, gate = controls(tmp_path, monkeypatch)
    engine = Engine(store, ops, gate)
    run = engine.begin(plan, proof, snapshot, artifact)
    ops.execute.side_effect = (
        ReleaseError("native_outcome_unknown") if kind == "failure" else KeyboardInterrupt()
    )
    with pytest.raises(ReleaseError if kind == "failure" else KeyboardInterrupt):
        engine.drive(run, artifact)
    saved = store.read(run.id)
    assert saved.action == "stage" and (store.root / "lock").is_dir()
    assert store.current().active_run == run.id
    with pytest.raises(ReleaseError, match="owner_alive"):
        engine.recover(saved, artifact)
    assert ops.execute.call_count == 1


def test_live_owned_child_blocks_takeover_and_recover_is_readonly(tmp_path, monkeypatch):
    artifact, store, plan, proof, snapshot, ops, gate = controls(tmp_path, monkeypatch)
    engine = Engine(store, ops, gate)
    run = engine.begin(plan, proof, snapshot, artifact)
    run = store.advance(run, "HOLD", action="migrate")
    child = Child("migrate", 12345, "child:1", "owned-migration", None)
    atomic(store.runs / (run.id + "-migrate.child.json"), child.data())
    state.process_identity.side_effect = lambda pid: "child:1" if pid == 12345 else None
    before = store.path(run.id).read_bytes()
    with pytest.raises(ReleaseError, match="child_alive"):
        engine.recover(run, artifact)
    state.process_identity.side_effect = lambda pid: None
    ops.children_stopped.return_value = False
    with pytest.raises(ReleaseError, match="child_alive"):
        engine.recover(run, artifact)
    ops.children_stopped.return_value = True
    assert engine.recover(run, artifact) == "SCHEMA_READY"
    assert store.path(run.id).read_bytes() == before
    ops.execute.assert_not_called()


def test_renewal_preserves_original_snapshot_and_taint_cross_run(tmp_path, monkeypatch):
    artifact, store, plan, proof, snapshot, ops, gate = controls(tmp_path, monkeypatch)
    engine = Engine(store, ops, gate)
    run = engine.begin(plan, proof, snapshot, artifact)
    store.update_current(replace(store.current(), tainted=True))
    original = run.original_backup
    path = tmp_path / "renewal.dump"
    path.write_bytes(b"new snapshot")
    renewal = replace(
        snapshot, path=str(path), sha256=digest(path.read_bytes()), size=path.stat().st_size
    )
    run = engine.renew(run, renewal)
    assert run.original_backup == original and run.renewals == (renewal,)
    reopened = Store(store.root)
    assert reopened.current().tainted is True
    assert reopened.read(run.id).original_backup.path != renewal.path


def test_shipping_uses_latest_each_required_check(monkeypatch):
    gate = SourceGate()
    valid = [
        {
            "id": i + 10,
            "name": name,
            "head_sha": SOURCE,
            "app": {"slug": "github-actions"},
            "status": "completed",
            "conclusion": "success",
        }
        for i, name in enumerate(CORE_CHECKS)
    ]
    data = [
        {"status": "ahead"},
        [{"merged_at": "recorded", "base": {"ref": "main"}}],
        {"total_count": len(valid), "check_runs": valid},
    ]
    api = create_autospec(gate.api, side_effect=data)
    monkeypatch.setattr(gate, "api", api)
    gate.shipping(SOURCE)
    failed = {**valid[0], "id": 100, "conclusion": "failure"}
    api.side_effect = [
        data[0],
        data[1],
        {"total_count": len(valid) + 1, "check_runs": [failed, *valid]},
    ]
    with pytest.raises(ReleaseError, match="source_checks"):
        gate.shipping(SOURCE)


def test_ambiguous_migration_commit_reconciles_then_explicit_resume_never_replays(
    tmp_path, monkeypatch
):
    artifact, store, plan, proof, snapshot, ops, gate = controls(tmp_path, monkeypatch)
    old = Database(plan.database.cluster, plan.database.name, "20261210_whois_intents")
    plan = replace(plan, database=old)
    snapshot = replace(snapshot, plan=plan.identity, database=old)
    ops.database.return_value = old
    engine = Engine(store, ops, gate)
    run = engine.begin(plan, proof, snapshot, artifact)

    def effect(action, current, sealed):
        if action == "migrate":
            ops.database.return_value = Database(
                old.cluster, old.name, artifact.manifest.payload.schema_head
            )
            raise KeyboardInterrupt

    ops.execute.side_effect = effect
    with pytest.raises(KeyboardInterrupt):
        engine.drive(run, artifact)
    saved = store.read(run.id)
    assert saved.action == "migrate"
    state.process_identity.return_value = "boot:2"
    assert engine.recover(saved, artifact) == "SCHEMA_READY"
    ops.execute.side_effect = None
    completed = engine.resume(saved, artifact, "SCHEMA_READY")
    assert completed.state == "ACTIVE"
    assert [c.args[0] for c in ops.execute.call_args_list].count("migrate") == 1
    assert completed.original_backup == snapshot


def test_expired_backup_between_actions_can_be_renewed_without_replaying_stage(
    tmp_path, monkeypatch
):
    artifact, store, plan, proof, snapshot, ops, gate = controls(tmp_path, monkeypatch)
    engine = Engine(store, ops, gate)
    run = engine.begin(plan, proof, snapshot, artifact)
    # The stage acknowledgement was durable. Next boundary stops before gate_on.
    run = store.advance(run, "STAGED", action=None)
    old = datetime.now(UTC) - timedelta(hours=2)
    expired = replace(snapshot, started=old.isoformat(), completed=old.isoformat())
    run = store.save(replace(run, original_backup=expired))
    with pytest.raises(ReleaseError, match="backup_stale"):
        engine.drive(run, artifact)
    assert (store.root / "lock").exists()
    state.process_identity.return_value = "boot:2"
    assert engine.recover(run, artifact) == "STAGED"
    renewed = replace(
        snapshot,
        path=snapshot.path,
        started=datetime.now(UTC).isoformat(),
        completed=datetime.now(UTC).isoformat(),
    )
    result = engine.resume(run, artifact, "STAGED", renewed)
    assert result.state == "ACTIVE"
    assert "stage" not in [call.args[0] for call in ops.execute.call_args_list]
    assert result.original_backup == expired and result.renewals == (renewed,)


def test_new_release_captures_persistent_taint_and_runs_reset_before_writers(tmp_path, monkeypatch):
    artifact, store, plan, proof, snapshot, ops, gate = controls(tmp_path, monkeypatch)
    store.update_current(replace(store.current(), tainted=True))
    engine = Engine(store, ops, gate)
    run = engine.begin(plan, proof, snapshot, artifact)
    assert run.reset_required is True
    result = engine.drive(run, artifact)
    actions = [c.args[0] for c in ops.execute.call_args_list]
    assert actions.index("reset") < actions.index("workers") < actions.index("bot")
    assert result.reset_confirmed and not Store(store.root).current().tainted


def test_known_backup_child_must_stop_before_lock(tmp_path, monkeypatch):
    artifact, store, plan, proof, snapshot, ops, source = controls(tmp_path, monkeypatch)
    ops.children_stopped.return_value = False
    with pytest.raises(ReleaseError, match="child_alive"):
        Engine(store, ops, source).begin(plan, proof, snapshot, artifact)
    assert not (store.root / "lock").exists()
    assert store.current().active_run is None
    ops.execute.assert_not_called()


def test_current_pointer_failure_preserves_run_and_immutable_manifest(tmp_path, monkeypatch):
    original_identity = state.process_identity
    artifact, store, plan, proof, snapshot, ops, source = controls(tmp_path, monkeypatch)
    original_update = store.update_current
    update = create_autospec(store.update_current, side_effect=OSError("synthetic pointer failure"))
    monkeypatch.setattr(store, "update_current", update)
    with pytest.raises(OSError, match="synthetic pointer failure"):
        Engine(store, ops, source).begin(plan, proof, snapshot, artifact)
    assert (store.root / "lock/owner.json").is_file()
    run = store.read(snapshot.run)
    assert run.state == "PREPARED" and run.manifest == artifact.manifest
    ops.execute.assert_not_called()
    monkeypatch.setattr(store, "update_current", original_update)
    from scripts.release_lib import engine

    # A later controller may have the same PID, but not the recorded start epoch.
    identity = create_autospec(original_identity, return_value="boot:2")
    monkeypatch.setattr(state, "process_identity", identity)
    monkeypatch.setattr(engine, "process_identity", identity)
    completed = Engine(store, ops, source).resume(run, artifact, "PREPARED")
    assert completed.state == "ACTIVE" and store.current().active_run is None
    assert not (store.root / "lock").exists()


@pytest.mark.parametrize("pointer_cleared", [False, True])
def test_terminal_cutover_recovery_checks_live_tuple_without_replaying_actions(
    tmp_path, monkeypatch, pointer_cleared
):
    artifact, store, plan, proof, snapshot, ops, source = controls(tmp_path, monkeypatch)
    controller = Engine(store, ops, source)
    run = controller.begin(plan, proof, snapshot, artifact)
    # Crash after ACTIVE was durable, possibly after the current pointer was cleared.
    run = store.advance(run, "ACTIVE", action=None, reset_confirmed=True)
    store.update_current(
        replace(
            store.current(),
            release=artifact.manifest.release,
            active_run=None if pointer_cleared else run.id,
        )
    )
    state.process_identity.return_value = "boot:2"
    journal = store.path(run.id).read_bytes()
    ops.confirmed.return_value = False
    with pytest.raises(ReleaseError, match="outcome_unknown"):
        controller.recover(run, artifact)
    assert store.path(run.id).read_bytes() == journal
    ops.confirmed.return_value = True
    assert controller.recover(run, artifact) == "ACTIVE"
    completed = controller.resume(run, artifact, "ACTIVE")
    assert completed.state == "ACTIVE"
    ops.execute.assert_not_called()
    assert store.current().active_run is None
    assert not (store.root / "lock").exists()
    assert {call.args[0] for call in ops.confirmed.call_args_list} >= {"smoke", "gate_off"}


def test_known_not_switched_static_requires_explicit_resume_and_unknown_stays_locked(
    tmp_path, monkeypatch
):
    artifact, store, plan, proof, snapshot, ops, source = controls(tmp_path, monkeypatch)
    controller = Engine(store, ops, source)
    run = controller.begin(plan, proof, snapshot, artifact)
    run = store.advance(run, "BACKEND_READY", action="static", reset_confirmed=True)
    state.process_identity.return_value = "boot:2"
    ops.confirmed.return_value = False
    original = store.path(run.id).read_bytes()
    with pytest.raises(ReleaseError, match="outcome_unknown"):
        controller.recover(run, artifact)
    assert (store.root / "lock").is_dir()
    ops.not_started.return_value = True
    assert controller.recover(run, artifact) == "BACKEND_READY"
    assert store.path(run.id).read_bytes() == original
    ops.execute.assert_not_called()
    ops.confirmed.side_effect = (
        lambda action, current, sealed: action != "static" or ops.execute.called
    )
    result = controller.resume(run, artifact, "BACKEND_READY")
    assert result.state == "ACTIVE"
    assert [call.args[0] for call in ops.execute.call_args_list] == ["static", "smoke", "gate_off"]


def test_stored_release_binding_and_all_staged_contracts_survive_current_rollback(tmp_path):
    current = bundle(tmp_path / "current")
    older = bundle(tmp_path / "older", source="b" * 40)
    store = Store(tmp_path / "private")
    directory = store.root / "bundles"
    directory.mkdir()
    current.stage(directory / current.manifest.release[7:])
    older.stage(directory / older.manifest.release[7:])
    assert store.bundle(current.manifest.release).manifest == current.manifest
    # An older/failed/rolled-back artifact can retain reachable chunks even when
    # Current points at another pair. Dropping that contract is not permitted.
    with pytest.raises(ReleaseError, match="retained_contract_missing"):
        store.retained_contracts(current.manifest.payload)
    candidate = replace(
        current.manifest.payload,
        retained=(*current.manifest.payload.retained, *older.manifest.payload.retained),
    )
    candidate.validate()
    store.retained_contracts(candidate)
    wrong = digest(b"wrong-directory")
    older.stage(directory / wrong[7:])
    with pytest.raises(ReleaseError, match="stored_release_identity"):
        store.bundle(wrong)
    with pytest.raises(ReleaseError, match="stored_release_identity"):
        store.retained_contracts(candidate)
