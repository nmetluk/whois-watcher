"""ADR051 boundary: schema expansion cannot start pre051 roles, even with history disabled."""

from dataclasses import replace
from pathlib import Path
from unittest.mock import create_autospec

import pytest

from scripts.release_lib import native
from scripts.release_lib.bundle import schema_history
from scripts.release_lib.contracts import Database, ReleaseError
from scripts.release_lib.engine import Engine
from scripts.release_lib.native import Native
from scripts.release_lib.runner import Runner
from scripts.release_lib.smoke import Smoke
from src.utils.restore_sql import HEAD
from tests import release_helpers
from tests.unit.test_release_portable import target
from tests.unit.test_release_state import controls


@pytest.mark.parametrize("pre051", [False, True])
def test_native_rollback_schema_gate_before_any_old_stop_or_start(tmp_path, monkeypatch, pre051):
    artifact, store, plan, proof, snapshot, ops, source = controls(tmp_path, monkeypatch)
    # Synthetic sealed OCI helper; change only the actual artifact's schema contract.
    if pre051:
        history = schema_history(Path(__file__).resolve().parents[2])
        old = "20261211_freshness"
        history["head"] = old
        monkeypatch.setattr(
            release_helpers, "schema_history", create_autospec(schema_history, return_value=history)
        )
    previous = release_helpers.bundle(tmp_path / "previous", source="b" * 40)
    previous.stage(store.root / "bundles" / previous.manifest.release[7:])
    plan = replace(plan, previous=previous.manifest.release)
    snapshot = replace(snapshot, plan=plan.identity, previous=plan.previous)
    store.update_current(replace(store.current(), release=plan.previous))
    run = Engine(store, ops, source).begin(plan, proof, snapshot, artifact)
    # Isolate native transport in this schema unit control; genuine OCI/engine proof
    # remains in the unchanged Release contract job.
    attest = create_autospec(native.attest)
    monkeypatch.setattr(native, "attest", attest)
    adapter = Native(target(tmp_path), store)
    Path(adapter.target.gate).parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    monkeypatch.setattr(
        adapter,
        "database",
        create_autospec(adapter.database, return_value=Database("123456", "synthetic", HEAD)),
    )
    execute = create_autospec(
        Runner.execute, side_effect=AssertionError("old process must not start")
    )
    monkeypatch.setattr(Runner, "execute", execute)
    reached = RuntimeError("positive: compatible artifact reached maintenance")
    maintenance = create_autospec(Smoke.maintenance, side_effect=reached)
    monkeypatch.setattr(Smoke, "maintenance", maintenance)
    assert HEAD == "20261214_domain_history"
    assert previous.manifest.payload.compatible_heads == (previous.manifest.payload.schema_head,)
    if pre051:
        with pytest.raises(ReleaseError, match="rollback_schema"):
            adapter.rollback(run, previous)
        maintenance.assert_not_called()
        assert store.current().tainted is False
    else:
        with pytest.raises(RuntimeError) as raised:
            adapter.rollback(run, previous)
        assert raised.value is reached
        maintenance.assert_called_once()
    execute.assert_not_called()
    attest.assert_called_once_with(
        previous.oci,
        previous.manifest.payload.source,
        previous.manifest.payload.identity,
        previous.manifest.archive,
    )
