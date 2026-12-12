"""Actual paired OCI/schema/roles/ingress and explicit lost-ack recovery rehearsal."""

import os
import subprocess

import pytest

from scripts.release_lib.build import prepare
from scripts.release_lib.contracts import Verification, canonical
from scripts.release_lib.owned import OwnedSandbox
from scripts.release_lib.sandbox import SandboxSpec, verify_artifact

pytestmark = pytest.mark.skipif(
    os.getenv("WW_RELEASE_NATIVE") != "1", reason="owned release-contract Linux job only"
)


def test_owned_real_pair_schema_ack_recovery_continuity_roles_and_nginx(tmp_path):
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    # Fail before app builds if this daemon cannot provide the approved topology.
    # nginx_image() resolves once; the later full allocation uses that same ID.
    with OwnedSandbox(root, None) as early:
        early.capability()
    source = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    ).stdout.strip()
    previous_source = subprocess.run(
        ["git", "rev-parse", "HEAD^"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    ).stdout.strip()
    previous = prepare(
        root,
        previous_source,
        tmp_path / "previous-bundle",
        "linux/amd64",
        os.environ["WW_RELEASE_BUILDER"],
        (),
        "https://github.com/nmetluk/whois-watcher/blob/"
        + previous_source
        + "/webapp/src/App.portfolio-contract.test.tsx",
    )
    artifact = prepare(
        root,
        source,
        tmp_path / "app-bundle",
        "linux/amd64",
        os.environ["WW_RELEASE_BUILDER"],
        (previous,),
        "https://github.com/nmetluk/whois-watcher/blob/"
        + source
        + "/webapp/src/App.portfolio-contract.test.tsx",
    )
    evidence = verify_artifact(artifact, root, SandboxSpec(1, str(previous.root)))
    evidence.matches(artifact.manifest, source)
    assert tuple(v.role for v in evidence.roles) == ("bot", "worker", "scheduler")
    assert evidence.roles[1].health_key != evidence.roles[2].health_key
    assert evidence.image_proof.runtime_identity == artifact.manifest.runtime_identity
    # Public machine consumer reads the actual produced receipt, not a copied input.
    import json

    assert Verification.read(json.loads(canonical(evidence.data()))) == evidence
