"""Exercise the actual pytest --showlocals renderer, not only exception notes."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

CASE = r"""
import os,subprocess,sys
from pathlib import Path
from unittest.mock import create_autospec
import pytest
from scripts.release_lib import runner
from scripts.release_lib.contracts import ReleaseError
from scripts.release_lib.native import Native
from scripts.release_lib.owned import OwnedSandbox,_OwnedNative
from scripts.release_lib.state import Store
from tests.release_helpers import bundle
from tests.unit.test_release_portable import target

def test_uncaught_failure(tmp_path,monkeypatch):
    artifact=bundle(tmp_path)
    store=Store(tmp_path/'private')
    sandbox=object.__new__(OwnedSandbox)
    sandbox.owner,sandbox.project='a'*32,'own-project'
    sandbox._save=create_autospec(sandbox._save)
    source=Path(os.environ['OBSERVATION_INPUT'])
    if os.environ['OBSERVATION_KIND']=='chart':
        adapter=Native(target(tmp_path),store)
        monkeypatch.setattr(adapter,'compose',create_autospec(adapter.compose,return_value=['docker','compose']))
        sandbox.run_ids=set()
        failure=ReleaseError('native_outcome_unknown')
        def execute(args,operation,timeout,*,container=None,**kwargs):
            [run]=sandbox.run_ids
            (store.runs/(run+'-chart_first.stdout')).write_bytes(source.read_bytes())
            raise failure
        constructor=create_autospec(runner.Runner)
        constructor.return_value.execute.side_effect=execute
        monkeypatch.setattr(runner,'Runner',constructor)
        sandbox.command=create_autospec(sandbox.command,side_effect=RuntimeError('metadata unavailable'))
        try: sandbox.first_chart(adapter,artifact)
        except ReleaseError as error:
            assert error is failure
            constructor.return_value.execute.assert_called_once()
            assert all(call.args[0][:2]!=['docker','rm'] for call in sandbox.command.call_args_list)
            raise
    elif os.environ['OBSERVATION_KIND']=='stdout':
        from scripts.release_lib import native
        def run(args,timeout=30):
            raise subprocess.CalledProcessError(2,args,source.read_bytes(),b'')
        monkeypatch.setattr(native,'readonly',create_autospec(native.readonly,side_effect=run))
        adapter=Native(target(tmp_path),store)
        item={'Id':'c'*64,'Image':artifact.manifest.runtime_identity.id,
              'State':{'Running':True},'Config':{'Labels':{'ww.release.id':artifact.manifest.release}}}
        monkeypatch.setattr(adapter,'one',create_autospec(adapter.one,return_value=item))
        adapter._readiness(('worker',),artifact,120)
    else:
        sandbox.profile=create_autospec(sandbox.profile,return_value=target(tmp_path))
        sandbox.store=create_autospec(sandbox.store,return_value=store)
        adapter=_OwnedNative(sandbox)
        item={'Id':'c'*64,'Config':{'Labels':{
            'ww.release.sandbox':sandbox.owner,'com.docker.compose.project':sandbox.project,
            'com.docker.compose.service':'worker','com.docker.compose.oneoff':'False'}},
            'HostConfig':{'NanoCpus':400000000,'Memory':402653184,'PidsLimit':128},'State':{'Running':True}}
        monkeypatch.setattr(Native,'containers',create_autospec(Native.containers,return_value=[item]))
        failure=ReleaseError('readiness_fatal')
        def primary(actual,roles,bundle,timeout,renew=True):
            actual.containers('worker')
            raise failure
        operation=create_autospec(Native._readiness,side_effect=primary)
        monkeypatch.setattr(Native,'_readiness',operation)
        original=subprocess.Popen
        def run(args,**kwargs):
            import json
            return subprocess.CompletedProcess(args,0,stdout=json.dumps([item]).encode(),stderr=b'')
        def popen(args,**kwargs):
            assert args==['docker','logs','--tail','30','c'*64]
            return original([sys.executable,'-c','import sys;from pathlib import Path;sys.stdout.buffer.write(Path(sys.argv[1]).read_bytes())',str(source)],**kwargs)
        monkeypatch.setattr(subprocess,'run',create_autospec(subprocess.run,side_effect=run))
        monkeypatch.setattr(subprocess,'Popen',create_autospec(subprocess.Popen,side_effect=popen))
        try: adapter._readiness(('worker',),artifact,120)
        except ReleaseError as error:
            assert error is failure
            operation.assert_called_once()
            raise
"""


@pytest.mark.parametrize(
    "kind,code",
    [
        ("chart", "native_outcome_unknown"),
        ("role", "readiness_fatal"),
        ("stdout", "probe_protocol"),
    ],
)
def test_real_pytest_traceback_contains_only_sanitized_observations(tmp_path, kind, code):
    root = Path(__file__).resolve().parents[2]
    case = tmp_path / "test_actual_traceback.py"
    case.write_text(CASE)
    private = tmp_path / "input.dat"
    sentinel = "UNSTRUCTURED_PRIVATE_OBSERVATION_7248"
    private.write_bytes(b"OWNED_CHART_STAGE:job_start\n" + sentinel.encode() + b"\n")
    env = os.environ.copy()
    env.update(PYTHONPATH=str(root), OBSERVATION_INPUT=str(private), OBSERVATION_KIND=kind)
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-c",
            str(root / "pyproject.toml"),
            str(case),
            "--showlocals",
            "-q",
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        timeout=30,
    )
    output = (result.stdout + result.stderr).decode()
    assert result.returncode == 1 and "1 failed" in output and code in output, output
    assert sentinel not in output
