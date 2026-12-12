"""Bounded real Linux exec/barrier/pidfd controls, no PG/SSH/network activity."""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import patch

import pytest

from scripts.release_lib.state import Child, process_identity
from src.services.restore_process import confirmed_exit, environment, execute

linux = pytest.mark.skipif(sys.platform != "linux", reason="actual Linux pidfd execution")


def test_unknown_identity_permission_error_is_not_a_reviewed_exit_certificate():
    with (
        patch("src.services.restore_process.sys.platform", "linux"),
        patch.object(os, "pidfd_open", create=True, side_effect=PermissionError),
    ):
        assert not confirmed_exit(os.getpid(), "fixture:1", None)
    assert confirmed_exit(os.getpid(), "fixture:1", None, waited=True)
    assert not confirmed_exit(os.getpid(), "fixture:1", "fixture:1", waited=True)
    assert confirmed_exit(os.getpid(), "fixture:1", "different:2")


@linux
def test_actual_pidfd_live_process_is_not_exited_when_proc_observation_is_unknown():
    assert not confirmed_exit(os.getpid(), "fixture:1", None)


@linux
def test_actual_owned_child_normal_exit_is_confirmed_without_a_guessed_pid():
    child = subprocess.Popen([sys.executable, "-c", "pass"], env=environment())
    try:
        assert child.wait(timeout=5) == 0
        assert confirmed_exit(child.pid, "fixture:1", None)
    finally:
        if child.poll() is None:
            child.kill()
            child.wait(timeout=5)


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


@linux
async def test_time_bounded_streaming_stdout_requires_sink_and_retains_no_listing(tmp_path):
    import hashlib

    marker, stage = tmp_path / "toc.json", tmp_path / "effect"
    received, sizes = hashlib.sha256(), []

    async def consume(chunk):
        received.update(chunk)
        sizes.append(len(chunk))

    result = await execute(
        "pg_dump",
        [str(marker), str(stage), "loud"],
        marker=marker,
        operation="toc",
        env=fake_pg(tmp_path),
        deadline=time.monotonic() + 3,
        stdout_cap=None,
        stdout_sink=consume,
    )
    expected = b"x" * 2000 + b"\nbounded-output\n"
    assert result == b"" and sum(sizes) == len(expected) and max(sizes) <= 65536
    assert received.digest() == hashlib.sha256(expected).digest()
    assert Child.read(json.loads(marker.read_text())).rc == 0
    bad_marker = tmp_path / "no-sink.json"
    with pytest.raises(ValueError, match="child_arguments"):
        await execute(
            "pg_dump",
            [str(bad_marker), str(stage), "normal"],
            marker=bad_marker,
            operation="toc",
            env=fake_pg(tmp_path),
            deadline=time.monotonic() + 3,
            stdout_cap=None,
        )
    assert not bad_marker.exists()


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


@linux
async def test_cancel_during_spawn_retains_and_joins_barrier_child(tmp_path: Path) -> None:
    from unittest.mock import patch

    from src.services import restore_process

    original = asyncio.create_subprocess_exec
    admitted, release = asyncio.Event(), asyncio.Event()
    children = []

    async def delayed_spawn(*args, **kwargs):
        child = await original(*args, **kwargs)
        children.append(child)
        admitted.set()
        await release.wait()
        return child

    marker, stage = tmp_path / "child.json", tmp_path / "effect"
    with patch.object(
        restore_process.asyncio, "create_subprocess_exec", autospec=True, side_effect=delayed_spawn
    ):
        task = asyncio.create_task(
            execute(
                "pg_dump",
                [str(marker), str(stage), "normal"],
                marker=marker,
                operation="dump",
                env=fake_pg(tmp_path),
                deadline=time.monotonic() + 3,
            )
        )
        await asyncio.wait_for(admitted.wait(), 2)
        task.cancel()
        await asyncio.sleep(0.01)
        task.cancel()
        assert not task.done() and not stage.exists()
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert len(children) == 1 and children[0].returncode is not None
    assert process_identity(children[0].pid) is None and not stage.exists()


