"""Real independent controllers contend for one Store; no external effects."""

import asyncio
import multiprocessing
import os
import queue
from dataclasses import replace
from pathlib import Path
from unittest.mock import create_autospec, patch

import pytest

from scripts.release_lib import engine, state
from scripts.release_lib.bundle import Bundle
from scripts.release_lib.engine import Engine, Operations
from scripts.release_lib.gates import SourceGate
from scripts.release_lib.state import Store
from tests.release_helpers import bundle
from tests.unit.test_release_state import controls


def contender(root, artifact_root, run_id, mode, entered, release):
    store = Store(Path(root))
    artifact = Bundle.open(Path(artifact_root))
    run = store.read(run_id)
    ops = create_autospec(Operations, instance=True)
    ops.inventory.return_value = run.plan.inventory
    ops.database.return_value = run.plan.database
    ops.toc.return_value = "TOC"
    ops.confirmed.return_value = True
    ops.not_started.return_value = False

    def children(current):
        entered.put(("checked", os.getpid()))
        assert release.wait(10), "parent did not release controlled observation"
        return True

    def dispatch(action, current, sealed):
        entered.put(("dispatch", os.getpid(), action))
        raise KeyboardInterrupt

    def rollback(current, sealed):
        dispatch("rollback", current, sealed)

    ops.children_stopped.side_effect = children
    ops.execute.side_effect = dispatch
    ops.rollback.side_effect = rollback
    identity = create_autospec(state.process_identity, side_effect=lambda pid: f"boot:{pid}")
    source = create_autospec(SourceGate, instance=True)
    with (
        patch.object(state, "process_identity", identity),
        patch.object(engine, "process_identity", identity),
    ):
        try:
            controller = Engine(store, ops, source)
            if mode == "resume":
                controller.resume(run, artifact, "OLD_STOPPED")
            else:
                controller.rollback(run, artifact, run.plan.previous)
        except KeyboardInterrupt:
            entered.put(("ended", os.getpid(), "cancelled"))
        except state.ReleaseError as error:
            entered.put(("ended", os.getpid(), str(error)))


@pytest.mark.parametrize("second_mode", ["resume", "rollback"])
def test_only_one_process_can_take_over_and_dispatch(tmp_path, monkeypatch, second_mode):
    artifact, store, plan, proof, snapshot, ops, source = controls(tmp_path, monkeypatch)
    previous = bundle(tmp_path / "previous", source="b" * 40)
    previous.stage(store.root / "bundles" / previous.manifest.release[7:])
    plan = replace(plan, previous=previous.manifest.release)
    snapshot = replace(snapshot, plan=plan.identity, previous=plan.previous)
    store.update_current(replace(store.current(), release=plan.previous))
    run = Engine(store, ops, source).begin(plan, proof, snapshot, artifact)
    run = store.advance(run, "OLD_STOPPED")
    before = {
        p: p.read_bytes()
        for p in (store.path(run.id), store.root / "current.json", store.root / "lock/owner.json")
    }
    ctx = multiprocessing.get_context("spawn")
    observed, release = ctx.Queue(), ctx.Event()
    common = (str(store.root), str(artifact.root), run.id)
    first = ctx.Process(target=contender, args=(*common, "resume", observed, release))
    second = ctx.Process(target=contender, args=(*common, second_mode, observed, release))
    events = []
    try:
        first.start()
        events.append(observed.get(timeout=10))
        assert events[-1][0] == "checked"
        second.start()
        # Fixed code rejects this contender without journal writes. Without the
        # guard both have passed the old owner check and wait at the same barrier.
        events.append(observed.get(timeout=10))
        assert events[-1][0] in ("checked", "ended")
        if events[-1][0] == "ended":
            assert all(p.read_bytes() == raw for p, raw in before.items())
        release.set()
        first.join(10)
        second.join(10)
        assert first.exitcode == second.exitcode == 0
        while True:
            try:
                events.append(observed.get(timeout=0.1))
            except queue.Empty:
                break
        dispatched = [event for event in events if event[0] == "dispatch"]
        assert len(dispatched) == 1, ("DOUBLE_DISPATCH", events)
        assert dispatched[0][2] == "migrate"  # An admitted positive, not two rejects.
        assert sum(event[0] == "ended" for event in events) == 2
        assert store.read(run.id).action == "migrate"
        assert (store.root / "lock/owner.json").is_file()  # Cancellation never unlocks.
    finally:
        release.set()
        for process in (first, second):
            if process.pid is not None:
                if process.is_alive():
                    process.terminate()
                process.join(2)
        observed.close()
        observed.join_thread()


