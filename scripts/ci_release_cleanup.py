"""CI-only exact-owner resource cleanup. Never a shipping/production operation."""

from __future__ import annotations

import json
import re
import subprocess

SOURCE = "a" * 40
PAYLOAD = "sha256:" + "b" * 64
ADAPTER = "docker-containerd-platform-manifest-v1"


def command(args: list[str], env: dict[str, str]) -> str:
    return subprocess.run(
        args, env=env, check=True, capture_output=True, text=True, timeout=30
    ).stdout


def labels(value: object, owner: str) -> None:
    if (
        not isinstance(value, dict)
        or value.get("ww.release.test") != owner
        or value.get("org.opencontainers.image.revision") != SOURCE
        or value.get("ww.release.payload") != PAYLOAD
        or value.get("ww.release.runtime-adapter") != ADAPTER
    ):
        raise ValueError("synthetic_resource_ownership")


def network(owner: str, env: dict[str, str]) -> None:
    ids = command(
        [
            "docker",
            "network",
            "ls",
            "--quiet",
            "--no-trunc",
            "--filter",
            "label=com.docker.compose.project=" + owner,
        ],
        env,
    ).split()
    if len(ids) > 1:
        raise ValueError("synthetic_network_count")
    for identity in ids:
        raw = command(
            [
                "docker",
                "network",
                "inspect",
                identity,
                "--format",
                '{"id":{{json .Id}},"name":{{json .Name}},"labels":{{json .Labels}},"containers":{{len .Containers}}}',
            ],
            env,
        )
        value = json.loads(raw)
        if (
            value["id"] != identity
            or value["name"] != owner + "_default"
            or value["labels"].get("com.docker.compose.project") != owner
            or value["containers"] != 0
        ):
            raise ValueError("synthetic_network_ownership")
        command(["docker", "network", "rm", identity], env)
        print("Removed exact owned empty network:", identity, flush=True)


def tiny(owner: str, env: dict[str, str]) -> None:
    if not re.fullmatch(r"ww-release-[0-9a-f]{32}-oci", owner):
        raise ValueError("synthetic_owner")
    ids = command(
        [
            "docker",
            "container",
            "ls",
            "--all",
            "--quiet",
            "--no-trunc",
            "--filter",
            "label=ww.release.test=" + owner,
        ],
        env,
    ).split()
    if len(ids) > 1:
        raise ValueError("synthetic_container_count")
    for identity in ids:
        value = json.loads(command(["docker", "inspect", identity], env))[0]
        labels(value["Config"]["Labels"], owner)
        if (
            value["Id"] != identity
            or value["Config"]["Labels"].get("com.docker.compose.project") != owner
        ):
            raise ValueError("synthetic_container_ownership")
        command(["docker", "stop", "--time", "5", identity], env)
        command(["docker", "rm", identity], env)
    network(owner, env)
    ids = command(
        [
            "docker",
            "image",
            "ls",
            "--all",
            "--quiet",
            "--no-trunc",
            "--filter",
            "label=ww.release.test=" + owner,
        ],
        env,
    ).split()
    if len(ids) > 2:
        raise ValueError("synthetic_image_count")
    for identity in set(ids):
        value = json.loads(command(["docker", "image", "inspect", identity], env))[0]
        labels(value["Config"]["Labels"], owner)
        if value["Id"] != identity:
            raise ValueError("synthetic_image_ownership")
        command(["docker", "image", "rm", identity], env)


def historical_956_network(env: dict[str, str]) -> None:
    """Retain unknown history: events/name/time/version do not prove ownership.

    This old repair entry intentionally performs no discovery or mutation. Only
    current job UUID/allocation records may drive the exact-owned cleanup paths.
    Missing historical evidence requires operator review, never a guessed repair.
    """
    print(
        "UNKNOWN historical resources: no exact persisted own UUID/resource record; retained",
        flush=True,
    )
