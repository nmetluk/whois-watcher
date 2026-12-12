"""Real durable files/flock; process identity is a bounded non-Linux unit adapter."""

from __future__ import annotations

import dataclasses
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest

from scripts.release_lib import drill_state as state
from scripts.release_lib.drill_postgres import PG_ID, Resource
from scripts.release_lib.state import atomic
from scripts.release_lib.state import process_identity as actual_identity
from src.services.backup_store import BackupStore
from src.services.restore_contracts import PhysicalIdentity, TargetIdentity
from tests.unit.test_backup_store import HASH, archive


@pytest.fixture
def store(tmp_path: Path):
    with patch.object(state, "process_identity", autospec=True, return_value="synthetic-boot:1"):
        yield state.DrillStore(tmp_path / "journal", create=True)


def admit(store, tmp_path, run="1" * 32):
    source = archive(BackupStore(tmp_path / ("backup-" + run)))
    return store.admit(run, HASH, source)[0]


def verify(store, value):
    resource = Resource(
        1,
        value.run,
        "a" * 32,
        "ww-restore-" + value.run + "-" + "a" * 32,
        HASH,
        PG_ID,
        HASH,
        "b" * 64,
        "STARTED",
    )
    destination = TargetIdentity(
        "987654",
        "drill_" + value.run,
        160016,
        "UTF8",
        "C",
        "C",
        "c",
        None,
        value.archive.database.head,
        8192,
    )
    physical = PhysicalIdentity(
        destination.cluster,
        destination.database,
        destination.version,
        destination.encoding,
        destination.collate,
        destination.ctype,
        destination.provider,
        destination.locale_version,
    )
    for phase in state.TIMELINE[1:-1]:
        value = store.advance(
            value, phase, resource=resource, destination=destination, physical=physical
        )
    return store.finish(value, dataclasses.replace(resource, state="REMOVED"), HASH, "VERIFIED")


def test_readonly_absent_store_creates_nothing(tmp_path):
    root = tmp_path / "missing"
    with pytest.raises(FileNotFoundError):
        state.DrillStore(root)
    assert not root.exists()


def test_unowned_mutation_rejected_and_repeat_run_never_replays(store, tmp_path):
    with pytest.raises(ValueError, match="drill_not_owned"):
        admit(store, tmp_path)
    with store.exclusive():
        first = admit(store, tmp_path)
        second, created = store.admit(first.run, HASH, first.archive)
        assert second == first and created is False
        with pytest.raises(ValueError, match="drill_request_changed"):
            store.admit(first.run, "sha256:" + "c" * 64, first.archive)
        with pytest.raises(ValueError, match="drill_previous_unknown"):
            admit(store, tmp_path, "2" * 32)


def test_data_without_cleanup_cannot_advance_success_or_latest(store, tmp_path):
    with store.exclusive():
        value = admit(store, tmp_path)
        with pytest.raises(ValueError, match="drill_transition"):
            store.advance(value, "VERIFIED")
        with pytest.raises(ValueError, match="drill_finish_state"):
            store.finish(value, None, HASH, "VERIFIED")
        assert store.latest() is None


def test_actual_receipt_binding_and_only_full_success_advances_last_success(store, tmp_path):
    with store.exclusive():
        success = verify(store, admit(store, tmp_path))
        latest = store.latest()
        receipt = store.receipt(success.run)
        assert receipt.verified_at == receipt.finished_at
        assert latest.run == success.run and latest.verified_at == receipt.verified_at
        failed = admit(store, tmp_path, "2" * 32)
        failed = store.advance(failed, "CLEANING", error="source_invalid")
        failed = store.finish(failed, None, HASH, "FAILED", "source_invalid")
        assert store.latest() == latest and store.receipt(failed.run).verified_at is None
        assert store.status(success.run)["verifiedAt"] == receipt.verified_at
        assert store.status(failed.run)["verifiedAt"] is None
    # Corrupt receipt is not accepted just because journal/latest were successful.
    raw = json.loads((store.path(success.run) / "receipt.json").read_bytes())
    raw["termination"] = "sha256:" + "c" * 64
    atomic(store.path(success.run) / "receipt.json", raw)
    with pytest.raises(ValueError, match="receipt_binding"):
        store.latest()


def test_owner_loss_status_is_readonly_unknown_and_never_ttl_takeover(store, tmp_path):
    with store.exclusive():
        value = admit(store, tmp_path)
    path = store.path(value.run) / "journal.json"
    before = path.read_bytes()
    with patch.object(state, "process_identity", autospec=actual_identity, return_value=None):
        status = store.status(value.run)
        assert status["state"] == "UNKNOWN" and status["error"] == "owner_lost"
        assert path.read_bytes() == before
        with store.exclusive(), pytest.raises(ValueError, match="drill_previous_unknown"):
            admit(store, tmp_path, "2" * 32)


def test_unknown_requires_explicit_retirement_not_normal_finish(store, tmp_path):
    with store.exclusive():
        value = admit(store, tmp_path)
        value = store.advance(value, "UNKNOWN", error="resource_unknown")
        with pytest.raises(ValueError, match="drill_unknown_requires_retire"):
            store.advance(value, "CLEANING")
        with pytest.raises(ValueError, match="drill_finish_state"):
            store.finish(value, None, HASH, "FAILED")
        with patch.object(state, "process_identity", autospec=actual_identity, return_value=None):
            assert store.status(value.run)["error"] == "resource_unknown"


