"""Fresh actual CI entry, signal inheritance/restoration and owned bootstrap cleanup."""

import subprocess
import sys

import pytest


@pytest.mark.parametrize("inherited", ["default", "ignored", "custom"])
def test_actual_entry_normalizes_and_restores_both_handlers(inherited):
    code = r"""
import contextlib,signal,sys
sys.path.insert(0,'scripts')
import ci_release
mode=sys.argv[1]
def previous(signum,frame): pass
original=signal.default_int_handler if mode=='default' else signal.SIG_IGN if mode=='ignored' else previous
signal.signal(signal.SIGINT,original)
signal.signal(signal.SIGTERM,previous)
before={s:signal.getsignal(s) for s in (signal.SIGINT,signal.SIGTERM,signal.SIGUSR1)}
class BoundaryStop(Exception): pass
@contextlib.contextmanager
def plugin(*args):
    assert callable(signal.getsignal(signal.SIGINT)) and signal.getsignal(signal.SIGINT)!=original,'SIGINT_NOT_OWNED'
    assert signal.getsignal(signal.SIGTERM)!=previous,'SIGTERM_NOT_OWNED'
    raise BoundaryStop
    yield
ci_release.plugin=plugin
try: ci_release.main()
except BoundaryStop: pass
else: raise AssertionError('external boundary did not stop')
assert all(signal.getsignal(s)==p for s,p in before.items()),'PREVIOUS_HANDLER_NOT_RESTORED'
print('ENTRY_RESTORED')
"""
    result = subprocess.run(
        [sys.executable, "-c", code, inherited], capture_output=True, text=True, timeout=10
    )
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert "ENTRY_RESTORED" in result.stdout


@pytest.mark.parametrize("inherited", ["default", "ignored", "custom"])
@pytest.mark.parametrize("delivered", ["SIGINT", "SIGTERM", "SIGUSR1"])
def test_actual_entry_signal_joins_real_bootstrap_child(inherited, delivered):
    # The only double is plugin's external bootstrap payload. The entry, real
    # budget, delivered signals and owned child cleanup are exercised together.
    code = r"""
import contextlib,json,signal,subprocess,sys,time
from unittest.mock import create_autospec
sys.path.insert(0,'scripts')
import ci_release
mode=sys.argv[1]
def previous(signum,frame): pass
signal.signal(signal.SIGINT,signal.default_int_handler if mode=='default' else signal.SIG_IGN if mode=='ignored' else previous)
signal.signal(signal.SIGTERM,previous)
before={s:signal.getsignal(s) for s in (signal.SIGINT,signal.SIGTERM,signal.SIGUSR1)}
deliveries=[]
actual_handler=ci_release.Cancellation.interrupted
def observed(owner,signum,frame):
    try: return actual_handler(owner,signum,frame)
    finally: deliveries.append(signum)
ci_release.Cancellation.interrupted=create_autospec(actual_handler,side_effect=observed)
@contextlib.contextmanager
def plugin(owner):
    child=subprocess.Popen([sys.executable,'-u','-c','import sys; print("CHILD_READY",flush=True); sys.stdin.readline()'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,start_new_session=True)
    try:
        assert child.stdout.readline().strip()=='CHILD_READY'
        print('ENTRY_READY',flush=True)
        sys.stdin.readline()
        raise AssertionError('signal did not interrupt actual entry')
        yield
    finally:
        owner.cleaning=True
        print('CLEANUP_READY',flush=True)
        until=time.monotonic()+2
        while len(deliveries)<(1 if sys.argv[2]=='SIGUSR1' else 2):
            assert time.monotonic()<until,('SIGNAL_NOT_DELIVERED',deliveries)
            time.sleep(0.001)
        print('SIGNAL_OBSERVED',flush=True)
        assert sys.stdin.readline().strip()=='continue'
        child.stdin.close()
        assert child.wait(timeout=2)==0
        child.stdout.close()
        print('OWN_CHILD_EXITED',flush=True)
ci_release.plugin=plugin
try:
    ci_release.main()
except (KeyboardInterrupt,TimeoutError) as error:
    expected=TimeoutError if sys.argv[2]=='SIGUSR1' else KeyboardInterrupt
    assert type(error) is expected
else:
    raise AssertionError('cancellation was reported as success')
assert all(signal.getsignal(s)==p for s,p in before.items()),'PREVIOUS_HANDLER_NOT_RESTORED'
print('ENTRY_RESTORED',flush=True)
"""
    import os
    import selectors
    import signal
    import time

    argv = [sys.executable, "-u", "-c", code, inherited, delivered]
    if inherited == "ignored":
        argv = ["sh", "-c", 'exec "$@"', "owned-entry", "uv", "run", "--frozen", *argv]
    elif inherited == "custom":
        argv = ["sh", "-c", 'exec "$@"', "owned-entry", *argv]
    process = subprocess.Popen(
        argv,
        env=dict(os.environ, UV_PROJECT_ENVIRONMENT=sys.prefix),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        bufsize=0,
    )
    lines = []
    pending = b""
    deadline = time.monotonic() + 10
    selector = selectors.DefaultSelector()
    selector.register(process.stdout, selectors.EVENT_READ)
    try:
        while process.poll() is None:
            assert time.monotonic() < deadline, lines
            if not selector.select(0.1):
                continue
            pending += os.read(process.stdout.fileno(), 4096)
            while b"\n" in pending:
                raw, pending = pending.split(b"\n", 1)
                line = raw.decode().strip()
                lines.append(line)
                if line == "ENTRY_READY":
                    os.kill(process.pid, getattr(signal, delivered))
                elif line == "CLEANUP_READY":
                    # A second signal cannot abandon finally/the real child.
                    os.kill(process.pid, signal.SIGTERM)
                elif line == "SIGNAL_OBSERVED":
                    process.stdin.write(b"continue\n")
        stdout, stderr = process.communicate(timeout=2)
        lines.extend((pending + stdout).decode().splitlines())
        assert process.returncode == 0, (lines, stderr)
        assert "OWN_CHILD_EXITED" in lines and "ENTRY_RESTORED" in lines
    finally:
        selector.close()
        if process.poll() is None:
            process.kill()
            process.communicate(timeout=2)


@pytest.mark.skipif(sys.platform != "linux", reason="actual Linux pidfd entry ownership")
@pytest.mark.parametrize("inherited", ["default", "ignored", "custom"])
@pytest.mark.parametrize("delivered", ["SIGINT", "SIGTERM", "SIGUSR1", "normal", "cleanup"])
def test_actual_linux_entry_pidfd_child_and_normal_cleanup(tmp_path, inherited, delivered):
    from tests.release.entry_signals import run_control

    run_control(tmp_path / "actual-entry", inherited, delivered)


def test_first_signal_during_normal_cleanup_is_deferred_but_never_success():
    code = r"""
import os,signal,sys
sys.path.insert(0,'scripts')
import ci_release
previous={s:signal.getsignal(s) for s in (signal.SIGINT,signal.SIGTERM)}
finished=False
try:
    with ci_release.cancellation_signals() as owner:
        owner.cleaning=True
        os.kill(os.getpid(),signal.SIGINT)
        os.kill(os.getpid(),signal.SIGTERM)
        finished=True
except KeyboardInterrupt:
    assert finished
else:
    raise AssertionError('DEFERRED_CANCELLATION_FALSE_SUCCESS')
assert all(signal.getsignal(s)==p for s,p in previous.items())
print('DEFERRED_AND_RESTORED')
"""
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=10
    )
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert result.stdout.strip() == "DEFERRED_AND_RESTORED"
