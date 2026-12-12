"""CI guardian rejects unknown/foreign evidence before any Docker mutation."""

from __future__ import annotations

import os
from unittest.mock import patch

import pytest

from scripts import ci_restore
from scripts.release_lib.drill_fixture import role_run
from scripts.release_lib.drill_postgres import PG_ID, Resource
from scripts.release_lib.state import Child, atomic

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