def test_stale_transition_and_foreign_resource_do_not_mutate_journal(store, tmp_path):
    with store.exclusive():
        value = admit(store, tmp_path)
        advanced = store.advance(value, "RECEIVING")
        with pytest.raises(ValueError, match="drill_stale_transition"):
            store.advance(value, "RECEIVING")
        resource = Resource(
            1,
            "2" * 32,
            "a" * 32,
            "ww-restore-" + "2" * 32 + "-" + "a" * 32,
            HASH,
            PG_ID,
            HASH,
            None,
            "PLANNED",
        )
        with pytest.raises(ValueError, match="drill_resource"):
            store.advance(advanced, "SOURCE_PINNED", resource=resource)
        assert store.read(value.run) == advanced


def test_run_symlink_is_rejected_even_to_an_owned_private_journal(store, tmp_path):
    with store.exclusive():
        value = admit(store, tmp_path)
    alias = store.path("2" * 32)
    alias.symlink_to(store.path(value.run), target_is_directory=True)
    with pytest.raises(ValueError, match="drill_run_permissions"):
        store.status("2" * 32)


def test_retention_preserves_latest_success_and_unresolved_recovery_material(store, tmp_path):
    with store.exclusive():
        first = verify(store, admit(store, tmp_path))
        failure = admit(store, tmp_path, "2" * 32)
        failure = store.advance(failure, "CLEANING", error="source_invalid")
        failure = store.finish(failure, None, HASH, "FAILED", "source_invalid")
        old = (datetime.now(UTC) - timedelta(days=31)).isoformat()
        for value in (first, failure):
            receipt = dataclasses.replace(
                store.receipt(value.run),
                finished_at=old,
                verified_at=old if value.state == "VERIFIED" else None,
            )
            identity = state.digest(state.canonical(receipt.data()))
            atomic(store.path(value.run) / "receipt.json", receipt.data())
            atomic(
                store.path(value.run) / "journal.json",
                dataclasses.replace(value, finished_at=old, receipt=identity).data(),
            )
            if value.state == "VERIFIED":
                atomic(
                    store.root / "last-success.json",
                    state.LatestSuccess(1, value.run, identity, old).data(),
                )
        unknown = admit(store, tmp_path, "3" * 32)
        unknown = store.advance(unknown, "UNKNOWN", error="resource_unknown")
        store.prune()
        assert store.path(first.run).exists() and store.latest().run == first.run
        assert not store.path(failure.run).exists()
        assert store.path(unknown.run).exists()
        with pytest.raises(ValueError, match="drill_previous_unknown"):
            admit(store, tmp_path, "4" * 32)


def test_finish_requires_exclusion_before_writing_any_receipt(store, tmp_path):
    with store.exclusive():
        value = admit(store, tmp_path)
        value = store.advance(value, "CLEANING", error="source_invalid")
    before = (store.path(value.run) / "journal.json").read_bytes()
    with pytest.raises(ValueError, match="drill_not_owned"):
        store.finish(value, None, HASH, "FAILED", "source_invalid")
    assert not (store.path(value.run) / "receipt.json").exists()
    assert (store.path(value.run) / "journal.json").read_bytes() == before


def test_lost_cid_is_not_retired_by_a_reviewed_word_without_exact_identity(store, tmp_path):
    with store.exclusive():
        value = admit(store, tmp_path)
        planned = Resource(
            1,
            value.run,
            "a" * 32,
            "ww-restore-" + value.run + "-" + "a" * 32,
            HASH,
            PG_ID,
            HASH,
            None,
            "PLANNED",
        )
        value = store.advance(value, "UNKNOWN", resource=planned, error="resource_unknown")
        with pytest.raises(ValueError, match="drill_retire_unknown_identity"):
            store.finish(value, None, HASH, "RETIRED")
        assert store.read(value.run).state == "UNKNOWN"
        assert not (store.path(value.run) / "receipt.json").exists()


def test_two_actual_controllers_share_persistent_fd_exclusion(store):
    import subprocess
    import sys

    program = """
import sys
from pathlib import Path
from scripts.release_lib.drill_state import DrillStore
store=DrillStore(Path(sys.argv[1]))
try:
    with store.exclusive():
        print('OWNED',flush=True)
        sys.stdin.buffer.read(1)
except ValueError as error:
    print(str(error),flush=True)
"""
    first = subprocess.Popen(
        [sys.executable, "-u", "-c", program, str(store.root)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=False,
    )
    try:
        import select

        assert select.select([first.stdout], [], [], 3)[0]
        assert first.stdout.readline() == b"OWNED\n"
        inode = (store.root / "ownership.guard").stat().st_ino
        contender = subprocess.run(
            [sys.executable, "-u", "-c", program, str(store.root)],
            input=b"x",
            capture_output=True,
            timeout=3,
            check=True,
        )
        assert contender.stdout == b"drill_busy\n" and contender.stderr == b""
        assert (store.root / "ownership.guard").stat().st_ino == inode
        first.communicate(b"x", timeout=3)
        assert first.returncode == 0
        successor = subprocess.run(
            [sys.executable, "-u", "-c", program, str(store.root)],
            input=b"x",
            capture_output=True,
            timeout=3,
            check=True,
        )
        assert successor.stdout == b"OWNED\n" and successor.stderr == b""
        assert (store.root / "ownership.guard").stat().st_ino == inode
    finally:
        if first.poll() is None:
            first.terminate()
            first.communicate(timeout=3)
        for stream in (first.stdin, first.stdout, first.stderr):
            if stream is not None:
                stream.close()
