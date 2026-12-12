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
class Network(Record):
    kind: Literal["owned", "ingress"]
    identity: str | None
    name: str
    driver: Literal["bridge"]
    internal: bool
    owner: str

    def validate(self) -> None:
        require(
            self.identity is None or bool(re.fullmatch(r"[0-9a-f]{64}", self.identity)),
            "sandbox_network_id",
        )
        require(bool(re.fullmatch(r"[0-9a-f]{32}", self.owner)), "sandbox_owner")
        require(
            self.name == "ww-release-" + self.owner + "-sandbox_" + self.kind
            and self.internal == (self.kind == "owned"),
            "sandbox_network_record",
        )

    def matches(self, item: dict, project: str) -> bool:
        labels = item["Labels"] or {}
        return (
            self.identity is not None
            and item["Id"] == self.identity
            and item["Name"] == self.name
            and item["Driver"] == self.driver
            and item["Internal"] is self.internal
            and labels.get("ww.release.sandbox") == self.owner
            and labels.get("com.docker.compose.project") == project
            and labels.get("com.docker.compose.network") == self.kind
        )


@dataclass(frozen=True)
class Allocation(Record):
    format: Literal[1]
    owner: str
    root: str
    images: tuple[BaseImage, ...]
    loaded: tuple[LoadedImage, ...]
    runs: tuple[str, ...]
    networks: tuple[Network, ...]
    nginx: str | None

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
        require(
            tuple(n.kind for n in self.networks) == ("owned", "ingress")
            and all(n.owner == self.owner for n in self.networks),
            "sandbox_network_pair",
        )
        ids = [n.identity for n in self.networks if n.identity is not None]
        require(len(set(ids)) == len(ids), "sandbox_network_duplicate")
        for network in self.networks:
            network.validate()
        require(
            self.nginx is None or bool(re.fullmatch(r"[0-9a-f]{64}", self.nginx)),
            "sandbox_container_id",
        )

    @property
    def project(self) -> str:
        return "ww-release-" + self.owner + "-sandbox"


def network_intents(owner: str) -> tuple[Network, ...]:
    return tuple(
        Network(
            kind, None, "ww-release-" + owner + "-sandbox_" + kind, "bridge", kind == "owned", owner
        )
        for kind in ("owned", "ingress")
    )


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
            if role == "nginx":
                require(identity == value.nginx, "sandbox_container_unconfirmed")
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
    # Inspect only persisted exact IDs. Never discover a replacement by name/labels.
    confirmed = []
    unknown = False
    for network in value.networks:
        if network.identity is None:
            unknown = True
            print("UNKNOWN network creation outcome; retained:", network.name, flush=True)
            continue
        result = subprocess.run(
            ["docker", "network", "inspect", network.identity],
            env=env,
            capture_output=True,
            timeout=30,
        )
        if result.returncode != 0:
            require(b"not found" in result.stderr.lower(), "sandbox_network_observation")
            continue  # This exact ID absent; do not look up its old name.
        require(len(result.stdout) <= 16 * 1024**2, "sandbox_cleanup_output")
        item = json.loads(result.stdout)[0]
        require(
            network.matches(item, value.project) and not item["Containers"],
            "sandbox_network_ownership",
        )
        confirmed.append(network.identity)
    # Validate the entire pair before either removal (swaps/foreign members fail closed).
    for identity in confirmed:
        command(["docker", "network", "rm", identity])
    require(not unknown, "sandbox_network_unknown")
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
