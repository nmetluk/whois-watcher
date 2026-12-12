"""Tiny real Linux CI entry/child control; external build and Docker boundaries only."""

import json
import os
import selectors
import signal
import subprocess
import sys
import time
from pathlib import Path

DRIVER = r"""
import contextlib,json,os,signal,subprocess,sys,time
from pathlib import Path
from unittest.mock import create_autospec
sys.path.insert(0,'scripts')
import ci_release,ci_release_cleanup
mode,delivery,folder=sys.argv[1:]
def previous(signum,frame): pass
signal.signal(signal.SIGINT,signal.default_int_handler if mode=='default' else signal.SIG_IGN if mode=='ignored' else previous)
signal.signal(signal.SIGTERM,previous)
before={s:signal.getsignal(s) for s in (signal.SIGINT,signal.SIGTERM,signal.SIGUSR1)}
# Observe actual delivery through an autospec forwarding spy, never a fake handler.
deliveries=[]
actual_handler=ci_release.Cancellation.interrupted
def observed(owner,signum,frame):
    try: return actual_handler(owner,signum,frame)
    finally: deliveries.append(signum)
ci_release.Cancellation.interrupted=create_autospec(actual_handler,side_effect=observed)
root=Path(folder)
real_popen=subprocess.Popen
child=None
class Payload(real_popen):
    waiting=False
    def wait(self,*args,**kwargs):
        if not self.waiting:
            self.waiting=True
            print('ENTRY_READY',flush=True)
        return super().wait(*args,**kwargs)
def spawn(args,**kwargs):
    global child
    assert args[:5]==[sys.executable,'-u','-m','pytest','tests/release']
    assert kwargs['start_new_session'] is True
    payload="import signal,sys,time; signal.signal(signal.SIGTERM,lambda *_:sys.exit(0)); print('PAYLOAD_READY',flush=True); "
    payload+="sys.exit(0)" if delivery in ('normal','cleanup') else "time.sleep(8)"
    child=Payload([sys.executable,'-u','-c',payload],stdout=subprocess.PIPE,text=True,**kwargs)
    assert child.stdout.readline().strip()=='PAYLOAD_READY'
    return child
ci_release.subprocess.Popen=create_autospec(real_popen,side_effect=spawn)
ci_release_cleanup.tiny=create_autospec(ci_release_cleanup.tiny)
@contextlib.contextmanager
def plugin(owner):
    try:
        env={k:os.environ[k] for k in ('PATH','HOME','LANG','RUNNER_TRACKING_ID') if k in os.environ}
        env.update(WW_RELEASE_TEST_ROOT=str(root/'pytest'),WW_RELEASE_BUILD_LOG=str(root/'absent.log'),WW_RELEASE_TARGET_ROOT=str(root/'sandboxes'),WW_RELEASE_JOB_UUID='a'*32)
        yield env
    finally:
        owner.cleaning=True
        print('PLUGIN_CLEANUP',flush=True)
        if delivery!='normal':
            expected=1 if delivery in ('cleanup','SIGUSR1') else 2
            until=time.monotonic()+2
            while len(deliveries)<expected:
                assert time.monotonic()<until,('SIGNAL_NOT_DELIVERED',deliveries)
                time.sleep(0.001)
            print('SIGNAL_OBSERVED',flush=True)
        assert sys.stdin.readline().strip()=='continue'
        assert child is not None and child.poll()==0,'OWN_CHILD_NOT_JOINED'
        child.stdout.close()
        print('OWN_CHILD_EXITED',flush=True)
ci_release.plugin=plugin
result=None
try:
    result=ci_release.main()
except (KeyboardInterrupt,TimeoutError) as error:
    expected=TimeoutError if delivery=='SIGUSR1' else KeyboardInterrupt
    assert type(error) is expected
    assert delivery!='normal'
else:
    assert delivery=='normal' and result==0,'CANCELLATION_FALSE_SUCCESS'
assert all(signal.getsignal(s)==p for s,p in before.items()),'PREVIOUS_HANDLER_NOT_RESTORED'
ci_release_cleanup.tiny.assert_called_once()
print('ENTRY_RESTORED',flush=True)
"""


def run_control(folder: Path, inherited: str, delivered: str, chain: str = "python") -> None:
    folder.mkdir()
    entry = folder / "driver.py"
    entry.write_text(DRIVER)
    argv = [sys.executable, "-u", str(entry), inherited, delivered, str(folder)]
    if chain == "shell":
        argv = ["sh", "-c", 'exec "$@"', "owned-entry", *argv]
    elif chain == "uv":
        argv = ["sh", "-c", 'exec "$@"', "owned-entry", "uv", "run", "--frozen", *argv]
    process = subprocess.Popen(
        argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0
    )
    observed = []
    pending = b""
    selector = selectors.DefaultSelector()
    selector.register(process.stdout, selectors.EVENT_READ)
    deadline = time.monotonic() + 10
    try:
        while process.poll() is None:
            assert time.monotonic() < deadline, observed
            if not selector.select(0.1):
                continue
            pending += os.read(process.stdout.fileno(), 4096)
            while b"\n" in pending:
                raw, pending = pending.split(b"\n", 1)
                line = raw.decode().strip()
                observed.append(line)
                if line == "ENTRY_READY" and delivered not in ("normal", "cleanup"):
                    os.kill(process.pid, getattr(signal, delivered))
                elif line == "PLUGIN_CLEANUP":
                    if delivered != "normal":
                        # First normal-cleanup cancellation, or second cancellation
                        # after actual main's pidfd stop/wait/finally.
                        os.kill(process.pid, signal.SIGINT)
                    else:
                        process.stdin.write(b"continue\n")
                elif line == "SIGNAL_OBSERVED":
                    process.stdin.write(b"continue\n")
        stdout, stderr = process.communicate(timeout=2)
        observed.extend((pending + stdout).decode().splitlines())
        assert process.returncode == 0, (observed, stderr.decode())
        assert "OWN_CHILD_EXITED" in observed and "ENTRY_RESTORED" in observed
    finally:
        selector.close()
        if process.poll() is None:
            process.kill()
            process.communicate(timeout=2)
    (folder / "observed.json").write_text(json.dumps(observed))
