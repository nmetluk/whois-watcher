"""Fresh bounded synthetic infrastructure allocated by artifact rehearsal only.

No existing Target/profile is accepted here; shipping agent never calls this module.
"""

from __future__ import annotations

import dataclasses
import functools
import json
import os
import re
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from collections.abc import Callable
from pathlib import Path

from scripts.release_lib.bundle import Bundle
from scripts.release_lib.contracts import (
    ChartProof,
    ImageProof,
    canonical,
    load_json,
    probe_packet,
    require,
)
from scripts.release_lib.native import Native
from scripts.release_lib.profile import Target
from scripts.release_lib.runtime import attest
from scripts.release_lib.sandbox_registry import (
    Allocation,
    BaseImage,
    LoadedImage,
    Network,
    network_intents,
    reconcile,
    save,
)
from scripts.release_lib.state import Action, Run, Store, atomic_bytes
from scripts.release_lib.transport import agent_hash


@functools.lru_cache(maxsize=1)
def nginx_image() -> str:
    # Resolved once per rehearsal process; early/full allocations use the SAME ID.
    subprocess.run(
        ["docker", "pull", "nginx:stable-alpine"], check=True, capture_output=True, timeout=180
    )
    raw = subprocess.run(
        ["docker", "image", "inspect", "nginx:stable-alpine"],
        check=True,
        capture_output=True,
        timeout=30,
    ).stdout
    identity = json.loads(raw)[0]["Id"]
    BaseImage("nginx", identity).validate()
    return identity


