"""Actual paired OCI/schema/roles/ingress and explicit lost-ack recovery rehearsal."""

import os
import subprocess
from unittest.mock import patch

import pytest

from scripts.release_lib.build import prepare
from scripts.release_lib.contracts import Verification, canonical
from scripts.release_lib.owned import OwnedSandbox
from scripts.release_lib.sandbox import SandboxSpec, verify_artifact
from tests.release.restore_runtime_inventory import collect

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
    original_bootstrap = OwnedSandbox.bootstrap
    original_cutover = OwnedSandbox.cutover_after_lost_schema_ack
    inventories, adapters = {}, {}

    def bootstrap(owner, candidate):
        adapter = original_bootstrap(owner, candidate)
        adapters[owner.owner] = adapter
        inventories["before"] = collect(owner, adapter, owner.previous, required=False)
        return adapter

    def cutover(owner, candidate):
        result = original_cutover(owner, candidate)
        proof = next(role for role in result[2] if role.role == "bot")
        inventories["after"] = collect(
            owner, adapters[owner.owner], candidate, required=True, proof=proof
        )
        return result

    # Metadata from the existing two genuine roles; no new container/resource,
    # normal inspect/FULL probe, SSH connection or replacement runtime source.
    with (
        patch.object(OwnedSandbox, "bootstrap", autospec=True, side_effect=bootstrap),
        patch.object(
            OwnedSandbox, "cutover_after_lost_schema_ack", autospec=True, side_effect=cutover
        ),
    ):
        evidence = verify_artifact(artifact, root, SandboxSpec(1, str(previous.root)))
    print("RESTORE_CLIENT_INVENTORY=" + canonical(inventories).decode(), flush=True)
    evidence.matches(artifact.manifest, source)
    assert tuple(v.role for v in evidence.roles) == ("bot", "worker", "scheduler")
    assert evidence.roles[1].health_key != evidence.roles[2].health_key
    assert evidence.image_proof.runtime_identity == artifact.manifest.runtime_identity
    # Public machine consumer reads the actual produced receipt, not a copied input.
    import json

    assert Verification.read(json.loads(canonical(evidence.data()))) == evidence
