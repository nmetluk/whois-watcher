"""Bounded real Linux children: journal barrier and unknown observer outcome."""

import json
import os
import select
import subprocess
import sys
from unittest.mock import create_autospec

import pytest

from scripts.release_lib import runner
from scripts.release_lib.contracts import ReleaseError
from scripts.release_lib.state import Store, process_identity

pytestmark = pytest.mark.skipif(
    os.getenv("WW_RELEASE_NATIVE") != "1", reason="owned release-contract Linux job only"
)


def test_child_exec_sees_durable_identity_before_its_first_effect(tmp_path):
    store = Store(tmp_path / "private")
    identity = "a" * 32
    marker = store.runs / (identity + "-positive.child.json")
    source = (
        "import json,os,pathlib; "
        f"v=json.loads(pathlib.Path({str(marker)!r}).read_text()); "
        "assert v['pid']==os.getpid() and v['rc'] is None; print('owned-ready')"
    )
    assert (
        runner.Runner(store, identity).execute([sys.executable, "-c", source], "positive", 5)
        == b"owned-ready\n"
    )
    saved = json.loads(marker.read_text())
    assert saved["rc"] == 0 and process_identity(saved["pid"]) != saved["start"]


def test_failed_journal_never_allows_child_effect(tmp_path, monkeypatch):
    store = Store(tmp_path / "private")
    effect = tmp_path / "forbidden-effect"
    observed = []

    def reject(path, value):
        observed.append(value)
        raise OSError("synthetic durable-write failure")

    monkeypatch.setattr(runner, "atomic", create_autospec(runner.atomic, side_effect=reject))
    with pytest.raises(OSError, match="synthetic durable-write"):
        runner.Runner(store, "b" * 32).execute(
            [
                sys.executable,
                "-c",
                f"from pathlib import Path; Path({str(effect)!r}).write_text('bad')",
            ],
            "blocked",
            5,
        )
    pid, status = os.waitpid(observed[0]["pid"], 0)
    assert pid == observed[0]["pid"] and os.waitstatus_to_exitcode(status) == 125
    assert not effect.exists()


def test_observer_timeout_preserves_child_and_unknown_result(tmp_path):
    store = Store(tmp_path / "private")
    effect = tmp_path / "completed-once"
    identity = "c" * 32
    with pytest.raises(ReleaseError, match="native_outcome_unknown"):
        runner.Runner(store, identity).execute(
            [
                sys.executable,
                "-c",
                f"import time; from pathlib import Path; time.sleep(0.1); Path({str(effect)!r}).write_text('once')",
            ],
            "unknown",
            0,
        )
    marker = store.runs / (identity + "-unknown.child.json")
    saved = json.loads(marker.read_text())
    _, status = os.waitpid(saved["pid"], 0)
    assert os.waitstatus_to_exitcode(status) == 0 and effect.read_text() == "once"
    assert json.loads(marker.read_text())["rc"] is None
    # No automatic replay: a second call fails before forking another child.
    with pytest.raises(ReleaseError, match="child_already_recorded"):
        runner.Runner(store, identity).execute(
            [sys.executable, "-c", "raise AssertionError"], "unknown", 5
        )


def test_ci_pidfd_cleanup_tracks_own_descendant_without_pid_reuse_signal():
    from scripts.ci_release_ownership import alive, close, descendants, stop

    source = """
import subprocess,sys,time,threading
def worker():
    p=subprocess.Popen([sys.executable,'-c','import time;time.sleep(30)'])
    print(p.pid,flush=True)
    time.sleep(30)
thread=threading.Thread(target=worker)
thread.start()
thread.join()
"""
    parent = subprocess.Popen([sys.executable, "-c", source], stdout=subprocess.PIPE, text=True)
    tracked = []
    try:
        assert select.select([parent.stdout], [], [], 5)[0]
        child = int(parent.stdout.readline())
        from pathlib import Path

        # Positive control: this child belongs to a non-leader thread.
        assert (
            str(child)
            not in Path(f"/proc/{parent.pid}/task/{parent.pid}/children").read_text().split()
        )
        tracked = descendants(parent.pid)
        assert len(tracked) == 1 and tracked[0].pid == child
        assert alive(tracked) == tracked
        parent.terminate()
        parent.wait(timeout=2)
        stop(tracked)
        assert alive(tracked) == []
    finally:
        if parent.poll() is None:
            parent.terminate()
            parent.wait(timeout=2)
        stop(tracked)
        close(tracked)
        parent.stdout.close()


@pytest.mark.parametrize("inherited", ["default", "ignored", "custom"])
@pytest.mark.parametrize("delivered", ["SIGINT", "SIGTERM", "SIGUSR1", "normal", "cleanup"])
def test_actual_entry_signal_pidfd_before_app_builds(tmp_path, inherited, delivered):
    from tests.release.entry_signals import run_control

    chain = "uv" if inherited == "ignored" else "shell" if inherited == "custom" else "python"
    run_control(tmp_path / "entry", inherited, delivered, chain)


def test_actual_entry_live_stage_before_app_builds(tmp_path, monkeypatch):
    from tests.release.live_output import run_control

    run_control(tmp_path, monkeypatch)


@pytest.mark.parametrize("second_mode", ["resume", "rollback"])
def test_concurrent_takeover_before_app_builds(tmp_path, monkeypatch, second_mode):
    from tests.unit.test_release_takeover import test_only_one_process_can_take_over_and_dispatch

    test_only_one_process_can_take_over_and_dispatch(tmp_path, monkeypatch, second_mode)
