"""Actual captured reference is migration-bound and part of agent identity."""

import json
import shutil
from pathlib import Path

import pytest

from scripts.release_lib.transport import agent_hash
from src.services.restore_schema import reference


def test_real_capture_migration_drift_and_reference_tamper_change_agent_identity(tmp_path):
    root = Path(__file__).resolve().parents[2]
    expected = reference(root)
    for folder in ("src", "scripts", "migrations"):
        shutil.copytree(
            root / folder, tmp_path / folder, ignore=shutil.ignore_patterns("__pycache__")
        )
    assert reference(tmp_path) == expected
    original = agent_hash(tmp_path)
    path = tmp_path / "src/db/repositories/restore_schema_profile.json"
    value = json.loads(path.read_bytes())
    value["catalog"] = "sha256:" + "0" * 64
    path.write_text(json.dumps(value))
    assert agent_hash(tmp_path) != original
    # A private profile expecting the original agent identity cannot silently
    # accept a rewritten reference. Migration drift independently fails closed.
    migration = next((tmp_path / "migrations/versions").glob("*.py"))
    migration.write_bytes(migration.read_bytes() + b"\n# controlled migration drift\n")
    with pytest.raises(ValueError, match="profile_migrations"):
        reference(tmp_path)