@linux
async def test_cancel_during_record_keeps_returned_pidfd_until_actual_cleanup(
    tmp_path: Path,
) -> None:
    import threading
    from unittest.mock import patch

    from src.services import restore_process

    original = restore_process._record
    admitted, release = threading.Event(), threading.Event()
    descriptors = []

    def delayed_record(*args):
        value = original(*args)
        descriptors.append(value[1])
        admitted.set()
        assert release.wait(2)
        return value

    marker, stage = tmp_path / "child.json", tmp_path / "effect"
    with patch.object(restore_process, "_record", autospec=True, side_effect=delayed_record):
        task = asyncio.create_task(
            execute(
                "pg_dump",
                [str(marker), str(stage), "normal"],
                marker=marker,
                operation="dump",
                env=fake_pg(tmp_path),
                deadline=time.monotonic() + 3,
            )
        )
        for _ in range(500):
            if admitted.is_set():
                break
            await asyncio.sleep(0.002)
        assert admitted.is_set()
        task.cancel()
        await asyncio.sleep(0.01)
        task.cancel()
        assert not task.done() and not stage.exists()
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
    child = Child.read(json.loads(marker.read_text()))
    assert child.rc is not None and process_identity(child.pid) is None and not stage.exists()
    assert len(descriptors) == 1
    with pytest.raises(OSError):
        os.fstat(descriptors[0])


@pytest.mark.parametrize("permit,expected", [(True, 0), (False, 125)])
def test_installed_barrier_entry_from_empty_cwd(
    tmp_path,
    permit,
    expected,
    offline_authorization_python,
):
    """Real interpreter/barrier/tool; no PIDFD claim on non-Linux hosts."""
    from scripts.release_lib import drill_child

    python, _ = offline_authorization_python
    home = tmp_path / "service-home"
    home.mkdir()
    env = fake_pg(tmp_path)
    marker, stage = home / "child.json", home / "effect"
    # The fixture tool checks actual PID below; this portable control only needs
    # an executable version-like command which proves the permit reached exec.
    tool = tmp_path / "pg_restore"
    tool.write_text("#!" + sys.executable + "\nprint('offline-version-control')\n")
    tool.chmod(0o700)
    read_fd, write_fd = os.pipe()
    if permit:
        os.write(write_fd, b"1")
    os.close(write_fd)
    try:
        child = subprocess.run(
            [
                str(python),
                str(Path(drill_child.__file__).resolve()),
                str(read_fd),
                "pg_restore",
                "--version",
            ],
            cwd=home,
            env=env,
            pass_fds=(read_fd,),
            capture_output=True,
            timeout=5,
        )
    finally:
        os.close(read_fd)
    assert child.returncode == expected, child.stderr
    assert child.stdout == (b"offline-version-control\n" if permit else b"")
    assert child.stderr == b"" and not marker.exists() and not stage.exists()


@pytest.fixture
def offline_authorization_python(tmp_path):
    """Fresh stdlib interpreter: deny urllib BEFORE DNS/socket/network activity.

    This is test-only process instrumentation, not a shipping env/CLI switch.
    It observes the REAL nested authorization module and existing SourceGate.
    """
    import venv

    root = tmp_path / "python"
    venv.EnvBuilder(with_pip=False).create(root)
    seen = tmp_path / "authorization-request"
    site = (
        root / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages"
    )
    (site / "sitecustomize.py").write_text(
        "import sys\nfrom pathlib import Path\n"
        "def audit(event,args):\n"
        "    if event == 'urllib.Request':\n"
        f"        Path({str(seen)!r}).write_text(args[0])\n"
        "        raise RuntimeError('controlled-offline-authorization')\n"
        "    if event in ('socket.connect','socket.getaddrinfo'):\n"
        "        raise AssertionError('network-forbidden')\n"
        "sys.addaudithook(audit)\n"
    )
    return root / "bin" / "python", seen


def test_installed_nested_authorization_from_empty_cwd(tmp_path, offline_authorization_python):
    from scripts.release_lib import drill_child

    python, seen = offline_authorization_python
    home = tmp_path / "service-home"
    home.mkdir()
    source = "a" * 40
    read_fd, write_fd = os.pipe()
    os.write(write_fd, b"1")
    os.close(write_fd)
    try:
        child = subprocess.run(
            [
                str(python),
                str(Path(drill_child.__file__).resolve()),
                str(read_fd),
                "source_authorization",
                source,
            ],
            cwd=home,
            env=environment(),
            pass_fds=(read_fd,),
            capture_output=True,
            timeout=5,
        )
    finally:
        os.close(read_fd)
    # Exit1 alone is NOT proof: the audit marker proves the nested module reached
    # its actual shipping gate; urllib is stopped before any external IO.
    assert seen.read_text() == (
        "https://api.github.com/repos/nmetluk/whois-watcher/compare/" + source + "...main"
    ), child.stderr
    assert child.returncode == 1 and child.stdout == child.stderr == b""


