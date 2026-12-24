"""A not-yet-started managed role must not import a second full runtime."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize("stage", ["starting", "busy"])
def test_starting_and_busy_exit_before_runtime_or_async_ssl_imports(tmp_path, stage):
    forbidden = tmp_path / "forbidden-import"
    source = """
import importlib.abc,runpy,sys
from pathlib import Path
flag=Path(sys.argv[1])
class Block(importlib.abc.MetaPathFinder):
    def find_spec(self,name,path=None,target=None):
        if name.split('.')[0] in {'asyncio','ssl','_ssl','aiohttp','redis','sqlalchemy','pydantic','pydantic_settings'} or name=='scripts.release_lib.contracts':
            flag.write_text(name)
            raise AssertionError('runtime import before marker: '+name)
sys.meta_path.insert(0,Block())
sys.argv=['release_probe']
runpy.run_module('src.release_probe',run_name='__main__')
"""
    env = {
        k: v for k, v in os.environ.items() if k in ("PATH", "SYSTEMROOT", "LANG", "LC_ALL", "HOME")
    }
    env.update(probe_env(tmp_path))
    lock = None
    if stage == "busy":
        import fcntl

        (tmp_path / "ready.json").write_text("{}")
        (tmp_path / "ready.json").chmod(0o600)
        lock = os.open(tmp_path / ".probe.lock", os.O_CREAT | os.O_RDWR, 0o600)
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    try:
        result = subprocess.run(
            [sys.executable, "-c", source, str(forbidden)],
            capture_output=True,
            text=True,
            timeout=10,
            env=env,
        )
    finally:
        if lock is not None:
            os.close(lock)
    assert not forbidden.exists(), result.stderr
    assert result.returncode == 1
    assert json.loads(result.stdout) == {"ready": False, "stage": stage}


PROGRAM = """
import asyncio,json,runpy,sys,types
from unittest.mock import create_autospec
from src import release_ipc as ipc
from src.services.release_probe import main as actual_main
kind=sys.argv[1]
implementation=types.ModuleType('src.services.release_probe')
async def execute():
    if kind=='schema': print(json.dumps({'ready':True}),flush=True)
    return 0
implementation.main=create_autospec(actual_main,side_effect=execute)
sys.modules['src.services.release_probe']=implementation
def observation(context,identity,deadline_ns):
    if kind=='hold':
        # A controlled executor double for the lock primitive, NOT a resident
        # client-death proof (the real shipping server is covered separately).
        gate=ipc.Context(context.path)
        assert gate.acquire()
        print('entered',flush=True)
        sys.stdin.buffer.read(1)
        gate.close()
    packet={'ready':True,**identity.data(),'schema':'head',
            'profile':'ww-intents1-freshness1','ttl':5000}
    return 0, packet
