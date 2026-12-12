"""Bounded real Linux exec/barrier/pidfd controls, no PG/SSH/network activity."""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from pathlib import Path

import pytest

from scripts.release_lib.state import Child, process_identity
from src.services.restore_process import environment, execute

linux = pytest.mark.skipif(sys.platform != "linux", reason="actual Linux pidfd execution")


def fake_pg(tmp_path: Path) -> dict[str, str]:
    tool = tmp_path / "pg_dump"
    tool.write_text(
        "#!" + sys.executable + "\n"
        "import json,os,sys,time\n"
        "from pathlib import Path\n"
        "marker, stage, mode = map(str,sys.argv[1:])\n"
        "record=json.loads(Path(marker).read_text())\n"
        "assert record['pid']==os.getpid() and record['rc'] is None\n"
        "Path(stage).write_text('after-persisted-barrier')\n"
        "if mode=='wait': time.sleep(5)\n"
        "if mode=='loud': print('x'*2000,flush=True)\n"
        "if mode=='fail': sys.exit(7)\n"
        "print('bounded-output')\n"
    )
    tool.chmod(0o700)
    value = environment()
    value["PATH"] = str(tmp_path) + os.pathsep + value["PATH"]
    return value


@linux
async def test_real_effect_after_persisted_identity_and_normal_exit(tmp_path: Path) -> None:
    marker, stage = tmp_path / "child.json", tmp_path / "effect"
    result = await execute(
        "pg_dump",
        [str(marker), str(stage), "normal"],
        marker=marker,
        operation="dump",
        env=fake_pg(tmp_path),
        deadline=time.monotonic() + 3,
    )
    assert result == b"bounded-output\n" and stage.read_text() == "after-persisted-barrier"
    child = Child.read(json.loads(marker.read_text()))
    assert child.rc == 0 and process_identity(child.pid) is None


@pytest.mark.parametrize(
    "mode,cap,code", [("fail", 1024, "child_failed"), ("loud", 10, "child_output_limit")]
)
@linux
async def test_controlled_failure_joins_actual_child(
    tmp_path: Path,
    mode: str,
    cap: int,
    code: str,
) -> None:
    marker, stage = tmp_path / "child.json", tmp_path / "effect"
    with pytest.raises(ValueError, match=code):
        await execute(
            "pg_dump",
            [str(marker), str(stage), mode],
            marker=marker,
            operation="dump",
            env=fake_pg(tmp_path),
            deadline=time.monotonic() + 3,
            stdout_cap=cap,
        )
    child = Child.read(json.loads(marker.read_text()))
    assert child.rc is not None and process_identity(child.pid) is None


@linux
async def test_deadline_kills_only_owned_child_and_records_exit(tmp_path: Path) -> None:
    marker, stage = tmp_path / "child.json", tmp_path / "effect"
    with pytest.raises(TimeoutError):
        await execute(
            "pg_dump",
            [str(marker), str(stage), "wait"],
            marker=marker,
            operation="dump",
            env=fake_pg(tmp_path),
            deadline=time.monotonic() + 0.5,
        )
    child = Child.read(json.loads(marker.read_text()))
    assert child.rc is not None and process_identity(child.pid) is None


@linux
async def test_repeated_cancellation_propagates_after_actual_exit(tmp_path: Path) -> None:
    marker, stage = tmp_path / "child.json", tmp_path / "effect"
    task = asyncio.create_task(
        execute(
            "pg_dump",
            [str(marker), str(stage), "wait"],
            marker=marker,
            operation="dump",
            env=fake_pg(tmp_path),
            deadline=time.monotonic() + 3,
        )
    )
    for _ in range(500):
        if stage.exists():
            break
        await asyncio.sleep(0.002)
    assert stage.exists()
    task.cancel()
    await asyncio.sleep(0)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    child = Child.read(json.loads(marker.read_text()))
    assert child.rc is not None and process_identity(child.pid) is None


def test_environment_does_not_forward_app_or_ssh_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BOT_TOKEN", "must-not-forward")
    monkeypatch.setenv("SSH_AUTH_SOCK", "must-not-forward")
    monkeypatch.setenv("RUNNER_TRACKING_ID", "unchanged-synthetic-owner")
    value = environment()
    assert value["RUNNER_TRACKING_ID"] == "unchanged-synthetic-owner"
    assert "BOT_TOKEN" not in value and "SSH_AUTH_SOCK" not in value