class OwnedSandbox:
    def __init__(self, root: Path, previous: Bundle | None) -> None:
        require(sys.platform == "linux", "sandbox_linux_only")
        self.control = root
        self.previous = previous
        allocation_root = os.getenv("WW_RELEASE_TARGET_ROOT")
        self.owner = os.environ["WW_RELEASE_JOB_UUID"] if allocation_root else uuid.uuid4().hex
        require(
            len(self.owner) == 32 and all(c in "0123456789abcdef" for c in self.owner),
            "sandbox_owner",
        )
        self.project = "ww-release-" + self.owner + "-sandbox"
        self.temporary = None
        if allocation_root:
            parent = Path(allocation_root)
            require(
                parent.is_dir()
                and not parent.is_symlink()
                and parent.stat().st_mode & 0o077 == 0
                and parent.stat().st_uid == os.getuid(),
                "sandbox_parent",
            )
            self.root = parent / ("sandbox-" + self.owner)
            self.root.mkdir(mode=0o700)
        else:
            self.temporary = tempfile.TemporaryDirectory(prefix=self.project + "-")
            self.root = Path(self.temporary.name)
        self.config = self.root / "compose.json"
        self.base = ["docker", "compose", "-p", self.project, "-f", str(self.config)]
        self.images: dict[str, str] = {}
        self.loaded: dict[str, LoadedImage] = {}
        self.run_ids: set[str] = set()
        self.recorded: dict[str, str] = {}
        self.nginx_id: str | None = None
        self.networks = network_intents(self.owner)
        self.started = False
        self.seeded: dict | None = None
        self.compiled: bytes | None = None

    def command(self, args: list[str], timeout: int = 120) -> bytes:
        result = subprocess.run(args, check=True, capture_output=True, timeout=timeout)
        require(len(result.stdout) <= 16 * 1024**2, "sandbox_output_cap")
        return result.stdout

    def remember(self, bundle: Bundle) -> None:
        identity = bundle.manifest.runtime_identity.id
        existing = subprocess.run(
            ["docker", "image", "inspect", identity], capture_output=True, timeout=30
        )
        if existing.returncode != 0:
            require(b"No such image" in existing.stderr, "sandbox_image_observation")
        self.loaded.setdefault(
            identity,
            LoadedImage(
                identity,
                existing.returncode == 0,
                bundle.manifest.payload.identity,
                bundle.manifest.payload.source,
            ),
        )
        self._save()

    def load(self, bundle: Bundle) -> ImageProof:
        self.remember(bundle)
        self.command(["docker", "load", "--input", str(bundle.root / "backend.oci.tar")], 600)
        return attest(
            bundle.oci,
            bundle.manifest.payload.source,
            bundle.manifest.payload.identity,
            bundle.manifest.archive,
            600,
        )

    def _save(self) -> None:
        save(
            self.root,
            Allocation(
                1,
                self.owner,
                str(self.root),
                tuple(BaseImage(role, value) for role, value in sorted(self.images.items())),
                tuple(self.loaded.values()),
                tuple(sorted(self.run_ids)),
                self.networks,
                self.nginx_id,
            ),
        )

    def create_networks(self) -> None:
        self._save()  # BOTH creation intents durable before the first daemon effect.
        for index, network in enumerate(self.networks):
            require(network.identity is None, "sandbox_network_already_created")
            args = ["docker", "network", "create", "--driver", "bridge"]
            if network.internal:
                args.append("--internal")
            for key, value in (
                ("ww.release.sandbox", self.owner),
                ("com.docker.compose.project", self.project),
                ("com.docker.compose.network", network.kind),
            ):
                args += ["--label", key + "=" + value]
            identity = self.command([*args, network.name]).decode().strip()
            confirmed = dataclasses.replace(network, identity=identity)
            confirmed.validate()
            observed = json.loads(self.command(["docker", "network", "inspect", identity]))[0]
            require(
                confirmed.matches(observed, self.project) and not observed["Containers"],
                "sandbox_network_ownership",
            )
            updated = list(self.networks)
            updated[index] = confirmed
            self.networks = tuple(updated)
            self._save()  # Lost ack/write failure never permits a later attach/start.

    def network_config(self) -> dict:
        require(all(n.identity is not None for n in self.networks), "sandbox_network_unconfirmed")
        return {n.kind: {"external": True, "name": n.identity} for n in self.networks}

    def __enter__(self):
        try:
            self._save()
            context, host = os.getenv("DOCKER_CONTEXT"), os.getenv("DOCKER_HOST")
            if context or not host:
                args = ["docker", "context", "inspect", *([context] if context else [])]
                host = json.loads(
                    self.command([*args, "--format", "{{json .Endpoints.docker.Host}}"])
                )
            require(isinstance(host, str) and host.startswith("unix://"), "sandbox_local_daemon")
            if self.previous is not None:
                self.load(self.previous)
            # Public base images are resolved once; actual immutable IDs are recorded.
            for role, image in (
                ("postgres", "postgres:16-alpine"),
                ("redis", "redis:7-alpine"),
            ):
                if self.previous is None:
                    continue
                self.command(["docker", "pull", image], 180)
                value = json.loads(self.command(["docker", "image", "inspect", image]))[0]
                require(
                    isinstance(value["Id"], str) and value["Id"].startswith("sha256:"),
                    "sandbox_base_image",
                )
                self.images[role] = value["Id"]
                self._save()
            self.images["nginx"] = nginx_image()
            self._save()
            self.create_networks()
            self.prepare_paths()
            config = self._configuration()
            self.config.write_bytes(canonical(config))
            self._save()
            self.started = True
            if self.previous is None:
                self._proxy()
                return self
            self.command(
                [*self.base, "up", "-d", "--no-build", "--pull", "never", "postgres", "redis"]
            )
            self._capture(("postgres", "redis"))
            until = time.monotonic() + 60
            while True:
                result = subprocess.run(
                    [*self.base, "exec", "-T", "postgres", "pg_isready", "-U", "owned"],
                    capture_output=True,
                    timeout=5,
                )
                if result.returncode == 0:
                    break
                require(time.monotonic() < until, "sandbox_database_timeout")
                time.sleep(0.5)
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def prepare_paths(self) -> None:
        # Only these freshly allocated bind roots are public within containers.
        # Do not change umask, the private allocation parent, journal or bundles.
        for name in ("gate", "probe", "static", "entry"):
            path = self.root / name
            path.mkdir(mode=0o755)
            path.chmod(0o755)
        for source, target in (
            ("offline_entry.py", "main.py"),
            ("continuity.py", "continuity.py"),
            ("chart_first_use.py", "chart_first_use.py"),
        ):
            path = self.root / "entry" / target
            shutil.copyfile(self.control / "tests/release" / source, path)
            path.chmod(0o644)
        if self.previous is None:
            path = self.root / "static/index.html"
            path.write_bytes(b"owned-topology-capability\n")
            path.chmod(0o644)

    def _configuration(self) -> dict:
        if self.previous is None:
            return {"services": {}, "networks": self.network_config()}
        labels = {"ww.release.sandbox": self.owner}
        services = {
            "postgres": {
                "image": self.images["postgres"],
                "pull_policy": "never",
                "environment": {
                    "POSTGRES_USER": "owned",
                    "POSTGRES_PASSWORD": self.owner,
                    "POSTGRES_DB": "owned",
                },
                "tmpfs": ["/var/lib/postgresql/data:rw,nosuid,size=256m"],
                "mem_limit": "512m",
                "cpus": 0.5,
            },
            "redis": {
                "image": self.images["redis"],
                "pull_policy": "never",
                "command": [
                    "redis-server",
                    "--save",
                    "",
                    "--appendonly",
                    "no",
                    "--maxmemory",
                    "32mb",
                    "--maxmemory-policy",
                    "noeviction",
                ],
                "mem_limit": "64m",
                "cpus": 0.1,
            },
        }
        environment = {
            "BOT_TOKEN": "123456:owned-release-synthetic-token",
            "WEBHOOK_BASE_URL": "https://owned.invalid",
            "WEBHOOK_SECRET": self.owner,
            "POSTGRES_HOST": "postgres",
            "POSTGRES_PORT": "5432",
            "POSTGRES_USER": "owned",
            "POSTGRES_PASSWORD": self.owner,
            "POSTGRES_DB": "owned",
            "REDIS_HOST": "redis",
            "REDIS_PORT": "6379",
            "WHOIS_PROXY_ENABLED": "false",
            "RIR2LOCALDB_ENABLED": "false",
            "DNS_ENABLED": "false",
            "WEBAPP_HEALTH_ENABLED": "false",
            "ENVIRONMENT": "development",
            "WEBHOOK_PORT": "8080",
        }
        for role in ("bot", "worker", "scheduler"):
            services[role] = {
                "image": self.previous.manifest.runtime_identity.id,
                "pull_policy": "never",
                "command": ["python", "/controlled/main.py", role],
                "environment": environment,
                "volumes": [
                    str(self.root / "entry/main.py") + ":/controlled/main.py:ro",
                    str(self.root / "entry/continuity.py") + ":/controlled/continuity.py:ro",
                    str(self.root / "entry/chart_first_use.py")
                    + ":/controlled/chart_first_use.py:ro",
                ],
                "mem_limit": "384m",
                "cpus": 0.40,
            }
        for value in services.values():
            value.update(labels=labels, pids_limit=128, restart="no", networks=["owned"])
        return {"services": services, "networks": self.network_config()}

    def _capture(self, services: tuple[str, ...]) -> None:
        for role in services:
            if role in ("bot", "worker", "scheduler"):
                from scripts.release_lib.native import Native

                # Same scoped sealed-image/retired-oneoff checks as shipping. Live
                # or unrecognised helpers still block; --all is not role cardinality.
                values = Native(self.profile(), self.store()).containers(role)
            else:
                raw = self.command([*self.base, "ps", "--all", "--quiet", role]).decode().split()
                require(len(raw) <= 16, "sandbox_container_count")
                values = json.loads(self.command(["docker", "inspect", *raw])) if raw else []
            require(len(values) == 1, "sandbox_container_count")
            value = values[0]
            require(
                value["Config"]["Labels"].get("ww.release.sandbox") == self.owner
                and value["Config"]["Labels"].get("com.docker.compose.project") == self.project
                and value["Config"]["Labels"].get("com.docker.compose.service") == role,
                "sandbox_container_ownership",
            )
            if role in ("bot", "worker", "scheduler"):
                self.resource_caps(value, helper=False, phase="capture")
            self.recorded[value["Id"]] = role
            if role == "nginx":
                self.nginx_id = value["Id"]
                self._save()

    def _proxy(self) -> None:
        include = (self.control / "configs/nginx/release-gate.conf").read_text()
        (self.root / "gate.conf").write_text(include)
        static = """
        location = /app/ {
            root /www; try_files /app/index.html =404;
            add_header Cache-Control no-cache always;
            add_header Content-Security-Policy "default-src 'self'" always;
        }
        location /app/assets/ { root /www; try_files $uri =404; }
        """
        public = (
            "location / { include /etc/nginx/release-gate.conf; "
            "add_header Cache-Control $ww_webapp_cache_control always; "
            "resolver 127.0.0.11 valid=1s; "
            "set $backend bot:8080; proxy_pass http://$backend; } "
            if self.previous is not None
            else "location / { return 404; } "
        )
        config = (
            "pid /tmp/nginx.pid; error_log /dev/stderr warn; events { worker_connections 128; } "
            # Project the documented deployment map into this OWNED fixture.
            # Product auth returns the same401 JSON; Nginx adds the existing
            # API no-store policy even on401, without changing auth or smoke.
            'http { map $uri $ww_webapp_cache_control { default ""; '
            '~^/app/ "no-cache"; ~^/api/webapp/ "no-store"; } '
            "include /etc/nginx/mime.types; access_log off; "
            "server { listen 8088; " + static + public + "} "
            "server { listen 8089; " + static + "location / { return 404; } } }"
        )
        (self.root / "nginx.conf").write_text(config)
        for path in ("nginx.conf", "gate.conf"):
            (self.root / path).chmod(0o644)
        value = json.loads(self.config.read_bytes())
        value["services"]["nginx"] = {
            "image": self.images["nginx"],
            "pull_policy": "never",
            "labels": {"ww.release.sandbox": self.owner, "ww.release.target": self.project},
            "ports": [
                {"target": port, "published": "0", "host_ip": "127.0.0.1", "protocol": "tcp"}
                for port in (8088, 8089)
            ],
            "volumes": [
                str(self.root / "nginx.conf") + ":/etc/nginx/nginx.conf:ro",
                str(self.root / "gate.conf") + ":/etc/nginx/release-gate.conf:ro",
                str(self.root / "gate") + ":/var/lib/ww-release-gate:ro",
                str(self.root / "static") + ":/www/app:ro",
            ],
            "tmpfs": ["/tmp:size=8m", "/var/cache/nginx:size=16m"],
            "read_only": True,
            "mem_limit": "64m",
            "cpus": 0.1,
            "pids_limit": 32,
            "restart": "no",
            "networks": ["owned", "ingress"],
        }
        self.config.write_bytes(canonical(value))
        self.compiled = self.config.read_bytes()
        self.command(
            [*self.base, "up", "-d", "--no-deps", "--no-build", "--pull", "never", "nginx"]
        )
        self._capture(("nginx",))

    def baseline_schema(self, adapter: Native) -> None:
        """Existing baseline migrations only, on this NEW empty disposable PG.

        No fake Plan/backup/healthy Current is constructed for initial adoption.
        Real identified helpers use the same durable child barrier and migration
        observer as shipping. No shipping downgrade operation is added.
        """
        from scripts.release_lib.runner import Runner

        old = "20261210_whois_intents"
        target = self.previous.manifest.payload.schema_head
        require(old in self.previous.manifest.payload.predecessors, "compiled_schema_profile")
        run_id = uuid.uuid4().hex
        self.run_ids.add(run_id)
        self._save()

        def apply(operation: str, direction: str, head: str) -> None:
            name = "ww-release-" + run_id + "-" + operation
            args = [
                *adapter.helper_compose(self.previous, operation),
                "run",
                "--name",
                name,
                "--no-deps",
                "--no-tty",
                "--pull",
                "never",
                "--label",
                "ww.release.run=" + run_id,
                "--entrypoint",
                "python",
            ]
            for key in (
                "WW_RELEASE_MANIFEST",
                "WW_RELEASE_DIR",
                "WW_RELEASE_ROLE",
                "WW_RELEASE_ID",
            ):
                args += ["-e", key + "="]
            Runner(adapter.store, run_id).execute(
                [*args, "bot", "-m", "alembic", direction, head],
                operation,
                90,
                container=name,
            )
            observed = json.loads(self.command(["docker", "inspect", name]))[0]
            require(
                not observed["State"]["Running"]
                and observed["State"]["ExitCode"] == 0
                and observed["Image"] == self.previous.manifest.runtime_identity.id
                and observed["Config"]["Labels"].get("ww.release.run") == run_id,
                "synthetic_migration_identity",
            )
            adapter.observe_helper(observed, operation)

        apply("baseline", "upgrade", old)
        require(adapter.database().head == old, "synthetic_migration_head")

        def interrupted() -> None:
            apply("migration", "upgrade", target)
            os._exit(73)

        require(self._actor(interrupted) == 73, "synthetic_migration_ack_fixture")
        journal = adapter.store.runs / (run_id + "-migration.child.json")
        before = journal.read_bytes()
        require(adapter.migration_observed(run_id, self.previous), "synthetic_migration_unknown")
        require(journal.read_bytes() == before, "synthetic_migration_replayed")
        apply("baseline_down", "downgrade", old)
        require(adapter.database().head == old, "synthetic_roundtrip_head")
        require(not adapter.migration_observed(run_id, self.previous), "synthetic_schema_guard")
        apply("baseline_roundtrip", "upgrade", target)
        require(adapter.migration_observed(run_id, self.previous), "synthetic_roundtrip_profile")
        require(journal.read_bytes() == before, "synthetic_migration_replayed")

    def helper_base(self, adapter: Native, operation: str) -> list[str]:
        require(
            operation
            in {
                "baseline",
                "baseline_down",
                "baseline_roundtrip",
                "migration",
                "schema",
                "reset",
                "chart_first",
            }
            or re.fullmatch(r"backup_[0-9a-f]{32}", operation) is not None,
            "sandbox_helper_operation",
        )
        allocation = Allocation.read(load_json(self.root / "allocation.json"))
        require(
            self.started
            and self.previous is not None
            and allocation.owner == self.owner
            and allocation.root == str(self.root)
            and allocation.project == self.project
            and allocation.networks == self.networks
            and set(allocation.runs) == self.run_ids
            and all(n.identity is not None for n in allocation.networks)
            and allocation.nginx == self.nginx_id
            and self.nginx_id is not None
            and adapter.target.compose == str(self.config)
            and adapter.target.project == self.project
            and adapter.target.id == self.project
            and adapter.store.root == self.root / "private"
            and self.root.is_dir()
            and not self.root.is_symlink()
            and self.root.stat().st_uid == os.getuid()
            and self.root.stat().st_mode & 0o077 == 0
            and self.compiled is not None
            and not self.config.is_symlink()
            and self.config.read_bytes() == self.compiled,
            "sandbox_helper_context",
        )
        config = json.loads(self.compiled)
        require(
            set(config["services"]) == {"bot", "worker", "scheduler", "postgres", "redis", "nginx"},
            "sandbox_helper_context",
        )
        for role in ("bot", "worker", "scheduler"):
            current = config["services"][role]
            require(
                current["cpus"] == 0.40
                and current["mem_limit"] == "384m"
                and current["pids_limit"] == 128,
                "sandbox_runtime_caps",
            )
            current["cpus"] = 0.25  # Explicit for EVERY separately-created helper.
        path, data = self.root / "helpers.json", canonical(config)
        if path.exists() or path.is_symlink():
            require(
                path.is_file() and not path.is_symlink() and path.read_bytes() == data,
                "sandbox_helper_config_changed",
            )
        else:
            atomic_bytes(path, data)
        return ["docker", "compose", "-p", self.project, "-f", str(path)]

    def resource_caps(self, item: dict, *, helper: bool, phase: str) -> None:
        labels, caps = item["Config"]["Labels"], item["HostConfig"]
        require(
            labels.get("ww.release.sandbox") == self.owner
            and labels.get("com.docker.compose.project") == self.project,
            "sandbox_resource_identity",
        )
        role = labels.get("com.docker.compose.service")
        require(role in ("bot", "worker", "scheduler"), "sandbox_resource_identity")
        require(
            labels.get("com.docker.compose.oneoff") == ("True" if helper else "False"),
            "sandbox_resource_identity",
        )
        require(
            caps["NanoCpus"] == (250000000 if helper else 400000000)
            and caps["Memory"] == 402653184
            and caps["PidsLimit"] == 128,
            "sandbox_helper_caps" if helper else "sandbox_runtime_caps",
        )
        print(
            "Owned resource observation:",
            {
                "phase": phase,
                "container": item["Id"],
                "role": role,
                "helper": helper,
                "nanoCpus": caps["NanoCpus"],
                "memory": caps["Memory"],
                "pids": caps["PidsLimit"],
                "running": item["State"]["Running"],
            },
            flush=True,
        )

    def helper_observation(self, item: dict, operation: str) -> None:
        self.resource_caps(item, helper=True, phase=operation)
        labels = item["Config"]["Labels"]
        require(
            labels.get("ww.release.run") in self.run_ids
            and labels.get("com.docker.compose.service")
            == ("worker" if operation == "chart_first" else "bot"),
            "sandbox_resource_identity",
        )
        # Metadata only: exec shares the existing container quota. No extra full
        # probe/child budget/cgroup, and no inferred host-wide2CPU hard ceiling.
        identities = self.command([*self.base, "ps", "--all", "--quiet"]).decode().split()
        require(
            0 < len(identities) <= 16 and len(set(identities)) == len(identities),
            "sandbox_container_count",
        )
        items = json.loads(self.command(["docker", "inspect", *identities], 30))
        require(
            {v["Id"] for v in items} == set(identities) and item["Id"] in identities,
            "sandbox_resource_identity",
        )
        active = []
        for value in items:
            current = value["Config"]["Labels"]
            require(
                current.get("ww.release.sandbox") == self.owner
                and current.get("com.docker.compose.project") == self.project,
                "sandbox_resource_identity",
            )
            if value["State"]["Running"]:
                active.append(
                    {
                        "container": value["Id"],
                        "role": current.get("com.docker.compose.service"),
                        "nanoCpus": value["HostConfig"]["NanoCpus"],
                        "startedAt": value["State"]["StartedAt"],
                    }
                )
        print(
            "Owned helper overlap:",
            {
                "phase": operation,
                "helper": item["Id"],
                "helperNanoCpus": item["HostConfig"]["NanoCpus"],
                "helperStartedAt": item["State"]["StartedAt"],
                "helperFinishedAt": item["State"]["FinishedAt"],
                "observation": "post-completion metadata, not instantaneous peak usage",
                "running": active,
                "configuredRunningPlusHelperNanoCpus": sum(v["nanoCpus"] for v in active)
                + item["HostConfig"]["NanoCpus"],
            },
            flush=True,
        )

    def first_chart(self, adapter: Native, bundle: Bundle) -> ChartProof:
        """One actual cold existing job on a fresh own helper, before any render warmup."""
        from scripts.release_lib.chart_observation import chart_observation
        from scripts.release_lib.runner import Runner

        run_id = uuid.uuid4().hex
        self.run_ids.add(run_id)
        self._save()  # Registry and child barrier precede any helper creation.
        operation = "chart_first"
        name = "ww-release-" + run_id + "-" + operation
        queue, job = "arq:queue", "ww-chart-" + run_id
        args = [
            *adapter.helper_compose(bundle, operation),
            "run",
            "--name",
            name,
            "--no-deps",
            "--no-tty",
            "--pull",
            "never",
            "--label",
            "ww.release.run=" + run_id,
            "--entrypoint",
            "python",
            "-e",
            "ADMIN_CHANNEL_ID=-100123",
            "worker",
            "/controlled/main.py",
            "worker",
            "--chart-first",
            queue,
            job,
        ]
        started_ns = time.monotonic_ns()
        try:
            raw = Runner(adapter.store, run_id).execute(args, operation, 120, container=name)
        except BaseException:
            # Read ONLY already captured controlled metadata, no new dependency
            # execution and no assumption the remote helper has stopped.
            output = adapter.store.runs / (run_id + "-" + operation + ".stdout")
            try:
                captured = (
                    output.read_bytes()
                    if output.is_file() and output.stat().st_size <= 16 * 1024**2
                    else b""
                )
                print(
                    "Owned chart observation:",
                    canonical(
                        chart_observation(
                            captured, job, queue, started_ns, time.monotonic_ns(), False
                        )
                    ).decode(),
                    flush=True,
                )
            except Exception:
                print("Owned chart observation unavailable", flush=True)
            if output.is_file() and output.stat().st_size <= 16 * 1024**2:
                prefix = b"OWNED_CHART_FIRST_USE_ERROR:"
                stage_count = 0
                for line in output.read_bytes().splitlines():
                    if stage_count < 16 and line in {
                        b"OWNED_CHART_STAGE:" + name
                        for name in (
                            b"driver_enter",
                            b"worker_create",
                            b"worker_created",
                            b"queued",
                            b"worker_run",
                            b"job_start",
                            b"photo_decoded",
                            b"job_end",
                            b"worker_return",
                        )
                    }:
                        print("Owned chart captured stage:", line.decode("ascii"), flush=True)
                        stage_count += 1
                    if line.startswith(prefix):
                        print(
                            "Owned chart first-use failure:",
                            canonical(probe_packet(line[len(prefix) :])).decode(),
                            flush=True,
                        )
            try:
                observed = json.loads(self.command(["docker", "inspect", name], 10))[0]
                labels = observed["Config"]["Labels"]
                require(
                    labels.get("ww.release.run") == run_id
                    and labels.get("ww.release.sandbox") == self.owner
                    and labels.get("com.docker.compose.project") == self.project
                    and observed["Image"] == bundle.manifest.runtime_identity.id,
                    "chart_helper_identity",
                )
                print(
                    "Owned chart failure state/caps:",
                    {
                        key: observed["State"][key]
                        for key in ("Running", "ExitCode", "OOMKilled", "StartedAt", "FinishedAt")
                    },
                    {
                        key: observed["HostConfig"][key]
                        for key in ("NanoCpus", "Memory", "PidsLimit")
                    },
                    flush=True,
                )
            except Exception as diagnostic_error:
                print(
                    "Owned chart failure metadata unavailable:",
                    type(diagnostic_error).__name__,
                    flush=True,
                )
            raise
        print(
            "Owned chart observation:",
            canonical(
                chart_observation(raw, job, queue, started_ns, time.monotonic_ns(), True)
            ).decode(),
            flush=True,
        )
        item = json.loads(self.command(["docker", "inspect", name]))[0]
        labels = item["Config"]["Labels"]
        require(
            item["Name"].removeprefix("/") == name
            and labels.get("ww.release.run") == run_id
            and labels.get("ww.release.sandbox") == self.owner
            and labels.get("com.docker.compose.project") == self.project
            and labels.get("com.docker.compose.service") == "worker"
            and labels.get("com.docker.compose.oneoff") == "True"
            and item["Image"] == bundle.manifest.runtime_identity.id
            and not item["State"]["Running"]
            and item["State"]["ExitCode"] == 0,
            "chart_helper_identity",
        )
        adapter.observe_helper(item, operation)
        limits = item["HostConfig"]
        require(
            limits["NanoCpus"] == 250000000
            and limits["Memory"] == 384 * 1024**2
            and limits["PidsLimit"] == 128,
            "chart_helper_caps",
        )
        require(
            not any(
                value.startswith(("MPLCONFIGDIR=", "XDG_CACHE_HOME=", "XDG_CONFIG_HOME="))
                for value in item["Config"]["Env"]
            ),
            "chart_cache_environment",
        )
        prefix = b"OWNED_CHART_FIRST_USE:"
        lines = [line[len(prefix) :] for line in raw.splitlines() if line.startswith(prefix)]
        require(len(lines) == 1, "chart_missing_proof")
        proof = ChartProof.read(probe_packet(lines[0]))
        require(proof.job == job and proof.queue == queue, "chart_job_binding")
        identity = item["Id"]
        require(
            len(identity) == 64 and all(c in "0123456789abcdef" for c in identity),
            "chart_helper_identity",
        )
        # Successful acknowledged exact helper is stopped. Remove ONLY that ID,
        # before later migration helpers, preserving the existing16-container cap.
        require(
            self.command(["docker", "rm", identity]).decode().strip() == identity,
            "chart_helper_cleanup",
        )
        print(
            "Owned cold chart first-use proof:",
            canonical(
                {
                    **proof.data(),
                    "container": identity,
                    "runtimeIdentity": bundle.manifest.runtime_identity.data(),
                    "nanoCpus": limits["NanoCpus"],
                    "memory": limits["Memory"],
                }
            ).decode(),
            flush=True,
        )
        return proof

    def bootstrap(self, candidate: Bundle) -> Native:
        # Synthetic initial adoption is confined to this newly allocated target.
        from scripts.release_lib.compose import validate
        from scripts.release_lib.state import Current, atomic_bytes

        store = self.store()
        root = store.root / "bundles" / self.previous.manifest.release[7:]
        root.parent.mkdir(mode=0o700)
        self.previous.stage(root)
        (root / "manifest.json").chmod(0o644)
        directory = store.root / "overrides"
        directory.mkdir(mode=0o700)
        atomic_bytes(
            directory / (self.previous.manifest.release[7:] + ".yaml"),
            validate(self.base, self.previous, root),
        )
        from scripts.release_lib.assets import publish

        publish(
            self.previous.root / "frontend",
            self.root / "static",
            self.previous.manifest.payload.files,
            True,
        )
        self._proxy()
        adapter = _OwnedNative(self)
        self.baseline_schema(adapter)
        # CI-only fresh-target preparation, no Run STAGED/ACTIVE or verification
        # receipt. Later Native.stage re-attests these exact known bytes and does
        # not repeat the load. No shipping source/backup/plan gate is bypassed.
        candidate_root = store.root / "bundles" / candidate.manifest.release[7:]
        candidate.stage(candidate_root)
        (candidate_root / "manifest.json").chmod(0o644)
        atomic_bytes(
            directory / (candidate.manifest.release[7:] + ".yaml"),
            validate(self.base, candidate, candidate_root),
        )
        self.load(candidate)
        self.first_chart(adapter, candidate)
        for roles in (("worker", "scheduler"), ("bot",)):
            self.command(
                [
                    *adapter.compose(self.previous),
                    "up",
                    "-d",
                    "--no-deps",
                    "--no-build",
                    "--pull",
                    "never",
                    *roles,
                ]
            )
            self._capture(roles)
            try:
                started = time.monotonic()
                samples = adapter._readiness(roles, self.previous, 120)
                print(
                    "Owned baseline readiness returned:",
                    canonical(
                        {
                            "roles": list(roles),
                            "elapsed_ms": int((time.monotonic() - started) * 1000),
                            "renewed": [
                                sample["role"] for sample in samples if sample["heartbeat_renewed"]
                            ],
                        }
                    ).decode(),
                    flush=True,
                )  # Existing samples only; no extra FULL, key/payload or budget refund.
            except Exception:
                self.role_diagnostics(roles)
                raise
        store.update_current(
            Current(
                1, self.project, self.previous.manifest.release, adapter.inventory(), False, None
            )
        )
        return adapter

    def role_diagnostics(self, roles: tuple[str, ...]) -> None:
        """Only empty, owned synthetic bootstrap roles; never a shipping log probe."""
        for identity, role in self.recorded.items():
            if role not in roles:
                continue
            try:
                item = json.loads(self.command(["docker", "inspect", identity]))[0]
                labels = item["Config"]["Labels"]
                require(
                    item["Id"] == identity
                    and labels.get("ww.release.sandbox") == self.owner
                    and labels.get("com.docker.compose.project") == self.project,
                    "sandbox_container_ownership",
                )
                print(
                    "Owned bootstrap role state:",
                    role,
                    {
                        k: item["State"][k]
                        for k in ("Running", "ExitCode", "OOMKilled", "StartedAt")
                    },
                    {k: item["HostConfig"][k] for k in ("NanoCpus", "Memory", "PidsLimit")},
                    flush=True,
                )
                # Fixed, non-argv process columns and cgroup counters; NO Python/import
                # or normal inspect dispatch after the exhausted FULL budget.
                args = [
                    ["docker", "logs", "--tail", "30", identity],
                    ["docker", "top", identity, "-eo", "pid,ppid,stat,etimes,time,comm,wchan:32"],
                    [
                        "docker",
                        "stats",
                        "--no-stream",
                        "--format",
                        "{{.CPUPerc}} {{.MemUsage}} {{.PIDs}}",
                        identity,
                    ],
                ]
                if item["State"]["Running"]:
                    args.append(["docker", "exec", identity, "cat", "/release-runtime/ready.json"])
                    args.append(
                        [
                            "docker",
                            "exec",
                            identity,
                            "cat",
                            "/sys/fs/cgroup/cpu.stat",
                            "/sys/fs/cgroup/memory.events",
                            "/sys/fs/cgroup/pids.current",
                        ]
                    )

                for command in args:
                    result = subprocess.run(command, capture_output=True, timeout=10)
                    print(
                        "Owned bootstrap diagnostic:",
                        role,
                        result.returncode,
                        (result.stdout + result.stderr)[-8192:].decode(errors="replace"),
                        flush=True,
                    )
            except Exception as error:
                print(
                    "Owned bootstrap diagnostic unavailable:",
                    role,
                    type(error).__name__,
                    flush=True,
                )

    def _actor(self, action: Callable[[], None], timeout: int = 600) -> int:
        # Only this newly allocated synthetic target: no shipping mutation timeout.
        pid = os.fork()
        if pid == 0:
            try:
                action()
            except BaseException as exc:
                from scripts.release_lib.contracts import ReleaseError
                from scripts.release_lib.state import atomic

                code = str(exc) if isinstance(exc, ReleaseError) else type(exc).__name__
                atomic(self.root / "actor-outcome.json", {"code": code})
                os._exit(74)
            os._exit(0)
        fd = os.pidfd_open(pid)
        try:
            until = time.monotonic() + timeout
            while time.monotonic() < until:
                observed, status = os.waitpid(pid, os.WNOHANG)
                if observed:
                    result = os.waitstatus_to_exitcode(status)
                    if result == 74:
                        code = json.loads((self.root / "actor-outcome.json").read_bytes())["code"]
                        require(False, "synthetic_actor_failed:" + code)
                    return result
                time.sleep(0.1)
            raise TimeoutError("synthetic_actor_deadline")
        finally:
            # pidfd binds this exact child; target services remain registry-owned.
            if not select.select([fd], [], [], 0)[0]:
                signal.pidfd_send_signal(fd, signal.SIGTERM)
                until = time.monotonic() + 2
                while time.monotonic() < until:
                    observed, _ = os.waitpid(pid, os.WNOHANG)
                    if observed:
                        break
                    time.sleep(0.05)
                else:
                    signal.pidfd_send_signal(fd, signal.SIGKILL)
                    os.waitpid(pid, 0)
            os.close(fd)

    def continuity(self, mode: str) -> dict:
        require(mode in ("seed", "snapshot", "consume"), "synthetic_fixture_mode")
        adapter = _OwnedNative(self)
        identity = adapter.one("bot")["Id"]
        raw = self.command(
            ["docker", "exec", identity, "python", "/controlled/continuity.py", mode], 30
        ).decode()
        lines = [
            line.removeprefix("OWNED_CONTINUITY:")
            for line in raw.splitlines()
            if line.startswith("OWNED_CONTINUITY:")
        ]
        require(len(lines) == 1, "synthetic_fixture_response")
        return json.loads(lines[0])

    def rehearsal_plan(self, bundle: Bundle):
        from scripts.release_lib.contracts import (
            Deadlines,
            Plan,
            digest,
        )
        from scripts.release_lib.runtime import engine as observed_engine

        require(
            bundle.manifest.release != self.previous.manifest.release, "synthetic_distinct_pair"
        )
        require(
            any(
                item.source == self.previous.manifest.payload.source
                and item.index == self.previous.manifest.payload.index
                for item in bundle.manifest.payload.retained
            ),
            "synthetic_retained_pair",
        )
        adapter = _OwnedNative(self)
        adapter.preflight(bundle)
        if self.seeded is None:
            self.seeded = self.continuity("seed")
            # Fixture simulates old-writer metadata taint, not an old release.
            adapter.store.update_current(dataclasses.replace(adapter.store.current(), tainted=True))
        self.remember(bundle)  # Pending load identity is durable before effects.
        run_id = uuid.uuid4().hex
        self.run_ids.add(run_id)
        self._save()
        current = adapter.store.current()
        # This is an owned rehearsal nonce, NOT an invented completed Verification.
        plan = Plan(
            1,
            bundle.manifest.release,
            self.project,
            current.release,
            adapter.database(),
            adapter.inventory(),
            digest(canonical({"owned_rehearsal": self.owner, "run": run_id})),
            adapter.target.agent_source,
            Deadlines(1800, 900, 600, 300, 90, 120),
            bundle.manifest.runtime_identity,
            observed_engine(),
        )
        snapshot = adapter.backup(plan, self.root / ("manual-" + run_id + ".dump"), run_id)
        return adapter, plan, snapshot

    def rollback_after_lost_static_ack(self, bundle: Bundle) -> None:
        from scripts.release_lib.engine import Engine
        from scripts.release_lib.gates import SourceGate

        adapter, plan, snapshot = self.rehearsal_plan(bundle)

        class LostStaticAck(_OwnedNative):
            def execute(self, action: Action, run: Run, artifact: Bundle) -> None:
                super().execute(action, run, artifact)
                if action == "static":
                    os._exit(72)

        def interrupted() -> None:
            operations = LostStaticAck(self)
            controller = Engine(adapter.store, operations, SourceGate())
            controller.drive(controller._begin(plan, snapshot, bundle), bundle)

        require(self._actor(interrupted) == 72, "synthetic_static_ack_fixture")
        controller = Engine(adapter.store, adapter, SourceGate())
        run = adapter.store.read(snapshot.run)
        before = canonical(run.data())
        require(controller.recover(run, bundle) == "ENTRY_ACTIVE", "synthetic_static_recovery")
        require(canonical(adapter.store.read(run.id).data()) == before, "recover_wrote_journal")
        completed = controller._rollback(run, bundle, self.previous.manifest.release)
        require(completed.state == "ROLLED_BACK", "synthetic_rollback")
        require(
            adapter.store.current().release == self.previous.manifest.release
            and adapter.store.current().active_run is None,
            "synthetic_rollback",
        )
        adapter.role_proofs(self.previous)
        assert self.seeded is not None
        assert_continuity(self.seeded, self.continuity("snapshot"))

    def cutover_after_lost_schema_ack(self, bundle: Bundle):
        from scripts.release_lib.contracts import ImageProof, RoleProof, load_json
        from scripts.release_lib.engine import Engine
        from scripts.release_lib.gates import SourceGate

        adapter, plan, snapshot = self.rehearsal_plan(bundle)
        run_id = snapshot.run

        class LostAck(_OwnedNative):
            def execute(self, action: Action, run: Run, artifact: Bundle) -> None:
                super().execute(action, run, artifact)
                if action == "migrate":
                    # Side effect known in daemon/SQL, controller did not mark it.
                    os._exit(73)

        def interrupted() -> None:
            operations = LostAck(self)
            controller = Engine(adapter.store, operations, SourceGate())
            controller.drive(controller._begin(plan, snapshot, bundle), bundle)

        require(self._actor(interrupted) == 73, "synthetic_schema_ack_fixture")
        controller = Engine(adapter.store, adapter, SourceGate())
        interrupted_run = adapter.store.read(run_id)
        before = canonical(interrupted_run.data())
        schema_child = adapter.store.runs / (run_id + "-schema.child.json")
        child_before = schema_child.read_bytes()
        require(
            controller.recover(interrupted_run, bundle) == "SCHEMA_READY",
            "synthetic_schema_recovery",
        )
        require(canonical(adapter.store.read(run_id).data()) == before, "recover_wrote_journal")
        # Source authorization stays in public resume; only NEW OwnedSandbox uses
        # shared private mechanics to avoid source-CI/artifact-CI self dependency.
        completed = controller._resume(interrupted_run, bundle, "SCHEMA_READY")
        require(
            completed.state == "ACTIVE" and completed.original_backup == snapshot,
            "synthetic_cutover",
        )
        require(schema_child.read_bytes() == child_before, "schema_operation_repeated")
        image = ImageProof.read(load_json(adapter.store.runs / (run_id + "-image-proof.json")))
        roles: tuple[RoleProof, ...] = adapter.role_proofs(bundle)
        assert self.seeded is not None
        assert_continuity(self.seeded, self.continuity("snapshot"))
        consumed = self.continuity("consume")
        require(
            consumed.get("epoch") == 7 and consumed.get("stale_delivery_ignored") is True,
            "synthetic_post_restart_receipt",
        )
        return completed, image, roles, adapter.metadata()

    def profile(self) -> Target:
        # Called only after owned Nginx public random loopback binding is created.
        nginx = json.loads(self.command(["docker", "inspect", self.project + "-nginx-1"]))[0]
        require(self.recorded.get(nginx["Id"]) == "nginx", "sandbox_container_ownership")
        require(self.nginx_id == nginx["Id"], "sandbox_container_unconfirmed")
        print(
            "Exact owned Nginx status:",
            json.dumps(
                {
                    "running": nginx["State"]["Running"],
                    "bindings": {
                        key: nginx["NetworkSettings"]["Ports"].get(key)
                        for key in ("8088/tcp", "8089/tcp")
                    },
                }
            ),
            flush=True,
        )
        if not nginx["State"]["Running"]:
            result = subprocess.run(
                ["docker", "logs", "--tail", "20", nginx["Id"]],
                capture_output=True,
                timeout=5,
            )
            diagnostic = (result.stdout + result.stderr)[-4096:].decode(errors="replace")
            print("Exact owned Nginx startup diagnostic:", diagnostic, flush=True)
            require(False, "sandbox_proxy_startup")
        networks = [
            json.loads(self.command(["docker", "network", "inspect", n.identity]))[0]
            for n in self.networks
            if n.identity is not None
        ]
        identities = {identity for n in networks for identity in n["Containers"]}
        require(
            len(identities) <= 16
            and all(len(i) == 64 and all(c in "0123456789abcdef" for c in i) for i in identities),
            "sandbox_membership_cap",
        )
        require(nginx["Id"] in identities, "sandbox_network_membership")
        members = json.loads(self.command(["docker", "inspect", *sorted(identities)]))
        topology(self.owner, self.project, self.networks, networks, members, nginx["Id"])
        bindings = nginx["NetworkSettings"]["Ports"]["8088/tcp"]
        require(
            isinstance(bindings, list)
            and len(bindings) == 1
            and bindings[0]["HostIp"] == "127.0.0.1",
            "sandbox_loopback",
        )
        private = nginx["NetworkSettings"]["Ports"]["8089/tcp"]
        require(
            isinstance(private, list) and len(private) == 1 and private[0]["HostIp"] == "127.0.0.1",
            "sandbox_loopback",
        )
        docker_root = (
            self.command(["docker", "info", "--format", "{{.DockerRootDir}}"]).decode().strip()
        )
        source = (
            self.command(["git", "-C", str(self.control), "rev-parse", "HEAD"]).decode().strip()
        )
        return Target(
            1,
            self.project,
            str(self.root / "private"),
            str(self.config),
            self.project,
            str(self.root / "static"),
            str(self.root / "gate/closed"),
            str(self.root / "nginx.conf"),
            self.project + "-nginx-1",
            "http://127.0.0.1:" + bindings[0]["HostPort"],
            "http://127.0.0.1:" + private[0]["HostPort"],
            "/webhook",
            docker_root,
            "postgres",
            source,
            agent_hash(self.control),
            None,
            str(self.control / "scripts/release_agent.py"),
        )

    def capability(self) -> None:
        """Four small loopback HTTP observations, NOT an app verification receipt."""
        import urllib.error
        import urllib.request

        from scripts.release_lib.smoke import NoRedirect, request_deadline

        require(self.previous is None, "sandbox_capability_only")
        target = self.profile()
        nginx = self.nginx_id
        require(nginx is not None, "sandbox_container_unconfirmed")
        # Fixed own fixture metadata only, before heavy work; no env/contents.
        for args in (
            [
                "docker",
                "exec",
                nginx,
                "stat",
                "-c",
                "%a:%u:%g:%s:%n",
                "/www",
                "/www/app",
                "/www/app/index.html",
            ],
        ):
            print("Owned static metadata:", self.command(args, 5).decode()[-4096:], flush=True)
        opener = urllib.request.build_opener(NoRedirect(), urllib.request.ProxyHandler({}))
        for base in (target.public_url, target.private_url):
            for path, expected in (("/app/", 200), ("/not-an-api", 404)):
                with request_deadline(5):
                    try:
                        response = opener.open(base + path, timeout=5)
                    except urllib.error.HTTPError as error:
                        response = error
                    with response:
                        data = response.read(65537)
                        if response.status != expected:
                            # Nginx error log uses stderr; both streams are bounded by
                            # the fixed twenty-line own fixture tail and five-second wait.
                            error = subprocess.run(
                                ["docker", "logs", "--tail", "20", nginx],
                                capture_output=True,
                                timeout=5,
                            )
                            print(
                                "Owned static diagnostic:",
                                (error.stdout + error.stderr)[-4096:].decode(errors="replace"),
                                flush=True,
                            )
                        require(
                            response.status == expected and len(data) <= 65536,
                            "sandbox_capability_http",
                        )
                        if expected == 200:
                            require(
                                data == b"owned-topology-capability\n", "sandbox_capability_bytes"
                            )
        print(
            "Owned early Nginx topology/two loopback HTTP bindings verified (static only)",
            flush=True,
        )

    def store(self) -> Store:
        return Store(self.root / "private")

    def __exit__(self, kind, value, trace):
        if (self.root / "allocation.json").exists():
            reconcile(self.root, self.owner)
        if self.temporary is not None:
            self.temporary.cleanup()
        else:
            shutil.rmtree(self.root)


