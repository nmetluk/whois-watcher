"""Actual journal/pipe lifecycle; autospec container and repository boundaries."""

from __future__ import annotations

import asyncio
import dataclasses
import os
import time
from unittest.mock import create_autospec, patch

import pytest

from scripts.release_lib import drill_execution as flow
from scripts.release_lib import drill_state
from scripts.release_lib.contracts import digest
from scripts.release_lib.drill_postgres import PG_ID, OwnedPostgres, Resource
from scripts.release_lib.state import atomic
from src.db.repositories.restore_target_inspection import TargetInspectionRepository
from src.services.backup_store import BackupStore
from src.services.restore_contracts import PhysicalIdentity, TargetIdentity
from src.services.restore_schema import SchemaReference
from tests.unit.test_backup_store import HASH, archive
from tests.unit.test_restore_transfer import read_pipe, wire


@pytest.fixture
def scenario(tmp_path):
    with patch.object(drill_state, "process_identity", autospec=True, return_value="fixture:1"):
        store = drill_state.DrillStore(tmp_path / "journal", create=True)
        source = BackupStore(tmp_path / "source")
        manifest = dataclasses.replace(archive(source), toc_sha256=digest(b"toc"))
        with store.exclusive():
            value, created = store.admit("1" * 32, HASH, manifest)
            assert created
            root = store.path(value.run)
            (root / "children").mkdir(mode=0o700)
            owner = create_autospec(OwnedPostgres, instance=True, spec_set=False)
            owner.root, owner.run, owner.resource = root, value.run, None
            owner.database = owner.user = "drill_" + value.run
            owner.remaining.return_value = 5
            resource = Resource(
                1,
                value.run,
                "a" * 32,
                "ww-restore-" + value.run + "-" + "a" * 32,
                HASH,
                PG_ID,
                HASH,
                "b" * 64,
                "CREATED",
            )

            async def create():
                owner.resource = resource
                atomic(root / "resource.json", resource.data())

            async def boot():
                owner.resource = dataclasses.replace(resource, state="STARTED")
                atomic(root / "resource.json", owner.resource.data())

            async def cleanup():
                owner.resource = dataclasses.replace(resource, state="REMOVED")
                atomic(root / "resource.json", owner.resource.data())
                return True

            owner.create.side_effect = create
            owner.boot.side_effect = boot
            owner.cleanup.side_effect = cleanup
            owner.exec.return_value = b"toc"
            repo = create_autospec(TargetInspectionRepository, instance=True, spec_set=True)
            physical = PhysicalIdentity(
                "987654", "drill_" + value.run, 160016, "UTF8", "C", "C", "c", None
            )
            target = TargetIdentity(
                physical.cluster,
                physical.database,
                physical.version,
                physical.encoding,
                physical.collate,
                physical.ctype,
                physical.provider,
                physical.locale_version,
                manifest.database.head,
                8192,
            )
            repo.physical_identity.return_value = physical
            repo.verify.return_value = target
            reference = SchemaReference(
                1,
                manifest.database.head,
                manifest.migrations,
                manifest.schema,
                "b" * 40,
                "approved synthetic PG16.16: alembic upgrade head",
            )
            fd, reader = read_pipe(wire((source.root / manifest.name).read_bytes()))
            try:
                with (
                    patch.object(flow, "OwnedPostgres", autospec=True, return_value=owner),
                    patch.object(flow, "inspection", autospec=True, return_value=repo),
                    patch.object(flow, "check_source", autospec=True),
                ):
                    yield (
                        store,
                        value,
                        owner,
                        repo,
                        flow.DrillExecution(
                            store, reference, time.monotonic() + 120, time.monotonic() + 150
                        ),
                        reader,
                    )
            finally:
                os.close(fd)


async def test_verified_only_after_actual_oracle_and_cleanup_with_source_preserved(scenario):
    store, value, owner, repo, execution, reader = scenario

    async def verify(*args):
        assert store.latest() is None
        assert store.read(value.run).state == "INSPECTING"
        assert (owner.root / "input.dump").stat().st_mode & 0o777 == 0o444
        assert args[1] == b"k" * 32
        return repo.verify.return_value

    repo.verify.side_effect = verify
    result = await execution.drive(value, reader)
    assert result.state == "VERIFIED" and result.cleanup_confirmed
    assert store.latest().run == value.run
    assert store.last_attempt().run == value.run
    repo.verify.assert_awaited_once()
    owner.cleanup.assert_awaited_once()
    assert not (owner.root / "input.dump").exists()
    assert not (owner.root / "oracle.key").exists()
    restore = owner.exec.await_args_list[1]
    assert restore.args[0][0:4] == [
        "pg_restore",
        "--single-transaction",
        "--exit-on-error",
        "--no-owner",
    ]
    assert "--no-acl" in restore.args[0]


@pytest.mark.parametrize("failure", ["inspect", "restore", "cleanup"])
async def test_failure_never_updates_verified_and_uncertainty_retains_spool(scenario, failure):
    store, value, owner, repo, execution, reader = scenario
    if failure == "inspect":
        repo.verify.side_effect = ValueError("private diagnostic never persisted")
    elif failure == "restore":
        owner.exec.side_effect = [b"toc", TimeoutError("outcome unknown")]
    else:
        owner.cleanup.return_value = False
        owner.cleanup.side_effect = None
    result = await execution.drive(value, reader)
    assert result.state == ("FAILED" if failure == "inspect" else "UNKNOWN")
    assert store.latest() is None
    assert (owner.root / "input.dump").exists() is (failure != "inspect")
    assert "private diagnostic" not in (owner.root / "journal.json").read_text()


async def test_cancellation_propagates_only_after_joined_cleanup(scenario):
    store, value, owner, repo, execution, reader = scenario
    reached, release, joined = asyncio.Event(), asyncio.Event(), asyncio.Event()

    async def verify(*args):
        reached.set()
        await asyncio.Event().wait()

    original_cleanup = owner.cleanup.side_effect

    async def cleanup():
        await release.wait()
        result = await original_cleanup()
        joined.set()
        return result

    repo.verify.side_effect = verify
    owner.cleanup.side_effect = cleanup
    task = asyncio.create_task(execution.drive(value, reader))
    await asyncio.wait_for(reached.wait(), timeout=2)
    task.cancel()
    await asyncio.sleep(0)
    task.cancel()
    assert not task.done() and not joined.is_set() and store.latest() is None
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert joined.is_set() and store.read(value.run).state == "CANCELLED"
    assert store.latest() is None