@linux
async def test_real_execute_preserves_empty_cwd_and_relative_tool_paths(
    tmp_path,
    monkeypatch,
    offline_authorization_python,
):
    from src.services import restore_process

    python, _ = offline_authorization_python
    monkeypatch.setattr(restore_process.sys, "executable", str(python))
    home = tmp_path / "service-home"
    home.mkdir()
    env = fake_pg(tmp_path)
    monkeypatch.chdir(home)
    marker, stage = Path("child.json"), Path("effect")
    result = await execute(
        "pg_dump",
        [str(marker), str(stage), "normal"],
        marker=marker,
        operation="dump",
        env=env,
        deadline=time.monotonic() + 5,
    )
    assert result == b"bounded-output\n"
    assert (home / stage).read_text() == "after-persisted-barrier"
    child = Child.read(json.loads((home / marker).read_text()))
    assert child.rc == 0 and process_identity(child.pid) is None


@linux
async def test_real_execute_reaches_nested_gate_from_empty_cwd(
    tmp_path,
    monkeypatch,
    offline_authorization_python,
):
    from src.services import restore_process

    python, seen = offline_authorization_python
    home = tmp_path / "service-home"
    home.mkdir()
    monkeypatch.chdir(home)
    monkeypatch.setattr(restore_process.sys, "executable", str(python))
    marker = Path("authorization.json")
    with pytest.raises(restore_process.ChildFailedError) as error:
        await execute(
            "source_authorization",
            ["a" * 40],
            marker=marker,
            operation="source_authorization",
            env=environment(),
            deadline=time.monotonic() + 5,
        )
    assert error.value.rc == 1 and seen.is_file()
    assert seen.read_text().endswith("/compare/" + "a" * 40 + "...main")
    child = Child.read(json.loads(marker.read_text()))
    assert child.rc == 1 and process_identity(child.pid) is None


@linux
async def test_public_ordinary_backup_keeps_relative_directory_from_empty_cwd(
    tmp_path,
    monkeypatch,
    offline_authorization_python,
):
    from src.config.limits import Limits
    from src.config.settings import Settings
    from src.services import restore_process
    from src.tasks.backup_postgres import backup_postgres

    python, _ = offline_authorization_python
    home, tools = tmp_path / "service-home", tmp_path / "tools"
    home.mkdir()
    tools.mkdir()
    for name in ("pg_dump", "pg_restore"):
        tool = tools / name
        tool.write_text(
            "#!" + str(python) + "\n"
            "from pathlib import Path\nimport sys\n"
            "if Path(sys.argv[0]).name == 'pg_dump':\n"
            "    target=Path(sys.argv[sys.argv.index('-f')+1])\n"
            "    assert not target.is_absolute()\n"
            "    target.write_bytes(b'x'*200)\n"
            "else:\n"
            "    assert sys.argv[1]=='--list'\n"
            "    assert Path(sys.argv[2]).read_bytes()==b'x'*200\n"
            "    print('ordinary-offline-TOC')\n"
        )
        tool.chmod(0o700)
    monkeypatch.chdir(home)
    monkeypatch.setenv("PATH", str(tools) + os.pathsep + os.environ.get("PATH", "/usr/bin:/bin"))
    monkeypatch.setattr(restore_process.sys, "executable", str(python))
    settings = Settings(
        _env_file=None,
        bot_token="synthetic",
        webhook_base_url="https://own.invalid",
        webhook_secret="synthetic",
        postgres_password="pw",
        backup_dir="ordinary",
        backup_keep=3,
        backup_min_bytes=100,
    )
    result = await backup_postgres({"settings": settings, "limits": Limits(_env_file=None)})
    assert result["status"] == "success" and result["ok"] is True
    assert result["size"] == 200 and result["drill_eligible"] is False
    assert not Path(result["path"]).is_absolute()
    assert Path(result["path"]).read_bytes() == b"x" * 200
    assert list((home / "ordinary").glob("*.dump")) == [home / result["path"]]
    records = list((home / "ordinary" / ".backup-children").glob("*.json"))
    assert len(records) == 2
    assert all(Child.read(json.loads(record.read_text())).rc == 0 for record in records)
