"""Fresh seed/snapshot fixture imports must not collect the unused consumer graph."""

import json
import subprocess
import sys


def test_fresh_continuity_seed_snapshot_imports_do_not_load_consumer():
    code = """
import importlib.abc,inspect,json,runpy,sys,time
class Block(importlib.abc.MetaPathFinder):
    def find_spec(self,name,path=None,target=None):
        if name.split('.')[0] in {'arq','aiogram'} or name in {
            'src.services.whois_intent_publisher','src.tasks.whois_intents','src.tasks.check_domain'
        }:
            raise AssertionError('unused consumer import before fixture mode dispatch: '+name)
sys.meta_path.insert(0,Block())
before=time.perf_counter()
fixture=runpy.run_path('tests/release/continuity.py',run_name='fixture_import_only')
assert all(inspect.iscoroutinefunction(fixture[name]) for name in ('seed','snapshot','consume'))
print(json.dumps({'modes':['seed','snapshot','consume'],'import_seconds':time.perf_counter()-before}))
"""
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=20
    )
    assert result.returncode == 0, (result.stdout, result.stderr)
    packet = json.loads(result.stdout)
    assert packet["modes"] == ["seed", "snapshot", "consume"]
    assert packet["import_seconds"] > 0  # Measurement only; no fragile speed threshold.
