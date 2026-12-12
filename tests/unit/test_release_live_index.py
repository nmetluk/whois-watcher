"""Real recovery/Native/receipts: changing only live index must not retain ACTIVE."""

import shutil
from dataclasses import replace
from pathlib import Path
from unittest.mock import create_autospec

import pytest

from scripts.release_lib import native, state
from scripts.release_lib.contracts import MAX_JSON, ReleaseError
from scripts.release_lib.engine import Engine
from scripts.release_lib.native import Native
from scripts.release_lib.smoke import Smoke
from scripts.release_lib.state import atomic
from tests.unit.test_release_portable import target
from tests.unit.test_release_smoke import endpoint
from tests.unit.test_release_state import controls


@pytest.mark.parametrize("stage", ["active", "active_pointer_cleared", "smoke", "gate_off"])
def test_recovery_requires_current_live_index_with_valid_receipts(tmp_path, monkeypatch, stage):
    artifact, store, plan, proof, snapshot, ops, source = controls(tmp_path, monkeypatch)
    run = Engine(store, ops, source).begin(plan, proof, snapshot, artifact)
    active = stage.startswith("active")
    run = store.advance(
        run,
        "ACTIVE" if active else "ENTRY_ACTIVE" if stage == "smoke" else "VERIFIED",
        action=None if active else stage,
        reset_confirmed=True,
    )
    if active:
        store.update_current(
            replace(
                store.current(),
                release=artifact.manifest.release,
                active_run=None if stage == "active_pointer_cleared" else run.id,
            )
        )
    adapter = Native(target(tmp_path), store)
    shutil.copytree(artifact.root / "frontend", adapter.target.static)
    monkeypatch.setattr(
        native, "observed_engine", create_autospec(native.observed_engine, return_value=plan.engine)
    )
    for name, result in (
        ("data_unchanged", True),
        ("children_stopped", True),
        ("inventory", plan.inventory),
        ("_readiness", ()),
    ):
        monkeypatch.setattr(
            adapter, name, create_autospec(getattr(adapter, name), return_value=result)
        )
    state.process_identity.return_value = "boot:2"
    atomic(
        store.runs / (run.id + "-open.json"),
        {
            "release": artifact.manifest.release,
            "index": artifact.manifest.payload.index,
            "auth": 401,
        },
    )
    controller = Engine(store, adapter, source)
    index = Path(adapter.target.static) / "index.html"
    original = index.read_bytes()
    expected = "ACTIVE" if active or stage == "gate_off" else "VERIFIED"
    with endpoint(artifact) as (url, mode, seen):
        mode["closed"] = False
        Smoke(replace(adapter.target, private_url=url), artifact, store, run.id).assets()
        assert controller.recover(run, artifact) == expected
        protected = [
            store.path(run.id),
            store.root / "current.json",
            store.root / "lock/owner.json",
            *store.runs.glob(run.id + "-*.json"),
        ]
        before = {p: p.read_bytes() for p in protected}
        requests = len(seen)
        for kind in ("foreign", "same_size", "missing", "symlink", "oversized"):
            index.unlink()
            if kind == "foreign":
                index.write_bytes(b"wrong live index")
            elif kind == "same_size":
                index.write_bytes(b"x" * len(original))
            elif kind == "symlink":
                index.symlink_to(artifact.root / "frontend/index.html")
            elif kind == "oversized":
                with index.open("wb") as oversized:
                    oversized.truncate(MAX_JSON + 1)  # Owned sparse fixture, no disk filling.
            with pytest.raises(ReleaseError):
                controller.recover(run, artifact)
            with pytest.raises(ReleaseError):
                controller.resume(run, artifact, expected)
            assert all(p.read_bytes() == raw for p, raw in before.items())
            assert len(seen) == requests  # Local proof, never another HTTP observation/replay.
            index.unlink(missing_ok=True)
            index.write_bytes(original)
            assert controller.recover(run, artifact) == expected
