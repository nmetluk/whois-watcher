"""First actual sealed app role/profile bootstrap on a newly allocated target.

This test is not a completed verification receipt for the whole release protocol.
"""

import os
import subprocess

import pytest

from scripts.release_lib.build import prepare
from scripts.release_lib.contracts import canonical, digest
from scripts.release_lib.owned import OwnedSandbox
from scripts.release_lib.schema import PROFILE_DIGEST
from scripts.release_lib.smoke import Smoke

pytestmark = pytest.mark.skipif(
    os.getenv("WW_RELEASE_NATIVE") != "1", reason="owned release-contract Linux job only"
)


def test_owned_real_image_roles_schema_native_heartbeat_and_nginx(tmp_path):
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    source = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    ).stdout.strip()
    artifact = prepare(
        root,
        source,
        tmp_path / "app-bundle",
        "linux/amd64",
        os.environ["WW_RELEASE_BUILDER"],
        (),
        "https://github.com/nmetluk/whois-watcher/blob/"
        + source
        + "/webapp/src/App.portfolio-contract.test.tsx",
    )
    with OwnedSandbox(root, artifact) as target:
        adapter = target.bootstrap()
        proof = adapter.role_proofs(artifact)
        assert tuple(v.role for v in proof) == ("bot", "worker", "scheduler")
        assert all(v.runtime_identity == artifact.manifest.runtime_identity for v in proof)
        assert proof[1].health_key != proof[2].health_key
        metadata = adapter.metadata()
        assert metadata["database"]["head"] == artifact.manifest.payload.schema_head
        assert digest(canonical(metadata["profile"])) == PROFILE_DIGEST
        smoke = Smoke(adapter.target, artifact, adapter.store, "a" * 32)
        smoke.assets()
        smoke.opened()
        assert len(proof) == 3
