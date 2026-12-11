"""Private fresh-sandbox allocation journal; never shipping target recovery."""

from __future__ import annotations

import os
import re
import signal
import subprocess
import time
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from scripts.release_lib.contracts import Record, hash_value, load_json, require, source_sha
from scripts.release_lib.state import Child, Run, atomic, process_identity


@dataclass(frozen=True)
class BaseImage(Record):
    role: Literal["postgres", "redis", "nginx"]
    image: str

    def validate(self) -> None:
        hash_value(self.image)


@dataclass(frozen=True)
class LoadedImage(Record):
    image: str
    preexisting: bool
    payload: str
    source: str

    def validate(self) -> None:
        hash_value(self.image)
        hash_value(self.payload)
        source_sha(self.source)


@dataclass(frozen=True)
class Allocation(Record):
    format: Literal[1]
    owner: str
    root: str
    images: tuple[BaseImage, ...]
    loaded: tuple[LoadedImage, ...]
    runs: tuple[str, ...]

    def validate(self) -> None:
        require(bool(re.fullmatch(r"[0-9a-f]{32}", self.owner)), "sandbox_owner")
        require(
            len(self.images) <= 3 and len(self.loaded) <= 4 and len(self.runs) <= 4,
            "sandbox_registry_cap",
        )
        require(
            len({v.role for v in self.images}) == len(self.images), "sandbox_registry_duplicate"
        )
        require(
            len({v.image for v in self.loaded}) == len(self.loaded), "sandbox_registry_duplicate"
        )
        require(
            len(set(self.runs)) == len(self.runs)
            and all(re.fullmatch(r"[0-9a-f]{32}", value) for value in self.runs),
            "sandbox_run",
        )

    @property
    def project(self) -> str:
        return "ww-release-" + self.owner + "-sandbox"


def save(root: Path, value: Allocation) -> None:
    value.validate()
    require(
        str(root) == value.root and root.is_dir() and not root.is_symlink(), "sandbox_registry_root"
    )
    atomic(root / "allocation.json", value.data())


def reconcile(root: Path, owner: str, env: dict[str, str] | None = None) -> None:
    import json

    value = Allocation.read(load_json(root / "allocation.json"))
    require(value.owner == owner and value.root == str(root), "sandbox_registry_binding")
    require(
        root.is_dir() and not root.is_symlink() and root.stat().st_mode & 0o077 == 0,
        "sandbox_registry_permissions",
    )
    require(root.stat().st_uid == os.getuid(), "sandbox_registry_owner")

    def command(args: list[str]) -> bytes:
        result = subprocess.run(args, env=env, check=True, capture_output=True, timeout=30)
        require(len(result.stdout) <= 16 * 1024**2, "sandbox_cleanup_output")
        return result.stdout

    processes = []
    names = {value.project + "-bootstrap"}
    for run in value.runs:
        record = root / "private/runs" / (run + ".json")
        if record.exists():
            recorded = Run.read(load_json(record))
            require(recorded.id == run, "sandbox_run_binding")
            processes.append((recorded.owner_pid, recorded.owner_start))
        children = list((root / "private/runs").glob(run + "-*.child.json"))
        require(len(children) <= 64, "sandbox_children_cap")
        for path in children:
            child = Child.read(load_json(path))
            processes.append((child.pid, child.start))
            if child.container is not None:
                require(
                    child.container == "ww-release-" + run + "-" + child.operation,
                    "sandbox_child_name",
                )
                names.add(child.container)
    # Stop only exact recorded synthetic actors, never observer timeouts on shipping targets.
    for pid, start in set(processes):
        if pid == os.getpid() or process_identity(pid) != start:
            continue
        try:
            fd = os.pidfd_open(pid)
        except ProcessLookupError:
            continue
        try:
            if process_identity(pid) != start:
                continue
            for number, budget in ((signal.SIGTERM, 2), (signal.SIGKILL, 5)):
                if process_identity(pid) != start:
                    break
                with suppress(ProcessLookupError):
                    signal.pidfd_send_signal(fd, number)
                until = time.monotonic() + budget
                while process_identity(pid) == start and time.monotonic() < until:
                    time.sleep(0.05)
            require(process_identity(pid) != start, "sandbox_actor_alive")
        finally:
            os.close(fd)

    app_images = {v.image: v for v in value.loaded}
    base_images = {v.role: v.image for v in value.images}
    ids = (
        command(
            ["docker", "ps", "-aq", "--no-trunc", "--filter", "label=ww.release.sandbox=" + owner]
        )
        .decode()
        .split()
    )
    require(len(ids) <= 16, "sandbox_cleanup_cap")
    for identity in ids:
        item = json.loads(command(["docker", "inspect", identity]))[0]
        label = item["Config"]["Labels"]
        role = label.get("com.docker.compose.service")
        require(
            isinstance(role, str)
            and role in ("bot", "worker", "scheduler", "postgres", "redis", "nginx"),
            "sandbox_service",
        )
        name = item["Name"].removeprefix("/")
        require(
            item["Id"] == identity
            and label.get("com.docker.compose.project") == value.project
            and label.get("ww.release.sandbox") == owner,
            "sandbox_cleanup_ownership",
        )
        require(name == value.project + "-" + role + "-1" or name in names, "sandbox_cleanup_name")
        if role in base_images:
            require(item["Config"]["Image"] == base_images[role], "sandbox_base_binding")
        else:
            require(
                role in ("bot", "worker", "scheduler") and item["Image"] in app_images,
                "sandbox_app_binding",
            )
            image = app_images[item["Image"]]
            require(
                label.get("ww.release.payload") == image.payload
                and label.get("org.opencontainers.image.revision") == image.source,
                "sandbox_app_binding",
            )
        command(["docker", "stop", "--time", "15", identity])
        command(["docker", "rm", identity])
    networks = (
        command(
            [
                "docker",
                "network",
                "ls",
                "-q",
                "--no-trunc",
                "--filter",
                "label=ww.release.sandbox=" + owner,
            ]
        )
        .decode()
        .split()
    )
    require(len(networks) <= 1, "sandbox_network_count")
    for identity in networks:
        item = json.loads(command(["docker", "network", "inspect", identity]))[0]
        require(
            item["Id"] == identity
            and item["Name"] == value.project + "_owned"
            and item["Labels"].get("com.docker.compose.project") == value.project
            and item["Labels"].get("ww.release.sandbox") == owner
            and not item["Containers"],
            "sandbox_network_ownership",
        )
        command(["docker", "network", "rm", identity])
    for image in value.loaded:
        if image.preexisting:
            continue
        result = subprocess.run(
            ["docker", "image", "inspect", image.image], env=env, capture_output=True, timeout=30
        )
        if result.returncode != 0:
            require(b"No such image" in result.stderr, "sandbox_image_observation")
            continue
        item = json.loads(result.stdout)[0]
        label = item["Config"]["Labels"]
        require(
            item["Id"] == image.image
            and label.get("ww.release.payload") == image.payload
            and label.get("org.opencontainers.image.revision") == image.source,
            "sandbox_image_ownership",
        )
        command(["docker", "image", "rm", image.image])