ipc.inspect_client=create_autospec(ipc.inspect_client,side_effect=observation)
sys.argv=['release_probe']+(['schema'] if kind=='schema' else [])
runpy.run_module('src.release_probe',run_name='__main__')
"""


def marker(directory):
    value = {
        "role": "worker",
        "pid": 7,
        "start": "boot:7",
        "nonce": "b" * 32,
        "source": "c" * 40,
        "payload": "sha256:" + "d" * 64,
        "release": "sha256:" + "a" * 64,
        "health_key": "ww:release:sha256:" + "a" * 64 + ":worker:" + "b" * 32,
    }
    (directory / "ready.json").write_text(json.dumps(value))
    (directory / "ready.json").chmod(0o600)


def probe_env(directory):
    env = {
        k: v for k, v in os.environ.items() if k in ("PATH", "SYSTEMROOT", "LANG", "LC_ALL", "HOME")
    }
    directory.chmod(0o700)
    manifest = directory / "manifest.json"
    manifest.write_text("{}")
    env.update(
        WW_RELEASE_DIR=str(directory),
        WW_RELEASE_MANIFEST=str(manifest),
        WW_RELEASE_ROLE="worker",
        WW_RELEASE_ID="sha256:" + "a" * 64,
    )
    return env


def invoke(directory, mode="inspect"):
    return subprocess.run(
        [sys.executable, "-c", PROGRAM, mode],
        env=probe_env(directory),
        capture_output=True,
        text=True,
        timeout=10,
    )


def test_two_process_lock_primitive_exit_releases_before_next_delegation(tmp_path):
    marker(tmp_path)  # Unit lock/delegation boundary; real resident death is separate.
    first = subprocess.Popen(
        [sys.executable, "-c", PROGRAM, "hold"],
        env=probe_env(tmp_path),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        import select

        assert select.select([first.stdout], [], [], 5)[0]
        assert first.stdout.readline().strip() == "entered"
        busy = invoke(tmp_path)
        assert busy.returncode == 1
        assert json.loads(busy.stdout) == {"ready": False, "stage": "busy"}
        # Abrupt own-child exit leaves the file, but cannot leave a stale lock.
        first.kill()
        first.wait(timeout=5)
        assert (tmp_path / ".probe.lock").exists()
        next_probe = invoke(tmp_path)
        assert next_probe.returncode == 0, next_probe.stderr
        assert json.loads(next_probe.stdout)["ready"] is True
    finally:
        if first.poll() is None:
            first.kill()
            first.wait(timeout=5)
        first.stdin.close()
        first.stdout.close()
        first.stderr.close()


@pytest.mark.parametrize("bad", ["symlink", "hardlink", "public"])
def test_unknown_probe_lock_is_not_followed_adopted_or_chmodded(tmp_path, bad):
    runtime = tmp_path / "runtime"
    runtime.mkdir(mode=0o700)
    marker(runtime)
    foreign = tmp_path / "foreign"
    foreign.write_bytes(b"not owned by probe")
    foreign.chmod(0o600)
    lock = runtime / ".probe.lock"
    if bad == "symlink":
        lock.symlink_to(foreign)
    elif bad == "hardlink":
        os.link(foreign, lock)
    else:
        lock.write_text("untrusted")
        lock.chmod(0o644)
    result = invoke(runtime)
    assert result.returncode == 2
    assert json.loads(result.stdout) == {"ready": False, "stage": "managed_probe"}
    assert foreign.read_bytes() == b"not owned by probe"
    assert foreign.stat().st_mode & 0o777 == 0o600
    if bad == "public":
        assert lock.stat().st_mode & 0o777 == 0o644


def test_schema_mode_still_delegates_without_any_managed_marker(tmp_path):
    result = invoke(tmp_path, "schema")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {"ready": True}


@pytest.mark.parametrize("replacement", ["lock", "parent"])
def test_replaced_entry_or_parent_cannot_emit_positive_after_full_work(tmp_path, replacement):
    runtime = tmp_path / "runtime"
    runtime.mkdir(mode=0o700)
    marker(runtime)
    injected = PROGRAM.replace(
        "    return 0, packet",
        "    from pathlib import Path\n"
        "    import os\n"
        "    root=Path(os.environ['WW_RELEASE_DIR'])\n"
        + (
            "    (root/'.probe.lock').unlink()\n"
            "    (root/'.probe.lock').write_text('replacement')\n"
            "    (root/'.probe.lock').chmod(0o600)\n"
            if replacement == "lock"
            else "    text=(root/'ready.json').read_text()\n"
            "    root.rename(root.with_name('retired'))\n    root.mkdir(mode=0o700)\n"
            "    (root/'ready.json').write_text(text)\n"
            "    (root/'ready.json').chmod(0o600)\n"
        )
        + "    return 0, packet",
    )
    result = subprocess.run(
        [sys.executable, "-c", injected, "inspect"],
        env=probe_env(runtime),
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 2
    assert json.loads(result.stdout) == {"ready": False, "stage": "managed_probe"}


@pytest.mark.parametrize("mode", ["schema", "invalidate-freshness", "dump"])
def test_noninspect_modes_delegate_without_directory_or_lock(tmp_path, mode):
    program = PROGRAM.replace("(['schema'] if kind=='schema' else [])", "[kind]")
    result = subprocess.run(
        [sys.executable, "-c", program, mode],
        env=probe_env(tmp_path),
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 0
    assert not (tmp_path / ".probe.lock").exists()


def test_partial_explicit_configuration_still_resolves_settings(tmp_path):
    # Real Settings/dotenv resolution, not a permissive stand-in for the schema.
    source = "import runpy,sys;sys.argv=['release_probe'];runpy.run_module('src.release_probe',run_name='__main__')"
    env = probe_env(tmp_path)
    del env["WW_RELEASE_ROLE"]
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2])
    (tmp_path / ".env").write_text(
        "BOT_TOKEN=123456:owned-synthetic-token\nWW_RELEASE_ROLE=worker\n"
        "WEBHOOK_BASE_URL=https://owned.invalid\nWEBHOOK_SECRET=owned-synthetic-secret\n"
        "POSTGRES_PASSWORD=owned-synthetic-password\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", source],
        env=env,
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 1, result.stderr
    assert json.loads(result.stdout) == {"ready": False, "stage": "starting"}


def test_cancelled_observation_closes_owned_fds_without_swallowing_cancel(tmp_path, monkeypatch):
    import asyncio
    from unittest.mock import create_autospec

    from src import release_probe as entry

    env = probe_env(tmp_path)
    for key, value in env.items():
        if key.startswith("WW_RELEASE_"):
            monkeypatch.setenv(key, value)
    marker(tmp_path)
    monkeypatch.setattr(sys, "argv", ["release_probe"])
    original_close = os.close
    closed = []

    def close(fd):
        assert not os.get_inheritable(fd)
        closed.append(fd)
        original_close(fd)

    monkeypatch.setattr(entry.os, "close", create_autospec(original_close, side_effect=close))
    monkeypatch.setattr(
        entry,
        "inspect_result",
        create_autospec(entry.inspect_result, side_effect=asyncio.CancelledError),
    )
    with pytest.raises(asyncio.CancelledError):
        entry.main()
    assert len(closed) >= 2  # Parent/lock plus actual marker-read descriptors.
    for fd in closed:
        with pytest.raises(OSError):
            os.fstat(fd)
    result = invoke(tmp_path)
    assert result.returncode == 0


@pytest.mark.parametrize("failure", ["missing_socket", "missing_lock", "missing_directory"])
def test_ipc_path_loss_reports_exact_boundary_and_stays_fatal(
    tmp_path, monkeypatch, capsys, failure
):
    from unittest.mock import create_autospec

    from scripts.release_lib.probe_observation import read
    from src import release_probe

    for key, value in probe_env(tmp_path).items():
        monkeypatch.setenv(key, value)
    marker(tmp_path)
    monkeypatch.setattr(sys, "argv", ["release_probe"])
    actual = release_probe.inspect_result
    displaced = tmp_path.with_name(tmp_path.name + "-owned")

    def inspect(context, identity, deadline_ns):
        if failure == "missing_lock":
            (tmp_path / ".probe.lock").unlink()
        if failure == "missing_directory":
            tmp_path.rename(displaced)
        try:
            return actual(context, identity, deadline_ns)
        finally:
            if displaced.exists():
                displaced.rename(tmp_path)

    monkeypatch.setattr(
        release_probe, "inspect_result", create_autospec(actual, side_effect=inspect)
    )
    assert release_probe.main() == 2
    captured = capsys.readouterr()
    assert json.loads(captured.out) == {"ready": False, "stage": "managed_probe"}
    (note,) = read(captured.err.encode())
    assert (
        note["boundary"]
        == {
            "missing_socket": "ipc_socket_before",
            "missing_lock": "ipc_lock",
            "missing_directory": "ipc_parent",
        }[failure]
    )
    assert note["kind"] == "FileNotFoundError"
    assert str(tmp_path) not in captured.err
