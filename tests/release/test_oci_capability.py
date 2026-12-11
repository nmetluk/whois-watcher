"""Actual daemon capability; only this job opts into owned synthetic Docker work."""

import json
import os
import subprocess
import uuid

import pytest

from scripts.release_lib.bundle import inspect_oci

pytestmark = pytest.mark.skipif(
    os.getenv("WW_RELEASE_NATIVE") != "1", reason="owned release-contract Docker job only"
)


def test_owned_oci_export_load_and_compose_identity(tmp_path):
    owner = "ww-release-" + uuid.uuid4().hex
    image_id = None
    builder_name = os.environ["WW_RELEASE_BUILDER"]
    payload = "sha256:" + "b" * 64
    source = "a" * 40
    compose = tmp_path / "compose.json"

    def run(*args):
        return subprocess.run(
            list(args), cwd=tmp_path, check=True, capture_output=True, text=True, timeout=120
        )

    (tmp_path / "token").write_text(owner)
    (tmp_path / "Dockerfile").write_text(
        'FROM scratch\nLABEL ww.release.test="'
        + owner
        + '"\n'
        + 'LABEL org.opencontainers.image.revision="'
        + source
        + '"\n'
        + 'LABEL ww.release.payload="'
        + payload
        + '"\nCOPY token /token\n'
    )
    try:
        run("docker", "buildx", "version")
        builder = json.loads(
            run(
                "docker", "buildx", "inspect", "--builder", builder_name, "--format", "{{json .}}"
            ).stdout
        )
        assert builder["Driver"] == "remote"
        run(
            "docker",
            "buildx",
            "build",
            "--builder",
            builder_name,
            "--provenance=false",
            "--platform=linux/amd64",
            "--output=type=oci,dest=image.tar",
            ".",
        )
        identity = inspect_oci(tmp_path / "image.tar", "linux/amd64", payload, source)
        expected_id = identity.config
        run("docker", "load", "--input", "image.tar")
        image_id = expected_id
        assert json.loads(run("docker", "image", "inspect", image_id).stdout)[0]["Id"] == image_id
        compose.write_text(
            json.dumps(
                {
                    "services": {
                        "worker": {
                            "image": image_id,
                            "pull_policy": "never",
                            "command": ["/not-started"],
                            "labels": {"ww.release.test": owner},
                        }
                    }
                }
            )
        )
        run(
            "docker",
            "compose",
            "-p",
            owner,
            "-f",
            str(compose),
            "create",
            "--no-build",
            "--pull",
            "never",
            "worker",
        )
        containers = json.loads(run("docker", "inspect", owner + "-worker-1").stdout)
        assert containers[0]["Image"] == image_id
        assert containers[0]["Config"]["Labels"]["ww.release.test"] == owner
    finally:
        if compose.exists():
            run("docker", "compose", "-p", owner, "-f", str(compose), "rm", "--force", "--stop")
        if image_id is not None:
            inspected = run("docker", "image", "inspect", image_id)
            if json.loads(inspected.stdout)[0]["Config"]["Labels"].get("ww.release.test") == owner:
                run("docker", "image", "rm", image_id)
