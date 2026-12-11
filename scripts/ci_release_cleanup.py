"""CI-only exact-owner resource cleanup. Never a shipping/production operation."""

from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime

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
    """One known successful tiny job omitted network rm; identify via its events.

    This is exact historical ownership proof, not a prefix-based prune. Remove
    this one-shot repair after the next job records completion.
    """
    raw = command(
        [
            "docker",
            "events",
            "--since",
            "2026-12-11T04:59:45Z",
            "--until",
            "2026-12-11T05:00:30Z",
            "--filter",
            "type=container",
            "--filter",
            "event=create",
            "--filter",
            "label=ww.release.payload=" + PAYLOAD,
            "--format",
            "{{json .Actor.Attributes}}",
        ],
        env,
    )
    if len(raw) > 1024 * 1024 or len(raw.splitlines()) > 4:
        raise ValueError("historical_ownership_bound")
    owners = set()
    for line in raw.splitlines():
        value = json.loads(line)
        owner = value.get("ww.release.test")
        if not isinstance(owner, str) or not re.fullmatch(r"ww-release-[0-9a-f]{32}", owner):
            raise ValueError("historical_ownership")
        labels(value, owner)
        if (
            value.get("com.docker.compose.project") != owner
            or value.get("com.docker.compose.service") != "worker"
        ):
            raise ValueError("historical_ownership")
        owners.add(owner)
    if not owners:
        # Docker retains only a bounded event history. Independently identify
        # the ONE known job's empty default network by its immutable metadata.
        ids = command(
            [
                "docker",
                "network",
                "ls",
                "--quiet",
                "--no-trunc",
                "--filter",
                "label=com.docker.compose.version=5.8.1",
            ],
            env,
        ).split()
        if len(ids) > 32:
            raise ValueError("historical_inventory_bound")
        for identity in ids:
            raw = command(
                [
                    "docker",
                    "network",
                    "inspect",
                    identity,
                    "--format",
                    '{"id":{{json .Id}},"name":{{json .Name}},"labels":{{json .Labels}},"containers":{{len .Containers}},"created":{{json .Created}},"driver":{{json .Driver}},"scope":{{json .Scope}},"internal":{{json .Internal}},"attachable":{{json .Attachable}}}',
                ],
                env,
            )
            value = json.loads(raw)
            owner = historical_candidate(value)
            if owner is not None:
                if value["id"] != identity:
                    raise ValueError("historical_network_identity")
                owners.add(owner)
    if len(owners) > 1:
        raise ValueError("historical_ownership_ambiguous")
    for owner in owners:
        network(owner, env)
    if not owners:
        print("Known historical job has no matching residual network", flush=True)


def historical_candidate(value: dict) -> str | None:
    owner = value.get("labels", {}).get("com.docker.compose.project")
    if not isinstance(owner, str) or not re.fullmatch(r"ww-release-[0-9a-f]{32}", owner):
        return None
    if (
        value.get("name") != owner + "_default"
        or value.get("containers") != 0
        or value.get("driver") != "bridge"
        or value.get("scope") != "local"
        or value.get("internal") is not False
        or value.get("attachable") is not False
        or value["labels"].get("com.docker.compose.network") != "default"
        or value["labels"].get("com.docker.compose.version") != "5.8.1"
    ):
        return None
    created = datetime.fromisoformat(value["created"].replace("Z", "+00:00"))
    start = datetime.fromisoformat("2026-12-11T04:59:45+00:00")
    end = datetime.fromisoformat("2026-12-11T05:00:30+00:00")
    return owner if start <= created <= end else None
