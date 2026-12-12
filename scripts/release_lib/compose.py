"""Immutable override compilation; build removal is explicit, never a fallback."""

from __future__ import annotations

import copy
import json
import subprocess
from pathlib import Path

from scripts.release_lib.bundle import Bundle, Preview
from scripts.release_lib.contracts import canonical, require, unique

ROLES = ("bot", "worker", "scheduler")


def override(bundle: Bundle | Preview, root: Path) -> bytes:
    lines = ["services:"]
    for role in ROLES:
        fields = {
            "image": bundle.manifest.runtime_identity.id,
            "pull_policy": "never",
            "environment": {
                "WW_RELEASE_MANIFEST": "/release/manifest.json",
                "WW_RELEASE_DIR": "/release-runtime",
                "WW_RELEASE_ROLE": role,
                "WW_RELEASE_ID": bundle.manifest.release,
            },
            "labels": {
                "ww.release.id": bundle.manifest.release,
                "ww.release.payload": bundle.manifest.payload.identity,
            },
            "volumes": [str(root / "manifest.json") + ":/release/manifest.json:ro"],
            "tmpfs": ["/release-runtime:rw,noexec,nosuid,size=1m,uid=1000,gid=1000,mode=0700"],
            "healthcheck": {
                "test": ["CMD", "python", "-m", "src.release_probe"],
                "interval": "5s",
                "timeout": "10s",
                "retries": 3,
            },
        }
        lines.extend(["  " + role + ":", "    build: !reset null"])
        lines.extend(
            "    " + key + ": " + canonical(value).decode() for key, value in fields.items()
        )
    return ("\n".join(lines) + "\n").encode()


def effective(base: list[str], data: bytes | None = None) -> dict:
    args = [*base, *(["-f", "-"] if data is not None else []), "config", "--format", "json"]
    result = subprocess.run(args, input=data, capture_output=True, check=True, timeout=30)
    require(len(result.stdout) <= 16 * 1024**2, "compose_config_cap")
    value = json.loads(result.stdout, object_pairs_hook=unique)
    require(isinstance(value, dict), "compose_config")
    return value


def validate(base: list[str], bundle: Bundle | Preview, root: Path) -> bytes:
    data = override(bundle, root)
    before, after = effective(base), effective(base, data)
    require(
        set(before["services"]) == set(after["services"]) and set(ROLES) <= set(before["services"]),
        "compose_services_changed",
    )
    for role, current in before["services"].items():
        candidate = after["services"][role]
        if role not in ROLES:
            require(current == candidate, "compose_data_service_changed")
            continue
        require(
            not candidate.get("build")
            and candidate.get("image") == bundle.manifest.runtime_identity.id
            and candidate.get("pull_policy") == "never",
            "compose_immutable_image",
        )
        expected = copy.deepcopy(current)
        for field in (
            "build",
            "image",
            "pull_policy",
            "healthcheck",
            "tmpfs",
            "volumes",
            "labels",
            "environment",
        ):
            expected.pop(field, None)
        observed = {
            k: v
            for k, v in candidate.items()
            if k
            not in (
                "build",
                "image",
                "pull_policy",
                "healthcheck",
                "tmpfs",
                "volumes",
                "labels",
                "environment",
            )
        }
        require(expected == observed, "compose_role_mapping_changed")
        old_env, new_env = current.get("environment", {}), candidate.get("environment", {})
        keys = ("WW_RELEASE_MANIFEST", "WW_RELEASE_DIR", "WW_RELEASE_ROLE", "WW_RELEASE_ID")
        require(
            {k: v for k, v in old_env.items() if k not in keys}
            == {k: v for k, v in new_env.items() if k not in keys},
            "compose_environment_changed",
        )
        require(
            new_env.get("WW_RELEASE_ROLE") == role
            and new_env.get("WW_RELEASE_ID") == bundle.manifest.release
            and new_env.get("WW_RELEASE_MANIFEST") == "/release/manifest.json"
            and new_env.get("WW_RELEASE_DIR") == "/release-runtime",
            "compose_managed_environment",
        )
        old_mounts = {m["target"]: m for m in current.get("volumes", [])}
        new_mounts = {m["target"]: m for m in candidate.get("volumes", [])}
        for target, mount in old_mounts.items():
            if target != "/release/manifest.json":
                require(new_mounts.get(target) == mount, "compose_mount_changed")
        mount = new_mounts.get("/release/manifest.json")
        require(
            isinstance(mount, dict)
            and mount.get("read_only") is True
            and mount.get("source") == str(root / "manifest.json"),
            "compose_manifest_mount",
        )
        require(
            set(new_mounts) == set(old_mounts) | {"/release/manifest.json"}, "compose_extra_mount"
        )
    for field in ("networks", "volumes", "secrets", "configs"):
        require(before.get(field) == after.get(field), "compose_mapping_changed")
    return data
