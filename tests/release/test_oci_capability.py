"""Actual daemon capability; only this job opts into owned synthetic Docker work."""

import json
import os
import re
import subprocess
import tarfile

import pytest

from scripts.release_lib.build import resolve
from scripts.release_lib.bundle import file_hash, inspect_oci
from scripts.release_lib.contracts import ADAPTER
from scripts.release_lib.runtime import attest

pytestmark = pytest.mark.skipif(
    os.getenv("WW_RELEASE_NATIVE") != "1", reason="owned release-contract Docker job only"
)


def test_owned_oci_export_load_and_compose_identity(tmp_path):
    owner = "ww-release-" + os.environ["WW_RELEASE_JOB_UUID"] + "-oci"
    image_id = None
    builder_name = os.environ["WW_RELEASE_BUILDER"]
    payload = "sha256:" + "b" * 64
    source = "a" * 40
    compose = tmp_path / "compose.json"

    def run(*args, timeout=120):
        try:
            return subprocess.run(
                list(args),
                cwd=tmp_path,
                check=True,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as exc:
            diagnostic = exc.stderr or b""
            if isinstance(diagnostic, bytes):
                diagnostic = diagnostic.decode(errors="replace")
            print("Owned command diagnostic tail:", diagnostic[-65536:], flush=True)
            raise

    (tmp_path / "token").write_text(owner)
    base = "python:3.12-slim-bookworm"
    base_digest = resolve(base, tmp_path)
    (tmp_path / "Dockerfile").write_text(
        "FROM "
        + base
        + "@"
        + base_digest
        + '\nLABEL ww.release.test="'
        + owner
        + '"\n'
        + 'LABEL org.opencontainers.image.revision="'
        + source
        + '"\n'
        + 'LABEL ww.release.payload="'
        + payload
        + '"\nLABEL ww.release.runtime-adapter="'
        + ADAPTER
        + '"\nCOPY token /token\nRUN ["python","-c","print(\'owned normal OCI process sandbox\')"]\n'
    )
    try:
        run("docker", "buildx", "version")
        inspected = run("docker", "buildx", "inspect", "--builder", builder_name).stdout
        assert re.search(r"^Driver:\s+remote$", inspected, re.MULTILINE)
        run(
            "docker",
            "buildx",
            "build",
            "--builder",
            builder_name,
            "--progress=plain",
            "--provenance=false",
            "--platform=linux/amd64",
            "--output=type=oci,dest=image.tar",
            ".",
            timeout=600,
        )
        identity = inspect_oci(tmp_path / "image.tar", "linux/amd64", payload, source)
        loaded = run("docker", "load", "--input", "image.tar")
        print("Owned OCI load stdout:", loaded.stdout, flush=True)
        with tarfile.open(tmp_path / "image.tar") as archive:
            print("Owned OCI index:", archive.extractfile("index.json").read().decode(), flush=True)
        found = run(
            "docker",
            "image",
            "ls",
            "--all",
            "--no-trunc",
            "--quiet",
            "--filter",
            "label=ww.release.test=" + owner,
        ).stdout.split()
        for candidate in found[:4]:
            value = json.loads(run("docker", "image", "inspect", candidate).stdout)[0]
            print(
                "Owned loaded metadata:",
                json.dumps(
                    {
                        key: value.get(key)
                        for key in (
                            "Id",
                            "Descriptor",
                            "RepoTags",
                            "RepoDigests",
                            "Architecture",
                            "Os",
                            "RootFS",
                        )
                    }
                ),
                flush=True,
            )
        proof = attest(identity, source, payload, file_hash(tmp_path / "image.tar"), 120)
        assert proof.runtime_identity.id == identity.manifest
        assert proof.config == identity.config
        print("Actual verified engine:", json.dumps(proof.engine.data()), flush=True)
        image_id = proof.runtime_identity.id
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
        networks = run(
            "docker",
            "network",
            "ls",
            "--quiet",
            "--no-trunc",
            "--filter",
            "label=com.docker.compose.project=" + owner,
        ).stdout.split()
        assert len(networks) <= 1
        for network in networks:
            record = json.loads(
                run(
                    "docker",
                    "network",
                    "inspect",
                    network,
                    "--format",
                    '{"id":{{json .Id}},"name":{{json .Name}},"labels":{{json .Labels}},"containers":{{len .Containers}}}',
                ).stdout
            )
            assert record["id"] == network and record["name"] == owner + "_default"
            assert (
                record["labels"]["com.docker.compose.project"] == owner
                and record["containers"] == 0
            )
            run("docker", "network", "rm", network)
        # Exact label ownership also cleans a load whose runtime proof fails.
        for owned in (owner,):
            candidates = run(
                "docker",
                "image",
                "ls",
                "--all",
                "--no-trunc",
                "--quiet",
                "--filter",
                "label=ww.release.test=" + owned,
            ).stdout.split()
            assert len(candidates) <= 4
            for candidate in set(candidates):
                value = json.loads(run("docker", "image", "inspect", candidate).stdout)[0]
                labels = value["Config"]["Labels"]
                assert labels.get("ww.release.test") == owned
                assert labels.get("org.opencontainers.image.revision") == source
                assert labels.get("ww.release.payload") == payload
                run("docker", "image", "rm", candidate)