@pytest.mark.parametrize("error", [KeyboardInterrupt, asyncio.CancelledError])
def test_guard_is_persistent_and_cancellation_releases_only_fd(tmp_path, error):
    store = Store(tmp_path / "private")
    with pytest.raises(error), store.exclusive():
        inode = (store.root / "ownership.guard").stat().st_ino
        with pytest.raises(state.ReleaseError, match="release_busy"), Store(store.root).exclusive():
            pytest.fail("another fd entered the held guard")
        raise error
    with Store(store.root).exclusive():
        assert (store.root / "ownership.guard").stat().st_ino == inode


@pytest.mark.parametrize("kind", ["symlink", "hardlink", "permissions", "directory"])
def test_unsafe_guard_never_admits_controller(tmp_path, kind):
    store = Store(tmp_path / "private")
    path = store.root / "ownership.guard"
    if kind == "directory":
        path.mkdir()
    elif kind == "symlink":
        outside = tmp_path / "outside"
        outside.write_bytes(b"not a guard")
        path.symlink_to(outside)
    else:
        path.write_bytes(b"")
        path.chmod(0o600 if kind == "hardlink" else 0o644)
        if kind == "hardlink":
            os.link(path, store.root / "another-name")
    with pytest.raises((OSError, state.ReleaseError)), store.exclusive():
        pytest.fail("unsafe lock admitted")
    assert not (store.root / "lock").exists()


def test_apply_preflight_and_current_validation_are_inside_exclusion(tmp_path, monkeypatch):
    from contextlib import contextmanager

    from scripts.release_lib.contracts import digest

    artifact, store, plan, proof, snapshot, ops, source = controls(tmp_path, monkeypatch)
    original = store.exclusive
    later = replace(store.current(), release=digest(b"competing completed release"))

    @contextmanager
    def delayed():
        # A previously reviewed plan waited while a different run completed.
        store.update_current(later)
        with original():
            yield

    def preflight(sealed):
        with pytest.raises(state.ReleaseError, match="release_busy"), Store(store.root).exclusive():
            pytest.fail("preflight ran outside exclusion")

    ops.preflight.side_effect = preflight
    monkeypatch.setattr(store, "exclusive", create_autospec(original, side_effect=delayed))
    with pytest.raises(state.ReleaseError, match="plan_inventory"):
        Engine(store, ops, source).begin(plan, proof, snapshot, artifact)
    assert store.current() == later
    assert not store.path(snapshot.run).exists() and not (store.root / "lock").exists()
    ops.execute.assert_not_called()


@pytest.mark.parametrize("mode", ["resume", "rollback"])
def test_stale_run_cannot_overwrite_new_journal(tmp_path, monkeypatch, mode):
    artifact, store, plan, proof, snapshot, ops, source = controls(tmp_path, monkeypatch)
    previous = bundle(tmp_path / "previous", source="b" * 40)
    previous.stage(store.root / "bundles" / previous.manifest.release[7:])
    plan = replace(plan, previous=previous.manifest.release)
    snapshot = replace(snapshot, plan=plan.identity, previous=plan.previous)
    store.update_current(replace(store.current(), release=plan.previous))
    controller = Engine(store, ops, source)
    stale = controller.begin(plan, proof, snapshot, artifact)
    current = store.advance(stale, "OLD_STOPPED")
    state.process_identity.return_value = "boot:2"
    before = {
        p: p.read_bytes()
        for p in (store.path(stale.id), store.root / "current.json", store.root / "lock/owner.json")
    }
    with pytest.raises(state.ReleaseError, match="run_changed"):
        if mode == "resume":
            controller.resume(stale, artifact, "PREPARED")
        else:
            controller.rollback(stale, artifact, stale.plan.previous)
    assert all(p.read_bytes() == raw for p, raw in before.items())
    assert store.read(current.id) == current
    ops.execute.assert_not_called()
    ops.rollback.assert_not_called()