class _OwnedNative(Native):
    """Only fresh OwnedSandbox constructs this adapter; no public mode/profile flag."""

    def __init__(self, sandbox: OwnedSandbox) -> None:
        self._owned = sandbox
        self._readiness_seen: dict[str, str] | None = None
        super().__init__(sandbox.profile(), sandbox.store())

    def helper_compose(self, bundle: Bundle, operation: str) -> list[str]:
        regular = super().compose(bundle)  # Keep the SAME sealed override validation.
        return [*self._owned.helper_base(self, operation), *regular[len(self.base) :]]

    def observe_helper(self, item: dict, operation: str) -> None:
        self._owned.helper_observation(item, operation)

    def containers(self, service: str, *, deadline: float | None = None) -> list[dict]:
        if self._readiness_seen is not None:
            self._readiness_seen.pop(service, None)
        values = super().containers(service, deadline=deadline)
        if service in ("bot", "worker", "scheduler"):
            for item in values:
                self._owned.resource_caps(item, helper=False, phase="runtime")
            if self._readiness_seen is not None and len(values) == 1:
                self._readiness_seen[service] = values[0]["Id"]
        return values

    def _readiness(
        self, roles: tuple[str, ...], bundle: Bundle, timeout: int, renew: bool = True
    ) -> tuple[dict[str, object], ...]:
        from src.release_probe_observation import read as observation

        self._readiness_seen = {}
        try:
            return super()._readiness(roles, bundle, timeout, renew)
        except Exception as error:
            # Only exact IDs just observed through owned resource/identity guards.
            # No extra FULL, exec, replacement lookup or acknowledgement of exit.
            for role, identity in self._readiness_seen.items():
                try:
                    result = subprocess.run(
                        ["docker", "logs", "--tail", "30", identity],
                        capture_output=True,
                        timeout=10,
                    )
                    notes = (
                        (observation(result.stdout[-4096:]) + observation(result.stderr[-4096:]))[
                            :4
                        ]
                        if result.returncode == 0
                        else []
                    )
                    error.add_note(
                        "Owned resident probe observation: "
                        + canonical({"role": role, "records": notes}).decode()
                    )
                except Exception:
                    error.add_note("Owned resident probe observation unavailable")
            raise
        finally:
            self._readiness_seen = None


