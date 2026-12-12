"""Owned target admission boundaries; native capability is a separate CI proof."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from scripts.release_lib import drill_postgres as pg


@pytest.fixture
def target(tmp_path: Path) -> pg.OwnedPostgres:
    value = pg.OwnedPostgres(tmp_path / "target", "a" * 32, 1000)
    value.archive.write_bytes(b"synthetic sealed dump")
    value.archive.chmod(0o444)
    return value


async def test_create_persists_identity_before_start_and_has_exact_target_caps(target) -> None:
    cid = "b" * 64
    now = [100.0]

    async def execute(program, args, **kwargs):
        assert program == "docker" and args[0] == "create"
        planned = pg.Resource.read(json.loads(target.record.read_bytes()))
        assert planned.state == "PLANNED" and planned.cid is None
        assert target.resource == planned
        assert 0 < kwargs["deadline"] - now[0] <= 30
        return (cid + "\n").encode()

    with (
        patch.object(pg.time, "monotonic", autospec=True, side_effect=lambda: now[0]),
        patch.object(pg, "attest", autospec=True, return_value={"verified": True}) as attest,
        patch.object(target, "daemon", autospec=True, return_value="sha256:" + "c" * 64),
        patch.object(target, "inspect", autospec=True) as inspect,
        patch.object(pg, "execute", autospec=True, side_effect=execute) as child,
    ):
        await target.create()
    attest.assert_called_once()
    inspect.assert_awaited_once_with()
    assert target.resource.cid == cid and target.resource.state == "CREATED"
    args = child.call_args.args[1]
    for exact in (
        "--cpus=0.50",
        "--memory=1073741824",
        "--pids-limit=128",
        "--user=999:999",
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--pull=never",
        "--platform=linux/amd64",
    ):
        assert exact in args
    assert not any(a.startswith(("--publish", "--volume", "--privileged")) for a in args)
    assert (
        args.count(
            "--mount=type=bind,source=" + str(target.archive) + ",target=/input.dump,readonly"
        )
        == 1
    )
    assert len([a for a in args if a.startswith("--tmpfs=")]) == 3
    assert args[-2:] == [pg.PG_ID, "infinity"]


async def test_boot_shares_one_start_deadline_including_initial_checks(target) -> None:
    now = [100.0]

    async def start():
        assert target.remaining(60) == 60
        now[0] += 45

    async def initialize():
        assert target.remaining(60) == 15
        now[0] += 16
        target.remaining(5)

    with (
        patch.object(pg.time, "monotonic", autospec=True, side_effect=lambda: now[0]),
        patch.object(target, "_start", autospec=True, side_effect=start),
        patch.object(target, "_initialize", autospec=True, side_effect=initialize),
        pytest.raises(ValueError, match="drill_deadline"),
    ):
        await target.boot()
    assert target.phase_deadline == target.deadline


async def test_query_metadata_checks_consume_the_same_five_second_window(target) -> None:
    import dataclasses

    now = [100.0]
    with patch.object(pg.time, "monotonic", autospec=True, side_effect=lambda: now[0]):
        target.resource = target._plan("sha256:" + "c" * 64)
    target.resource = dataclasses.replace(target.resource, cid="b" * 64, state="STARTED")

    async def inspect():
        now[0] += 6
        return {"State": {"Running": True}}

    with (
        patch.object(pg.time, "monotonic", autospec=True, side_effect=lambda: now[0]),
        patch.object(target, "inspect", autospec=True, side_effect=inspect),
        patch.object(pg, "execute", autospec=True) as child,
        pytest.raises(ValueError, match="drill_deadline"),
    ):
        await target.sql(b"SELECT 1;")
    child.assert_not_awaited()
