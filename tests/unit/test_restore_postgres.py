"""Owned target admission boundaries; native capability is a separate CI proof."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from scripts.release_lib import drill_postgres as pg
from scripts.release_lib.drill_fixture import SourceFixture


@pytest.fixture
def target(tmp_path: Path) -> pg.OwnedPostgres:
    value = pg.OwnedPostgres(tmp_path / "target", "a" * 32, 1000)
    value.archive.write_bytes(b"synthetic sealed dump")
    value.archive.chmod(0o444)
    return value


async def test_ci_source_auth_is_one_scoped_scram_rule_after_owned_network_check(tmp_path):
    source = SourceFixture(tmp_path / "source", "a" * 32, 1000)
    events = []

    async def network():
        events.append("owned_network")

    async def execute(args, stage, timeout, **kwargs):
        assert events == ["owned_network"]
        assert args == ["/bin/sh", "-c", "cat >> /var/lib/postgresql/data/pg_hba.conf"]
        assert stage == "source_auth" and timeout == 5
        assert kwargs["input_bytes"] == (
            "host drill_" + source.run + " drill_" + source.run + " samenet scram-sha-256\n"
        ).encode("ascii")
        events.append("scoped_auth")

    with (
        patch.object(source, "inspect_network", autospec=True, side_effect=network),
        patch.object(source, "exec", autospec=True, side_effect=execute),
    ):
        await source._configure_auth()
    assert events == ["owned_network", "scoped_auth"]
    target = pg.OwnedPostgres(tmp_path / "target", "b" * 32, 1000)
    with patch.object(target, "exec", autospec=True) as command:
        await target._configure_auth()
    command.assert_not_awaited()
    assert "listen_addresses=" in target._server_args()
    assert "listen_addresses=*" in source._server_args()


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


async def test_reviewed_cleanup_requires_exit_proof_when_proc_identity_is_unknown(target):
    import dataclasses
    import os

    from scripts.release_lib.state import Child, atomic

    target.resource = dataclasses.replace(
        target._plan("sha256:" + "c" * 64), cid="b" * 64, state="CREATED"
    )
    for operation, rc in (("create_" + "a" * 32, 0), ("unconfirmed_" + "b" * 32, None)):
        value = Child(operation, os.getpid(), "fixture:1", None, rc)
        atomic(target.children / (operation + ".json"), value.data())
    with (
        patch.object(pg.time, "monotonic", autospec=True, return_value=100),
        patch.object(pg, "process_identity", autospec=True, return_value=None),
        patch("src.services.restore_process.process_identity", autospec=True, return_value=None),
        patch.object(pg.os, "pidfd_open", create=True, side_effect=PermissionError),
        patch.object(
            target, "daemon", autospec=True, side_effect=AssertionError("unknown reached Docker")
        ),
        patch.object(target, "command", autospec=True) as command,
        pytest.raises(ValueError, match="resource_child_unknown"),
    ):
        await target.cleanup(reviewed=True)
    command.assert_not_awaited()


def test_recorded_owner_never_recreates_missing_child_evidence(tmp_path):
    root = tmp_path / "recorded"
    root.mkdir(mode=0o700)
    with pytest.raises(FileNotFoundError):
        pg.OwnedPostgres(root, "a" * 32, 1000, existing=True)
    assert not (root / "children").exists()


async def test_empty_child_evidence_blocks_cleanup_before_any_docker_command(target):
    target.resource = pg.Resource(
        1,
        target.run,
        "c" * 32,
        "ww-restore-" + target.run + "-" + "c" * 32,
        "sha256:" + "d" * 64,
        pg.PG_ID,
        "sha256:" + "e" * 64,
        "b" * 64,
        "CREATED",
    )
    with (
        patch.object(pg.time, "monotonic", autospec=True, return_value=100),
        patch.object(pg, "execute", autospec=True) as command,
        pytest.raises(ValueError, match="resource_child_evidence_missing"),
    ):
        await target.cleanup(reviewed=True)
    command.assert_not_awaited()


async def test_recorded_absent_cid_uses_no_name_lookup_or_removal(target):
    import os

    from scripts.release_lib.contracts import canonical, digest
    from scripts.release_lib.state import Child, atomic

    daemon = {
        "id": "own-synthetic-daemon",
        "root": "/own-synthetic-store",
        "driver": [["driver-type", "io.containerd.snapshotter.v1"]],
        "security": ["name=rootless"],
    }
    target.resource = pg.Resource(
        1,
        target.run,
        "c" * 32,
        "ww-restore-" + target.run + "-" + "c" * 32,
        digest(canonical(daemon)),
        pg.PG_ID,
        "sha256:" + "e" * 64,
        "b" * 64,
        "CREATED",
    )
    creation = Child("create_" + "c" * 32, os.getpid(), "previous-boot:1", None, 0)
    atomic(target.children / (creation.operation + ".json"), creation.data())

    async def execute(program, args, **kwargs):
        assert program == "docker"
        if args[0] == "info":
            return json.dumps(daemon).encode()
        assert args == [
            "container",
            "ls",
            "--all",
            "--no-trunc",
            "--filter=id=" + "b" * 64,
            "--format={{.ID}}",
        ]
        return b""

    with (
        patch.object(pg.time, "monotonic", autospec=True, return_value=100),
        patch.object(pg, "execute", autospec=True, side_effect=execute) as command,
    ):
        assert await target.cleanup() is True
    assert target.resource.state == "REMOVED" and command.await_count == 2


@pytest.mark.parametrize("unknown,retained", [(False, False), (True, False), (False, True)])
async def test_cleanup_escalates_only_joined_stop_failure_on_same_owned_cid(
    target, unknown, retained
):
    import dataclasses

    from scripts.release_lib.state import Child, atomic
    from src.services.restore_process import ChildFailedError, ChildOutcomeUnknownError

    target.deadline = target.phase_deadline = 1000
    resource = dataclasses.replace(
        target._plan("sha256:" + "c" * 64), cid="b" * 64, state="STARTED"
    )
    target._save(resource)
    child = Child("create_" + "a" * 32, 111, "synthetic:1", None, 0)
    atomic(target.children / (child.operation + ".json"), child.data())
    calls = []

    async def command(args, stage, timeout, **kwargs):
        calls.append((args, stage))
        if stage == "exists":
            return (resource.cid + "\n").encode()
        if stage == "stop":
            if unknown:
                raise ChildOutcomeUnknownError("unjoined actual child")
            raise ChildFailedError(1)
        if stage == "removed" and retained:
            return (resource.cid + "\n").encode()
        return b""

    with (
        patch.object(pg.time, "monotonic", autospec=True, return_value=100),
        patch.object(target, "daemon", autospec=True),
        patch.object(
            target,
            "inspect",
            autospec=True,
            side_effect=[
                {"State": {"Running": True}},
                {"State": {"Running": True}},
                {"State": {"Running": False}},
            ],
        ),
        patch.object(target, "command", autospec=True, side_effect=command),
    ):
        if unknown:
            with pytest.raises(ChildOutcomeUnknownError):
                await target.cleanup()
            assert not any(stage in ("kill", "remove") for _, stage in calls)
        elif retained:
            with pytest.raises(ValueError, match="resource_retained"):
                await target.cleanup()
            assert (["rm", resource.cid], "remove") in calls
            assert target.resource.state == "STARTED"
        else:
            assert await target.cleanup()
            assert (["kill", "--signal=KILL", resource.cid], "kill") in calls
            assert (["rm", resource.cid], "remove") in calls
            assert target.resource.state == "REMOVED"
