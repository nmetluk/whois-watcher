"""One exact-owned PG target. No source DSN, pull, adoption or application jobs."""

from __future__ import annotations

import asyncio
import dataclasses
import json
import os
import re
import secrets
import stat
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from scripts.release_lib.contracts import Record, canonical, digest, hash_value, require, unique
from scripts.release_lib.drill_image import PG_ID
from scripts.release_lib.drill_image import metadata as pg_image_metadata
from scripts.release_lib.drill_readback import attest
from scripts.release_lib.state import Child, atomic, process_identity, secure_dir
from src.services.restore_control import private_file
from src.services.restore_io import owned_thread
from src.services.restore_process import ChildFailedError, confirmed_exit, environment, execute

DATA = "/var/lib/postgresql/data"
SOCKET = "/run/postgresql"
TMPFS = {
    DATA: "rw,nosuid,nodev,noexec,size=536870912,uid=999,gid=999,mode=0700",
    SOCKET: "rw,nosuid,nodev,noexec,size=8388608,uid=999,gid=999,mode=0700",
    "/tmp": "rw,nosuid,nodev,noexec,size=16777216,uid=999,gid=999,mode=0700",
}


@dataclass(frozen=True)
class Resource(Record):
    format: Literal[1]
    run: str
    nonce: str
    name: str
    daemon: str
    image: str
    configuration: str
    cid: str | None
    state: Literal["PLANNED", "CREATED", "STARTED", "REMOVED"]

    def validate(self) -> None:
        require(
            bool(re.fullmatch(r"[0-9a-f]{32}", self.run))
            and bool(re.fullmatch(r"[0-9a-f]{32}", self.nonce)),
            "resource_identity",
        )
        require(self.name == "ww-restore-" + self.run + "-" + self.nonce, "resource_name")
        require(self.image == PG_ID, "resource_image")
        hash_value(self.daemon)
        hash_value(self.configuration)
        require(self.cid is None or bool(re.fullmatch(r"[0-9a-f]{64}", self.cid)), "resource_cid")
        require((self.state == "PLANNED") == (self.cid is None), "resource_state")


def docker_environment() -> dict[str, str]:
    value = environment()
    for name in ("HOME", "DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_CONFIG", "XDG_RUNTIME_DIR"):
        if name in os.environ:
            value[name] = os.environ[name]
    return value


