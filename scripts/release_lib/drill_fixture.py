"""CI-only fresh synthetic SOURCE. Never imported by the shipping agent.

The target's closed network-none allocation is not parameterized by this fixture.
Only its non-root PostgreSQL bootstrap and owned child transport are reused.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import re
import secrets
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from scripts.release_lib.contracts import Record, canonical, digest, require, unique
from scripts.release_lib.drill_image import PG_ID
from scripts.release_lib.drill_postgres import DATA, SOCKET, OwnedPostgres, Resource
from scripts.release_lib.state import atomic
from src.services.restore_io import owned_thread

SOURCE_TMPFS = {
    DATA: "rw,nosuid,nodev,noexec,size=268435456,uid=999,gid=999,mode=0700",
    SOCKET: "rw,nosuid,nodev,noexec,size=8388608,uid=999,gid=999,mode=0700",
    "/tmp": "rw,nosuid,nodev,noexec,size=16777216,uid=999,gid=999,mode=0700",
}


@dataclass(frozen=True)
class FixtureNetwork(Record):
    format: Literal[1]
    owner: str
    nonce: str
    name: str
    daemon: str
    id: str | None
    state: Literal["PLANNED", "CREATED", "REMOVED"]

    def validate(self) -> None:
        require(
            bool(re.fullmatch(r"[0-9a-f]{32}", self.owner))
            and bool(re.fullmatch(r"[0-9a-f]{32}", self.nonce))
            and self.name == "ww-restore-ci-" + self.owner + "-" + self.nonce,
            "fixture_network_identity",
        )
        require(
            self.id is None or bool(re.fullmatch(r"[0-9a-f]{64}", self.id)), "fixture_network_id"
        )
        require((self.state == "PLANNED") == (self.id is None), "fixture_network_state")


def role_run(job: str, role: Literal["source", "target"]) -> str:
    require(
        bool(re.fullmatch(r"[0-9a-f]{32}", job)) and role in ("source", "target"),
        "fixture_job_identity",
    )
    return hashlib.sha256(("ww-restore-ci/" + job + "/" + role).encode("ascii")).hexdigest()[:32]


def case_job(job: str, case: Literal["empty", "populated"]) -> str:
    require(
        bool(re.fullmatch(r"[0-9a-f]{32}", job)) and case in ("empty", "populated"), "fixture_case"
    )
    return hashlib.sha256(("ww-restore-case/" + job + "/" + case).encode("ascii")).hexdigest()[:32]


class SourceFixture(OwnedPostgres):
    """One fixed source role with its own immutable allocation/inspection checks."""

    def __init__(self, root: Path, run: str, deadline: float, *, existing: bool = False) -> None:
        super().__init__(root, run, deadline, existing=existing)
        self.network: FixtureNetwork | None = None
        self.network_record = root / "network.json"
        self.port: int | None = None
        self.redis_cid: str | None = None
        self.password = secrets.token_hex(32)  # Synthetic only; never print DSN/password.

    def _initial_password(self) -> str:
        return self.password

    def _server_args(self) -> list[str]:
        args = super()._server_args()
        require(args.count("listen_addresses=") == 1, "fixture_server_contract")
        return ["listen_addresses=*" if a == "listen_addresses=" else a for a in args]

    async def _configure_auth(self) -> None:
        # Host loopback publishing reaches PG through this exact owned bridge.
        # samenet admits only directly connected interfaces; the fixture has
        # exactly one inspected bridge and a single synthetic database/user.
        await self.inspect_network()
        await self.exec(
            ["/bin/sh", "-c", "cat >> /var/lib/postgresql/data/pg_hba.conf"],
            "source_auth",
            5,
            input_bytes=(
                "host " + self.database + " " + self.user + " samenet scram-sha-256\n"
            ).encode("ascii"),
        )

    def _save_network(self, value: FixtureNetwork) -> None:
        value.validate()
        atomic(self.network_record, value.data())
        self.network = value

    async def create(self) -> None:
        # The same bounded readback is done for SOURCE and TARGET independently.
        with self.window(30):
            await self._attest_image()
            require(not self.network_record.exists() and self.resource is None, "fixture_exists")
            daemon = await self.daemon()
            nonce = uuid.uuid4().hex
            network = FixtureNetwork(
                1,
                self.run,
                nonce,
                "ww-restore-ci-" + self.run + "-" + nonce,
                daemon,
                None,
                "PLANNED",
            )
            await owned_thread(self._save_network, network)
            raw = await self.command(
                [
                    "network",
                    "create",
                    "--driver=bridge",
                    "--label=ww.restore.owner=" + self.run,
                    "--label=ww.restore.nonce=" + nonce,
                    "--label=ww.restore.kind=ci-source",
                    network.name,
                ],
                "network_create",
                30,
            )
            identity = raw.decode("ascii").strip()
            require(bool(re.fullmatch(r"[0-9a-f]{64}", identity)), "fixture_network_unknown")
            await owned_thread(
                self._save_network, dataclasses.replace(network, id=identity, state="CREATED")
            )
            await self.inspect_network()
            nonce = uuid.uuid4().hex
            value = Resource(
                1,
                self.run,
                nonce,
                "ww-restore-" + self.run + "-" + nonce,
                daemon,
                PG_ID,
                digest(
                    canonical({"role": "ci-source", "network": identity, "tmpfs": SOURCE_TMPFS})
                ),
                None,
                "PLANNED",
            )
            await owned_thread(self._save, value)
            args = [
                "create",
                "--name=" + value.name,
                "--platform=linux/amd64",
                "--pull=never",
                "--user=999:999",
                "--read-only",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges",
                "--network=" + identity,
                "--restart=no",
                "--cpus=0.50",
                "--memory=536870912",
                "--pids-limit=128",
                "--publish=127.0.0.1::5432",
                "--label=ww.restore.run=" + self.run,
                "--label=ww.restore.nonce=" + value.nonce,
                "--label=ww.restore.kind=ci-source",
            ]
            for path, options in SOURCE_TMPFS.items():
                args.append("--tmpfs=" + path + ":" + options)
            args.extend(["--entrypoint=/usr/bin/sleep", PG_ID, "infinity"])
            raw = await self.command(args, "source_create", 30)
            cid = raw.decode("ascii").strip()
            require(bool(re.fullmatch(r"[0-9a-f]{64}", cid)), "fixture_source_unknown")
            await owned_thread(self._save, dataclasses.replace(value, cid=cid, state="CREATED"))
            await self.inspect()

    async def inspect_network(self, *, empty: bool = False) -> dict:
        value = self.network
        require(value is not None and value.id is not None, "fixture_network_unknown")
        require(await self.daemon() == value.daemon, "fixture_daemon_changed")
        raw = await self.command(["network", "inspect", value.id], "network_inspect", 5)
        rows = json.loads(raw, object_pairs_hook=unique)
        require(isinstance(rows, list) and len(rows) == 1, "fixture_network_metadata")
        row = rows[0]
        require(
            row["Id"] == value.id
            and row["Name"] == value.name
            and row["Driver"] == "bridge"
            and row["Internal"] is False
            and row["Scope"] == "local"
            and row["Labels"]
            == {
                "ww.restore.owner": self.run,
                "ww.restore.nonce": value.nonce,
                "ww.restore.kind": "ci-source",
            },
            "fixture_network_changed",
        )
        members = row["Containers"]
        allowed = {self.resource.cid} if self.resource is not None and self.resource.cid else set()
        if self.redis_cid is not None:
            allowed.add(self.redis_cid)
        require(isinstance(members, dict) and set(members) <= allowed, "fixture_foreign_member")
        require(not empty or not members, "fixture_network_not_empty")
        return row

    async def inspect(self) -> dict:
        value = self.resource
        require(value is not None and value.cid is not None, "fixture_source_unknown")
        await self.inspect_network()
        raw = await self.command(["container", "inspect", value.cid], "source_inspect", 5)
        rows = json.loads(raw, object_pairs_hook=unique)
        require(isinstance(rows, list) and len(rows) == 1, "fixture_source_metadata")
        item = rows[0]
        config, host = item["Config"], item["HostConfig"]
        require(
            item["Id"] == value.cid
            and item["Name"] == "/" + value.name
            and item["Image"] == config["Image"] == PG_ID
            and config["User"] == "999:999"
            and config["Entrypoint"] == ["/usr/bin/sleep"]
            and config["Cmd"] == ["infinity"]
            and config["Env"] == self.expected_environment
            and not config.get("Healthcheck")
            and config["Labels"]
            == {
                "ww.restore.run": self.run,
                "ww.restore.nonce": value.nonce,
                "ww.restore.kind": "ci-source",
            },
            "fixture_source_identity",
        )
        require(
            host["NanoCpus"] == 500000000
            and host["Memory"] == 536870912
            and host["PidsLimit"] == 128
            and host["RestartPolicy"] == {"Name": "no", "MaximumRetryCount": 0}
            and host["ReadonlyRootfs"] is True
            and host["Privileged"] is False
            and host["CapDrop"] == ["ALL"]
            and not host["CapAdd"]
            and host["SecurityOpt"] == ["no-new-privileges"]
            and host["Tmpfs"] == SOURCE_TMPFS
            and host["NetworkMode"] == self.network.id
            and not host["Binds"]
            and not host["PublishAllPorts"]
            and not host["Links"]
            and not host["PidMode"]
            and not host["UTSMode"]
            and host["IpcMode"] == "private",
            "fixture_source_caps",
        )
        require(config["Volumes"] == {DATA: {}}, "fixture_source_volume")
        require(
            all(m["Type"] == "tmpfs" and m["Destination"] in SOURCE_TMPFS for m in item["Mounts"]),
            "fixture_source_mount",
        )
        bindings = host["PortBindings"]
        require(
            set(bindings) == {"5432/tcp"}
            and len(bindings["5432/tcp"]) == 1
            and bindings["5432/tcp"][0]["HostIp"] == "127.0.0.1",
            "fixture_source_ports",
        )
        networks = item["NetworkSettings"]["Networks"]
        require(
            set(networks) == {self.network.name}
            and (
                networks[self.network.name]["NetworkID"] == self.network.id
                or (
                    item["State"]["Running"] is False
                    and not networks[self.network.name]["NetworkID"]
                )
            ),
            "fixture_source_networks",
        )
        if item["State"]["Running"]:
            published = item["NetworkSettings"]["Ports"]
            require(
                set(published) == {"5432/tcp"}
                and len(published["5432/tcp"]) == 1
                and published["5432/tcp"][0]["HostIp"] == "127.0.0.1",
                "fixture_source_binding",
            )
            port = int(published["5432/tcp"][0]["HostPort"])
            require(
                1 <= port <= 65535 and (self.port is None or self.port == port),
                "fixture_source_port",
            )
            self.port = port
        return item

    async def cleanup(self, *, reviewed: bool = False) -> bool:
        with self.window(60):
            redis_record = self.root / "redis.json"
            if redis_record.exists() or redis_record.is_symlink():
                from scripts.release_lib.drill_redis_fixture import RedisFixture

                redis = RedisFixture(self)
                await owned_thread(redis.load)
                if not await redis.cleanup(reviewed=reviewed):
                    return False
            complete = await super().cleanup(reviewed=reviewed)
            if not complete:
                return False  # Lost create acknowledgement retains its known network too.
            if self.network is None or self.network.id is None:
                return False
            value = self.network
            require(await self.daemon() == value.daemon, "fixture_daemon_changed")
            present = await self.command(
                ["network", "ls", "--no-trunc", "--filter=id=" + value.id, "--format={{.ID}}"],
                "network_exists",
                5,
            )
            require(present.decode("ascii").split() in ([], [value.id]), "fixture_network_lookup")
            if not present.strip():
                await owned_thread(self._save_network, dataclasses.replace(value, state="REMOVED"))
                return complete
            await self.inspect_network(empty=True)
            await self.command(["network", "rm", value.id], "network_remove", 10)
            raw = await self.command(
                ["network", "ls", "--no-trunc", "--filter=id=" + value.id, "--format={{.ID}}"],
                "network_removed",
                5,
            )
            require(not raw.strip(), "fixture_network_retained")
            await owned_thread(self._save_network, dataclasses.replace(value, state="REMOVED"))
            return complete