def topology(
    owner: str,
    project: str,
    records: tuple[Network, ...],
    networks: list[dict],
    members: list[dict],
    nginx_id: str,
) -> None:
    """Actual daemon observations, never requested HostConfig bindings as proof."""
    require(
        len(records) == 2 and len(networks) == 2 and all(n.identity is not None for n in records),
        "sandbox_network_unconfirmed",
    )
    by_kind = {}
    for record, observed in zip(records, networks, strict=True):
        require(record.matches(observed, project), "sandbox_network_ownership")
        by_kind[record.kind] = observed
    require(set(by_kind["ingress"]["Containers"]) == {nginx_id}, "sandbox_ingress_membership")
    by_id = {item["Id"]: item for item in members}
    require(
        len(by_id) == len(members) and set(by_id) == set(by_kind["owned"]["Containers"]),
        "sandbox_network_membership",
    )
    owned_id, ingress_id = (n.identity for n in records)
    for identity, item in by_id.items():
        labels = item["Config"]["Labels"]
        role = labels.get("com.docker.compose.service")
        require(
            labels.get("ww.release.sandbox") == owner
            and labels.get("com.docker.compose.project") == project
            and role in ("nginx", "postgres", "redis", "bot", "worker", "scheduler"),
            "sandbox_container_ownership",
        )
        actual = {v["NetworkID"] for v in item["NetworkSettings"]["Networks"].values()}
        expected = {owned_id, ingress_id} if identity == nginx_id else {owned_id}
        require(
            actual == expected and (role == "nginx") == (identity == nginx_id),
            "sandbox_network_membership",
        )
        ports = {key: value for key, value in item["NetworkSettings"]["Ports"].items() if value}
        require(
            set(ports) == ({"8088/tcp", "8089/tcp"} if identity == nginx_id else set()),
            "sandbox_loopback",
        )
        host_ports = []
        for values in ports.values():
            require(
                len(values) == 1
                and values[0]["HostIp"] == "127.0.0.1"
                and values[0]["HostPort"].isascii()
                and values[0]["HostPort"].isdigit()
                and 0 < int(values[0]["HostPort"]) <= 65535,
                "sandbox_loopback",
            )
            host_ports.append(values[0]["HostPort"])
        require(len(set(host_ports)) == len(host_ports), "sandbox_loopback")


def assert_continuity(before: dict, after: dict) -> None:
    expected = json.loads(json.dumps(before))
    for table in ("whois_cache", "ssl_cache", "dns_cache", "email_intel_cache"):
        require(len(expected[table]) == 1, "synthetic_fixture_rows")
        expected[table][0]["last_result_code"] = None
        if table == "email_intel_cache":
            expected[table][0]["last_attempt_at"] = None
    require(expected == after, "synthetic_continuity_changed")