class OwnedPostgres:
    def __init__(self, root: Path, run: str, deadline: float, *, existing: bool = False) -> None:
        require(bool(re.fullmatch(r"[0-9a-f]{32}", run)), "drill_run")
        self.root, self.run, self.deadline = root, run, deadline
        self.children = root / "children"
        for folder in (root, self.children):
            if existing:
                observed = folder.lstat()
                require(
                    stat.S_ISDIR(observed.st_mode)
                    and not folder.is_symlink()
                    and observed.st_uid == os.getuid()
                    and observed.st_mode & 0o077 == 0,
                    "resource_recorded_directory",
                )
            else:
                secure_dir(folder)
        self.record = root / "resource.json"
        self.archive = root / "input.dump"
        self.resource: Resource | None = None
        self.user = "drill_" + run
        self.database = "drill_" + run
        self.env = docker_environment()
        self.image_proof: dict[str, object] | None = None
        self.phase_deadline = deadline
        self.metadata_cap = 65536
        self.diagnostic_cap = 262144
        self.expected_environment = json.loads(pg_image_metadata().config_bytes)["config"]["Env"]

    def remaining(self, ceiling: float, deadline: float | None = None) -> float:
        value = (
            min(self.deadline, self.phase_deadline, deadline or self.deadline) - time.monotonic()
        )
        require(value > 0 and ceiling > 0, "drill_deadline")
        return min(ceiling, value)

    @contextmanager
    def window(self, ceiling: float) -> Iterator[None]:
        """Nested work shares one absolute phase budget, including ownership checks."""
        previous = self.phase_deadline
        self.phase_deadline = time.monotonic() + self.remaining(ceiling)
        try:
            yield
        finally:
            self.phase_deadline = previous

    async def command(
        self,
        args: list[str],
        stage: str,
        timeout: float,
        *,
        input_bytes: bytes | None = None,
        cap: int = 65536,
        sink: Callable[[bytes], Awaitable[None]] | None = None,
    ) -> bytes:
        operation = stage + "_" + uuid.uuid4().hex

        async def chunks() -> AsyncIterator[bytes]:
            if input_bytes is not None:
                for start in range(0, len(input_bytes), 65536):
                    yield input_bytes[start : start + 65536]

        return await execute(
            "docker",
            args,
            marker=self.children / (operation + ".json"),
            operation=operation,
            env=self.env,
            deadline=time.monotonic() + self.remaining(timeout),
            stdout_cap=min(cap, self.metadata_cap) if sink is None else cap,
            stderr_cap=self.diagnostic_cap,
            input_stream=chunks() if input_bytes is not None else None,
            stdout_sink=sink,
        )

    async def daemon(self) -> str:
        raw = await self.command(
            [
                "info",
                "--format",
                '{"id":{{json .ID}},"root":{{json .DockerRootDir}},"driver":{{json .DriverStatus}},"security":{{json .SecurityOptions}}}',
            ],
            "daemon",
            30,
        )
        value = json.loads(raw, object_pairs_hook=unique)
        require(
            isinstance(value, dict)
            and set(value) == {"id", "root", "driver", "security"}
            and isinstance(value["id"], str)
            and bool(value["id"])
            and isinstance(value["root"], str)
            and bool(value["root"]),
            "daemon_identity",
        )
        require(
            isinstance(value["driver"], list)
            and all(
                isinstance(row, list)
                and len(row) == 2
                and all(isinstance(item, str) for item in row)
                for row in value["driver"]
            )
            and ["driver-type", "io.containerd.snapshotter.v1"] in value["driver"]
            and isinstance(value["security"], list)
            and all(isinstance(item, str) for item in value["security"]),
            "resource_store",
        )
        value["driver"] = sorted(value["driver"])
        value["security"] = sorted(value["security"])
        actual = digest(canonical(value))
        if self.resource is not None:
            require(actual == self.resource.daemon, "daemon_changed")
        return actual

    def _plan(self, daemon: str) -> Resource:
        require(
            not self.record.exists() and not self.record.is_symlink(), "resource_already_exists"
        )
        st = self.archive.lstat()
        require(
            stat.S_ISREG(st.st_mode)
            and st.st_uid == os.getuid()
            and st.st_nlink == 1
            and stat.S_IMODE(st.st_mode) == 0o444
            and 0 < st.st_size <= 67108864,
            "resource_archive",
        )
        nonce = uuid.uuid4().hex
        value = Resource(
            1,
            self.run,
            nonce,
            "ww-restore-" + self.run + "-" + nonce,
            daemon,
            PG_ID,
            digest(
                canonical(
                    {"tmpfs": TMPFS, "archive": str(self.archive), "inode": [st.st_dev, st.st_ino]}
                )
            ),
            None,
            "PLANNED",
        )
        value.validate()
        atomic(self.record, value.data())
        return value

    def _save(self, value: Resource) -> None:
        value.validate()
        atomic(self.record, value.data())
        self.resource = value  # Transfer into owner scope before thread completion/cancellation.

    async def _attest_image(self) -> None:
        with self.window(120):
            self.image_proof = await attest(self)

    async def create(self) -> None:
        require(self.resource is None, "resource_already_exists")
        with self.window(30):
            await self._attest_image()
            await self._create()

    async def _create(self) -> None:
        daemon = await self.daemon()
        self.resource = await owned_thread(self._plan, daemon)
        value = self.resource
        args = [
            "create",
            "--name=" + value.name,
            "--platform=linux/amd64",
            "--pull=never",
            "--user=999:999",
            "--read-only",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--network=none",
            "--restart=no",
            "--cpus=0.50",
            "--memory=1073741824",
            "--pids-limit=128",
            "--label=ww.restore.run=" + self.run,
            "--label=ww.restore.nonce=" + value.nonce,
            "--label=ww.restore.kind=target",
        ]
        for path, options in TMPFS.items():
            args.append("--tmpfs=" + path + ":" + options)
        args.extend(
            [
                "--mount=type=bind,source=" + str(self.archive) + ",target=/input.dump,readonly",
                "--entrypoint=/usr/bin/sleep",
                PG_ID,
                "infinity",
            ]
        )
        raw = await self.command(args, "create", 30)
        cid = raw.decode("ascii").strip()
        require(bool(re.fullmatch(r"[0-9a-f]{64}", cid)), "resource_create_unknown")
        await owned_thread(self._save, dataclasses.replace(value, cid=cid, state="CREATED"))
        await self.inspect()

    async def inspect(self) -> dict:
        require(self.resource is not None and self.resource.cid is not None, "resource_unknown")
        await self.daemon()
        value = self.resource
        raw = await self.command(["container", "inspect", value.cid], "inspect", 30)
        rows = json.loads(raw, object_pairs_hook=unique)
        require(
            isinstance(rows, list) and len(rows) == 1 and isinstance(rows[0], dict),
            "resource_inspect",
        )
        item = rows[0]
        config, host = item["Config"], item["HostConfig"]
        require(
            item["Id"] == value.cid
            and item["Name"] == "/" + value.name
            and item["Image"] == PG_ID
            and config["Image"] == PG_ID
            and config["User"] == "999:999"
            and config["Entrypoint"] == ["/usr/bin/sleep"]
            and config["Cmd"] == ["infinity"]
            and config["Env"] == self.expected_environment
            and not config.get("Healthcheck")
            and config["Labels"].get("ww.restore.run") == self.run
            and config["Labels"].get("ww.restore.nonce") == value.nonce
            and config["Labels"].get("ww.restore.kind") == "target",
            "resource_ownership",
        )
        require(
            host["ReadonlyRootfs"] is True
            and host["Privileged"] is False
            and host["CapDrop"] == ["ALL"]
            and not host.get("CapAdd")
            and host["SecurityOpt"] == ["no-new-privileges"]
            and host["NanoCpus"] == 500000000
            and host["Memory"] == 1073741824
            and host["PidsLimit"] == 128
            and host["RestartPolicy"] == {"Name": "no", "MaximumRetryCount": 0}
            and host["Tmpfs"] == TMPFS,
            "resource_caps",
        )
        require(
            host["NetworkMode"] == "none"
            and not host.get("PortBindings")
            and not host.get("PublishAllPorts")
            and not host.get("Links")
            and not host.get("PidMode")
            and not host.get("UTSMode")
            and host.get("IpcMode") == "private",
            "resource_isolation",
        )
        network = item["NetworkSettings"]
        require(
            set(network.get("Networks", {})) <= {"none"}
            and all(not v for v in (network.get("Ports") or {}).values()),
            "resource_network",
        )
        for endpoint in network.get("Networks", {}).values():
            require(
                not endpoint.get("IPAddress")
                and not endpoint.get("GlobalIPv6Address")
                and not endpoint.get("Gateway"),
                "resource_network",
            )
        bind = []
        for mount in item["Mounts"]:
            require(mount["Type"] != "volume", "resource_anonymous_volume")
            if mount["Type"] == "bind":
                bind.append(mount)
            else:
                require(
                    mount["Type"] == "tmpfs" and mount["Destination"] in TMPFS, "resource_mount"
                )
        require(
            len(bind) == 1
            and bind[0]["Source"] == str(self.archive)
            and bind[0]["Destination"] == "/input.dump"
            and bind[0]["RW"] is False,
            "resource_mount",
        )
        return item

    async def exec(
        self,
        args: list[str],
        stage: str,
        timeout: float,
        *,
        input_bytes: bytes | None = None,
        cap: int = 65536,
        sink: Callable[[bytes], Awaitable[None]] | None = None,
    ) -> bytes:
        with self.window(timeout):
            item = await self.inspect()
            require(item["State"]["Running"] is True, "resource_stopped")
            assert self.resource is not None and self.resource.cid is not None
            prefix = [
                "exec",
                "--user=999:999",
                "--env=PGPASSFILE=" + SOCKET + "/pgpass",
                "--env=LANG=C",
                "--env=LC_ALL=C",
                "--env=TZ=UTC",
            ]
            if input_bytes is not None:
                prefix.append("--interactive")
            return await self.command(
                [*prefix, self.resource.cid, *args],
                stage,
                timeout,
                input_bytes=input_bytes,
                cap=cap,
                sink=sink,
            )

    async def boot(self) -> dict[str, str]:
        with self.window(60):
            await self._start()
            return await self._initialize()

    async def _start(self) -> None:
        item = await self.inspect()
        require(
            item["State"]["Running"] is False
            and self.resource is not None
            and self.resource.state == "CREATED",
            "resource_state",
        )
        value = self.resource
        await self.command(["start", value.cid], "start", 60)
        await owned_thread(self._save, dataclasses.replace(value, state="STARTED"))
        require(
            (await self.exec(["id", "-u"], "uid", 5)).strip() == b"999"
            and (await self.exec(["id", "-g"], "gid", 5)).strip() == b"999",
            "resource_uid",
        )

    def _initial_password(self) -> str:
        return secrets.token_hex(32)

    def _server_args(self) -> list[str]:
        return [
            "postgres",
            "-D",
            DATA,
            "-c",
            "listen_addresses=",
            "-c",
            "unix_socket_directories=" + SOCKET,
            "-c",
            "max_connections=4",
            "-c",
            "shared_buffers=64MB",
            "-c",
            "fsync=on",
            "-c",
            "synchronous_commit=on",
            "-c",
            "log_min_error_statement=panic",
            "-c",
            "logging_collector=off",
        ]

    async def _configure_auth(self) -> None:
        # Shipping TARGET has no TCP listener or host authentication additions.
        pass

    async def _initialize(self) -> dict[str, str]:
        # Passwords are target-only stdin/files0600, never process argv/env/log.
        password = self._initial_password()
        await self.exec(
            ["/bin/sh", "-c", "umask 077; cat > /run/postgresql/initpw"],
            "password",
            5,
            input_bytes=(password + "\n").encode(),
        )
        await self.exec(
            ["/bin/sh", "-c", "umask 077; cat > /run/postgresql/pgpass"],
            "pgpass",
            5,
            input_bytes=("*:*:*:" + self.user + ":" + password + "\n").encode(),
        )
        await self.exec(
            [
                "initdb",
                "--pgdata=" + DATA,
                "--username=" + self.user,
                "--pwfile=" + SOCKET + "/initpw",
                "--encoding=UTF8",
                "--locale=C",
                "--auth-local=scram-sha-256",
                "--auth-host=scram-sha-256",
                "--no-instructions",
            ],
            "initdb",
            60,
        )
        assert self.resource is not None and self.resource.cid is not None
        await self._configure_auth()
        await self.command(
            ["exec", "--detach", "--user=999:999", self.resource.cid, *self._server_args()],
            "postgres",
            30,
        )
        until = time.monotonic() + self.remaining(60)
        while True:
            try:
                await self.exec(
                    [
                        "pg_isready",
                        "--host=" + SOCKET,
                        "--username=" + self.user,
                        "--dbname=postgres",
                    ],
                    "ready",
                    min(5, until - time.monotonic()),
                )
                break
            except ChildFailedError as error:
                require(error.rc in (1, 2) and time.monotonic() < until, "pg_start_failed")
                await asyncio.sleep(min(0.25, until - time.monotonic()))
        await self.exec(
            [
                "createdb",
                "--host=" + SOCKET,
                "--username=" + self.user,
                "--template=template0",
                "--encoding=UTF8",
                "--locale=C",
                self.database,
            ],
            "createdb",
            30,
        )
        tools = {}
        for program in ("postgres", "initdb", "pg_restore", "psql"):
            raw = await self.exec([program, "--version"], "version", 5)
            require(b"16.16" in raw, "pg_tool_version")
            tools[program] = raw.decode("ascii").strip()
        tools["libc"] = (await self.exec(["ldd", "--version"], "libc", 5)).decode("ascii")
        tools["locales"] = (await self.exec(["locale", "-a"], "locale", 5)).decode("ascii")
        require("C" in tools["locales"].splitlines(), "pg_locale")
        return tools

    async def sql(
        self,
        script: bytes,
        sink: Callable[[bytes], Awaitable[None]] | None = None,
        cap: int = 65536,
    ) -> bytes:
        return await self.exec(
            [
                "psql",
                "--no-psqlrc",
                "--quiet",
                "--tuples-only",
                "--no-align",
                "--set=ON_ERROR_STOP=1",
                "--host=" + SOCKET,
                "--username=" + self.user,
                "--dbname=" + self.database,
                "--file=-",
            ],
            "sql",
            5,
            input_bytes=script,
            cap=cap,
            sink=sink,
        )

    async def cleanup(self, *, reviewed: bool = False) -> bool:
        with self.window(60):
            return await self._cleanup(reviewed=reviewed)

    async def _cleanup(self, *, reviewed: bool) -> bool:
        if self.resource is None or self.resource.cid is None:
            return False  # No guessing/discovery of lost create acknowledgements.
        records = list(self.children.iterdir())
        require(bool(records), "resource_child_evidence_missing")
        creation = False
        for path in records:
            child = Child.read(json.loads(private_file(path, 65536), object_pairs_hook=unique))
            require(path.name == child.operation + ".json", "resource_child_binding")
            require(
                (child.rc is not None or reviewed)
                and confirmed_exit(
                    child.pid, child.start, process_identity(child.pid), waited=child.rc is not None
                ),
                "resource_child_unknown",
            )
            if re.fullmatch(r"(?:source_)?create_[0-9a-f]{32}", child.operation):
                require(child.rc == 0, "resource_create_evidence")
                creation = True
        require(creation, "resource_create_evidence")
        await self.daemon()
        cid = self.resource.cid
        raw = await self.command(
            ["container", "ls", "--all", "--no-trunc", "--filter=id=" + cid, "--format={{.ID}}"],
            "exists",
            10,
        )
        ids = raw.decode("ascii").split()
        require(ids in ([], [cid]), "resource_lookup")
        if ids:
            observed = await self.inspect()
            if observed["State"]["Running"]:
                try:
                    await self.command(["stop", "--time=10", cid], "stop", 20)
                except (ChildFailedError, TimeoutError):
                    # The CLI child has actually joined. Its Docker RPC may
                    # have failed/lost ACK; inspect the SAME immutable CID.
                    # An unjoined ChildOutcomeUnknownError is never caught.
                    observed = await self.inspect()
                    if observed["State"]["Running"]:
                        await self.command(["kill", "--signal=KILL", cid], "kill", 10)
            require((await self.inspect())["State"]["Running"] is False, "resource_running")
            await self.command(["rm", cid], "remove", 10)
            await self.daemon()
            require(
                not (
                    await self.command(
                        [
                            "container",
                            "ls",
                            "--all",
                            "--no-trunc",
                            "--filter=id=" + cid,
                            "--format={{.ID}}",
                        ],
                        "removed",
                        10,
                    )
                ).strip(),
                "resource_retained",
            )
        await owned_thread(self._save, dataclasses.replace(self.resource, state="REMOVED"))
        return True
