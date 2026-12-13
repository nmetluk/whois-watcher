"""The fatal path works from the hash-covered installed kit, not the checkout."""

import json
import shutil
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from unittest.mock import create_autospec

from scripts.release_lib import transport
from scripts.release_lib.contracts import canonical
from scripts.release_lib.state import Store
from scripts.release_lib.transport import Planning, Request
from tests.release_helpers import SOURCE, bundle, receipt
from tests.unit.test_release_portable import target

PROGRAM = r"""
import json,runpy,subprocess,sys
from pathlib import Path
from unittest.mock import create_autospec
kit=Path(sys.argv[1])
sys.path.insert(0,str(kit))
import scripts.release_lib.native as native
from scripts.release_lib.contracts import ReleaseError
identity='c'*64
release=json.loads(Path(sys.argv[2]).read_bytes())['body']['manifest']
def readonly(args,timeout=30):
    if args[1]=='compose': return (identity+'\n').encode()
    if args[1]=='inspect':
        return json.dumps([{'Id':identity,'Image':release['runtimeIdentity']['id'],
            'Config':{'Labels':{'com.docker.compose.project':'owned',
                'com.docker.compose.service':'worker','com.docker.compose.oneoff':'False',
                'ww.release.id':release['release']}},'State':{'Running':True}}]).encode()
    assert args[:2]==['docker','exec']
    raise subprocess.CalledProcessError(2,args,b'{"ready":false,"stage":"managed_probe"}',
        b'WW_MANAGED_PROBE_OBSERVATION:{"version":1,"origin":"cli","boundary":"resident_reply","status":2,"kind":"negative","reason":"unclassified"}\n')
native.readonly=create_autospec(native.readonly,side_effect=readonly)
def preflight(self,preview):
    self._readiness(('worker',),preview,120)
native.Native.preflight=create_autospec(native.Native.preflight,side_effect=preflight)
# Only the agent's Linux admission is doubled on Mac. There are no kernel,
# Docker, DB, fencing or deployment calls in this portable installed-import gate.
sys.platform='linux'
sys.argv=[str(kit/'scripts/release_agent.py')]
runpy.run_path(sys.argv[0],run_name='__main__')
"""


def test_isolated_installed_agent_fatal_reply_and_parser_hash(tmp_path, monkeypatch):
    root = Path(__file__).resolve().parents[2]
    kit = tmp_path / "agent"
    paths = []
    actual = transport.file_hash

    def record(path):
        paths.append(path.relative_to(root))
        return actual(path)

    monkeypatch.setattr(transport, "file_hash", create_autospec(actual, side_effect=record))
    transport.agent_hash(root)
    monkeypatch.setattr(transport, "file_hash", actual)
    for relative in paths:
        destination = kit / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / relative, destination)
    assert not (kit / "src/release_ipc.py").exists()
    assert not (kit / "src/release_probe_observation.py").exists()
    checksum = transport.agent_hash(kit)
    (kit / "CONTROL_SOURCE").write_text(SOURCE)
    artifact = bundle(tmp_path)
    profile = replace(
        target(tmp_path), agent=str(kit / "scripts/release_agent.py"), agent_hash=checksum
    )
    state = Path(profile.state)
    Store(state)
    (state / "current.json").write_text("{}")
    request = Request(1, "plan", profile, Planning(artifact.manifest, receipt(artifact)))
    packet = tmp_path / "request.json"
    packet.write_bytes(canonical(request.data()))
    cwd = tmp_path / "empty"
    cwd.mkdir()

    def invoke():
        return subprocess.run(
            [sys.executable, "-I", "-S", "-c", PROGRAM, str(kit), str(packet)],
            input=packet.read_bytes() + b"\n",
            cwd=cwd,
            capture_output=True,
            timeout=10,
        )

    result = invoke()
    assert result.returncode == 1, result.stderr
    assert json.loads(result.stdout) == {"error": "readiness_fatal", "state": "HOLD"}
    parser = kit / "scripts/release_lib/probe_observation.py"
    assert parser.relative_to(kit) in paths
    parser.write_bytes(parser.read_bytes() + b"\n# controlled parser drift\n")
    assert transport.agent_hash(kit) != checksum
    result = invoke()
    assert result.returncode == 1
    assert json.loads(result.stdout) == {"error": "agent_hash", "state": "HOLD"}
