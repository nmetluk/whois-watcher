"""Actual CI argv must expose a stage BEFORE a controlled pytest failure completes."""

import os
import selectors
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import create_autospec

import pytest

from scripts import ci_release


def test_actual_entry_pytest_reports_stage_before_completion(tmp_path, monkeypatch):
    captured = []

    class BoundaryStopError(Exception):
        pass

    @contextmanager
    def bootstrap(owner):
        yield {"WW_RELEASE_TEST_ROOT": str(tmp_path / "child-temp")}

    def record(args, **kwargs):
        captured.append(args)
        raise BoundaryStopError

    # Only external bootstrap/build payload boundary is replaced. Actual main,
    # signal ownership and budget run; then the exact resulting pytest argv runs.
    with monkeypatch.context() as patch:
        patch.setattr(
            ci_release, "plugin", create_autospec(ci_release.plugin, side_effect=bootstrap)
        )
        patch.setattr(
            ci_release.subprocess,
            "Popen",
            create_autospec(subprocess.Popen, side_effect=record),
        )
        with pytest.raises(BoundaryStopError):
            ci_release.main()
    [argv] = captured
    gate = tmp_path / "continue"
    tiny = tmp_path / "test_progress.py"
    tiny.write_text(
        "from pathlib import Path\nimport time\n"
        "def test_progress():\n"
        "    print('OWNED_STAGE_READY',flush=True)\n"
        f"    gate=Path({str(gate)!r})\n"
        "    until=time.monotonic()+3\n"
        "    while not gate.exists() and time.monotonic()<until: time.sleep(0.01)\n"
        "    assert gate.exists(),'STAGE_WAS_NOT_LIVE'\n"
        "    raise RuntimeError('EXPECTED_LIVE_FAILURE')\n"
    )
    argv[argv.index("tests/release")] = str(tiny)
    # Keep real project warnings/config; give the tiny child an owned cache root.
    argv += ["-c", str(Path.cwd() / "pyproject.toml"), "--rootdir", str(tmp_path)]
    process = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0)
    output = bytearray()
    selector = selectors.DefaultSelector()
    selector.register(process.stdout, selectors.EVENT_READ)
    until = time.monotonic() + 15
    try:
        while process.poll() is None:
            assert time.monotonic() < until, output.decode(errors="replace")
            if selector.select(0.1):
                output.extend(os.read(process.stdout.fileno(), 65536))
            if b"OWNED_STAGE_READY\n" in output and not gate.exists():
                gate.write_text("continue")
        rest, _ = process.communicate(timeout=2)
        output.extend(rest)
        assert process.returncode == 1, output.decode(errors="replace")
        assert b"RuntimeError: EXPECTED_LIVE_FAILURE" in output, output.decode(errors="replace")
    finally:
        selector.close()
        if process.poll() is None:
            process.kill()
            process.communicate(timeout=2)
