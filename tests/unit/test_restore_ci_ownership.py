"""CI guardian rejects unknown/foreign evidence before any Docker mutation."""

from __future__ import annotations

import os
from unittest.mock import patch

import pytest

from scripts import ci_restore
from scripts.release_lib.drill_fixture import case_job, role_run
from scripts.release_lib.drill_postgres import PG_ID, Resource
from scripts.release_lib.drill_state import DrillStore
from scripts.release_lib.state import Child, atomic
from src.services.backup_store import BackupStore
from tests.unit.test_backup_store import archive

HASH = "sha256:" + "a" * 64
JOB = "1" * 32


@pytest.mark.parametrize("known", [False, True])
async def test_preallocation_child_unknown_is_not_erased_as_success(tmp_path, known):
    root = tmp_path / "source"
    children = root / "children"
    children.mkdir(parents=True, mode=0o700)
    root.chmod(0o700)
    child = Child(
        "image_readback_" + "a" * 32, os.getpid(), "different:1", None, 0 if known else None
    )
    atomic(children / (child.operation + ".json"), child.data())
    with patch("scripts.release_lib.drill_postgres.execute", autospec=True) as command:
        assert await ci_restore.reconcile(tmp_path, JOB) is known
    command.assert_not_awaited()
    assert (children / (child.operation + ".json")).exists()


async def test_whole_foreign_allocation_record_is_not_adopted_from_private_folder(tmp_path):
    folder = tmp_path / "target"
    folder.mkdir(mode=0o700)
    foreign = "f" * 32
    value = Resource(
        1,
        foreign,
        "a" * 32,
        "ww-restore-" + foreign + "-" + "a" * 32,
        HASH,
        PG_ID,
        HASH,
        "b" * 64,
        "CREATED",
    )
    atomic(folder / "resource.json", value.data())
    with (
        patch("scripts.release_lib.drill_postgres.execute", autospec=True) as command,
        pytest.raises(ValueError, match="restore_ci_foreign_allocation"),
    ):
        await ci_restore.reconcile(tmp_path, JOB)
    command.assert_not_awaited()
    assert (folder / "resource.json").exists()
    assert role_run(JOB, "source") != role_run(JOB, "target")


async def test_unknown_resource_symlink_is_not_followed_or_silently_removed(tmp_path):
    folder = tmp_path / "target"
    folder.mkdir(mode=0o700)
    path = folder / "resource.json"
    path.symlink_to(tmp_path / "not-owned-missing-record")
    with (
        patch("scripts.release_lib.drill_postgres.execute", autospec=True) as command,
        pytest.raises((ValueError, FileNotFoundError)),
    ):
        await ci_restore.reconcile(tmp_path, JOB)
    command.assert_not_awaited()
    assert path.is_symlink()


@pytest.mark.parametrize("foreign", [False, True])
async def test_exact_native_agent_path_is_owned_and_foreign_resource_never_cleaned(
    tmp_path, foreign
):
    store = DrillStore(tmp_path / "agent", create=True)
    run = role_run(JOB, "target")
    with (
        store.exclusive(),
        patch(
            "scripts.release_lib.drill_state.process_identity",
            autospec=True,
            return_value="fixture:1",
        ),
    ):
        value, _ = store.admit(run, HASH, archive(BackupStore(tmp_path / "backups")))
    path = store.path(value.run)
    (path / "children").mkdir(mode=0o700)
    resource_run = "f" * 32 if foreign else run
    resource = Resource(
        1,
        resource_run,
        "a" * 32,
        "ww-restore-" + resource_run + "-" + "a" * 32,
        HASH,
        PG_ID,
        HASH,
        "b" * 64,
        "CREATED",
    )
    atomic(path / "resource.json", resource.data())
    with patch.object(ci_restore, "OwnedPostgres", autospec=True) as owner:
        owner.return_value.cleanup.return_value = True
        if foreign:
            with pytest.raises(ValueError, match="restore_ci_foreign_allocation"):
                await ci_restore.reconcile(tmp_path, JOB)
            owner.assert_not_called()
        else:
            assert await ci_restore.reconcile(tmp_path, JOB)
            assert owner.call_args.args[:2] == (path, run)
            assert owner.call_args.kwargs == {"existing": True}
            assert owner.return_value.resource == resource
            owner.return_value.cleanup.assert_awaited_once_with(reviewed=True)


@pytest.mark.parametrize("case", ["empty", "populated"])
async def test_closed_case_guardian_rejects_resource_from_other_case_before_docker(tmp_path, case):
    root = tmp_path / case
    target = root / "target"
    target.mkdir(mode=0o700, parents=True)
    root.chmod(0o700)
    other = "populated" if case == "empty" else "empty"
    wrong = role_run(case_job(JOB, other), "target")
    resource = Resource(
        1,
        wrong,
        "a" * 32,
        "ww-restore-" + wrong + "-" + "a" * 32,
        HASH,
        PG_ID,
        HASH,
        "b" * 64,
        "CREATED",
    )
    atomic(target / "resource.json", resource.data())
    with (
        patch.object(ci_restore, "OwnedPostgres", autospec=True) as owner,
        pytest.raises(ValueError, match="restore_ci_foreign_allocation"),
    ):
        await ci_restore.reconcile(tmp_path, JOB)
    owner.assert_not_called()


async def test_closed_case_guardian_does_not_follow_case_symlink(tmp_path):
    (tmp_path / "empty").symlink_to(tmp_path / "not-owned-missing")
    with (
        patch.object(ci_restore, "OwnedPostgres", autospec=True) as owner,
        pytest.raises(ValueError, match="restore_ci_case_root"),
    ):
        await ci_restore.reconcile(tmp_path, JOB)
    owner.assert_not_called()
