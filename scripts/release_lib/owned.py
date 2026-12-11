"""Fresh bounded synthetic infrastructure allocated by artifact rehearsal only.

No existing Target/profile is accepted here; shipping agent never calls this module.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

from scripts.release_lib.bundle import Bundle
from scripts.release_lib.contracts import canonical, require
from scripts.release_lib.profile import Target
from scripts.release_lib.runtime import attest
from scripts.release_lib.sandbox_registry import Allocation, BaseImage, LoadedImage, reconcile, save
from scripts.release_lib.state import Store
from scripts.release_lib.transport import agent_hash


class OwnedSandbox:
    def __init__(self, root: Path, previous: Bundle) -> None:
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
        self.started = False

    def command(self, args: list[str], timeout: int = 120) -> bytes:
        result = subprocess.run(args, check=True, capture_output=True, timeout=timeout)
        require(len(result.stdout) <= 16 * 1024**2, "sandbox_output_cap")
        return result.stdout

    def load(self, bundle: Bundle):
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
            ),
        )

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
            self.load(self.previous)
            # Public base images are resolved once; actual immutable IDs are recorded.
            for role, image in (
                ("postgres", "postgres:16-alpine"),
                ("redis", "redis:7-alpine"),
                ("nginx", "nginx:stable-alpine"),
            ):
                self.command(["docker", "pull", image], 180)
                value = json.loads(self.command(["docker", "image", "inspect", image]))[0]
                require(
                    isinstance(value["Id"], str) and value["Id"].startswith("sha256:"),
                    "sandbox_base_image",
                )
                self.images[role] = value["Id"]
                self._save()
            for name in ("gate", "probe", "static", "entry"):
                (self.root / name).mkdir(mode=0o755)
            shutil.copyfile(
                self.control / "tests/release/offline_entry.py", self.root / "entry/main.py"
            )
            (self.root / "entry/main.py").chmod(0o644)
            config = self._configuration()
            self.config.write_bytes(canonical(config))
            self._save()
            self.started = True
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

    def _configuration(self) -> dict:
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
            "ENVIRONMENT": "development",
            "WEBHOOK_PORT": "8080",
        }
        for role in ("bot", "worker", "scheduler"):
            services[role] = {
                "image": self.previous.manifest.runtime_identity.id,
                "pull_policy": "never",
                "command": ["python", "/controlled/main.py", role],
                "environment": environment,
                "volumes": [str(self.root / "entry/main.py") + ":/controlled/main.py:ro"],
                "mem_limit": "384m",
                "cpus": 0.25,
            }
        for value in services.values():
            value.update(labels=labels, pids_limit=128, restart="no", networks=["owned"])
        return {"services": services, "networks": {"owned": {"internal": True, "labels": labels}}}

    def _capture(self, services: tuple[str, ...]) -> None:
        for role in services:
            raw = self.command([*self.base, "ps", "--all", "--quiet", role]).decode().split()
            require(len(raw) == 1, "sandbox_container_count")
            value = json.loads(self.command(["docker", "inspect", raw[0]]))[0]
            require(
                value["Config"]["Labels"].get("ww.release.sandbox") == self.owner
                and value["Config"]["Labels"].get("com.docker.compose.project") == self.project
                and value["Config"]["Labels"].get("com.docker.compose.service") == role,
                "sandbox_container_ownership",
            )
            self.recorded[value["Id"]] = role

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
        config = (
            "pid /tmp/nginx.pid; error_log /dev/stderr warn; events { worker_connections 128; } "
            "http { include /etc/nginx/mime.types; access_log off; "
            "server { listen 8088; "
            + static
            + "location / { include /etc/nginx/release-gate.conf; resolver 127.0.0.11 valid=1s; "
            "set $backend bot:8080; proxy_pass http://$backend; } } "
            "server { listen unix:/probe/nginx.sock; " + static + "location / { return 404; } } }"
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
                {"target": 8088, "published": "0", "host_ip": "127.0.0.1", "protocol": "tcp"}
            ],
            "volumes": [
                str(self.root / "nginx.conf") + ":/etc/nginx/nginx.conf:ro",
                str(self.root / "gate.conf") + ":/etc/nginx/release-gate.conf:ro",
                str(self.root / "gate") + ":/var/lib/ww-release-gate:ro",
                str(self.root / "static") + ":/www/app:ro",
                str(self.root / "probe") + ":/probe",
            ],
            "tmpfs": ["/tmp:size=8m", "/var/cache/nginx:size=16m"],
            "read_only": True,
            "mem_limit": "64m",
            "cpus": 0.1,
            "pids_limit": 32,
            "restart": "no",
            "networks": ["owned"],
        }
        self.config.write_bytes(canonical(value))
        self.command(
            [*self.base, "up", "-d", "--no-deps", "--no-build", "--pull", "never", "nginx"]
        )
        self._capture(("nginx",))

    def bootstrap(self):
        # Synthetic initial adoption is confined to this newly allocated target.
        from scripts.release_lib.compose import validate
        from scripts.release_lib.native import Native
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
        shutil.copytree(self.previous.root / "frontend", self.root / "static", dirs_exist_ok=True)
        self._proxy()
        adapter = Native(self.profile(), store)
        args = [
            *adapter.compose(self.previous),
            "run",
            "--name",
            self.project + "-bootstrap",
            "--no-deps",
            "--no-tty",
            "--pull",
            "never",
            "--entrypoint",
            "python",
        ]
        for key in ("WW_RELEASE_MANIFEST", "WW_RELEASE_DIR", "WW_RELEASE_ROLE", "WW_RELEASE_ID"):
            args += ["-e", key + "="]
        self.command(
            [*args, "bot", "-m", "alembic", "upgrade", self.previous.manifest.payload.schema_head],
            300,
        )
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
            adapter._readiness(roles, self.previous, 120)
        store.update_current(
            Current(
                1, self.project, self.previous.manifest.release, adapter.inventory(), False, None
            )
        )
        return adapter

    def profile(self) -> Target:
        # Called only after owned Nginx public random loopback binding is created.
        nginx = json.loads(self.command(["docker", "inspect", self.project + "-nginx-1"]))[0]
        bindings = nginx["NetworkSettings"]["Ports"]["8088/tcp"]
        require(len(bindings) == 1 and bindings[0]["HostIp"] == "127.0.0.1", "sandbox_loopback")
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
            "unix:" + str(self.root / "probe/nginx.sock"),
            "/webhook",
            docker_root,
            "postgres",
            source,
            agent_hash(self.control),
            None,
            str(self.control / "scripts/release_agent.py"),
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
