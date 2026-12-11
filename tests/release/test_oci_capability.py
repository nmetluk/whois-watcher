"""Actual daemon capability; only this job opts into owned synthetic Docker work."""

import hashlib
import json
import os
import subprocess
import tarfile
import uuid

import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("WW_RELEASE_NATIVE") != "1", reason="owned release-contract Docker job only"
)


def test_owned_oci_export_load_and_compose_identity(tmp_path):
    owner = "ww-release-" + uuid.uuid4().hex
    image_id = None
    compose = tmp_path / "compose.json"

    def run(*args):
        return subprocess.run(
            list(args), cwd=tmp_path, check=True, capture_output=True, text=True, timeout=120
        )

    (tmp_path / "token").write_text(owner)
    (tmp_path / "Dockerfile").write_text(
        'FROM scratch\nLABEL ww.release.test="' + owner + '"\nCOPY token /token\n'
    )
    try:
        run("docker", "buildx", "version")
        builder = json.loads(run("docker", "buildx", "inspect", "--format", "{{json .}}").stdout)
        assert builder["Driver"] != "docker", "OCI export requires Q114-02 approved remote builder"
        run(
            "docker",
            "buildx",
            "build",
            "--provenance=false",
            "--platform=linux/amd64",
            "--output=type=oci,dest=image.tar",
            ".",
        )
        with tarfile.open(tmp_path / "image.tar") as archive:
            index = json.load(archive.extractfile("index.json"))
            descriptor = index["manifests"][0]
            raw = archive.extractfile("blobs/sha256/" + descriptor["digest"][7:]).read()
            assert hashlib.sha256(raw).hexdigest() == descriptor["digest"][7:]
            manifest = json.loads(raw)
            expected_id = manifest["config"]["digest"]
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
