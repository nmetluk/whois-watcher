"""CI-only Redis7 fixture on the SOURCE's one exact owned bridge.

Uses the same existing redis:7-alpine fixture family as0114, resolves once and
records the actual immutable ID. Never imported by shipping restore operations.
"""

from __future__ import annotations

import dataclasses
import json
import re
import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from scripts.release_lib.contracts import Record, canonical, digest, hash_value, require, unique
from scripts.release_lib.state import Child, atomic, process_identity
from src.services.restore_control import private_file
from src.services.restore_io import owned_thread
from src.services.restore_process import confirmed_exit

if TYPE_CHECKING:
    from scripts.release_lib.drill_fixture import SourceFixture

TMPFS = {"/data": "rw,nosuid,nodev,noexec,size=16777216,uid=999,gid=999,mode=0700"}
COMMAND = [
    "--bind",
    "0.0.0.0",
    "--protected-mode",
    "no",
    "--port",
    "6379",
    "--save",
    "",
    "--appendonly",
    "no",
    "--maxmemory",
    "33554432",
    "--maxmemory-policy",
    "noeviction",
    "--dir",
    "/data",
    "--loglevel",
    "warning",
]


@dataclass(frozen=True)
class RedisResource(Record):
    format: Literal[1]
    owner: str
    nonce: str
    name: str
    daemon: str
    network: str
    image: str
    configuration: str
    cid: str | None
    state: Literal["PLANNED", "CREATED", "STARTED", "REMOVED"]

    def validate(self) -> None:
        require(
            bool(re.fullmatch(r"[0-9a-f]{32}", self.owner))
            and bool(re.fullmatch(r"[0-9a-f]{32}", self.nonce)),
            "redis_fixture_identity",
        )
        require(
            self.name == "ww-restore-ci-redis-" + self.owner + "-" + self.nonce,
            "redis_fixture_name",
        )
        for value in (self.daemon, self.image, self.configuration):
            hash_value(value)
        require(bool(re.fullmatch(r"[0-9a-f]{64}", self.network)), "redis_fixture_network")
        require(
            self.cid is None or bool(re.fullmatch(r"[0-9a-f]{64}", self.cid)), "redis_fixture_cid"
        )
        require((self.state == "PLANNED") == (self.cid is None), "redis_fixture_state")


class RedisFixture:
    def __init__(self, source: SourceFixture) -> None:
        self.source = source
        self.path = source.root / "redis.json"
        self.value: RedisResource | None = None
        self.port: int | None = None

    def save(self, value: RedisResource) -> None:
        value.validate()
        require(value.owner == self.source.run, "redis_fixture_owner")
        atomic(self.path, value.data())
        self.value = value
        self.source.redis_cid = value.cid if value.state != "REMOVED" else None

    def load(self) -> None:
        value = RedisResource.read(
            json.loads(private_file(self.path, 65536), object_pairs_hook=unique)
        )
        require(
            value.owner == self.source.run
            and self.source.network is not None
            and value.network == self.source.network.id,
            "redis_fixture_owner",
        )
        self.value = value
        self.source.redis_cid = value.cid if value.state != "REMOVED" else None

    async def create(self) -> None:
        source = self.source
        with source.window(120):
            require(
                not self.path.exists()
                and not self.path.is_symlink()
                and source.network is not None
                and source.network.id is not None,
                "redis_fixture_exists",
            )
            await source.inspect_network()
            await source.command(
                ["pull", "--platform=linux/amd64", "redis:7-alpine"],
                "redis_image_pull",
                120,
                cap=262144,
            )
            rows = json.loads(
                await source.command(["image", "inspect", "redis:7-alpine"], "redis_image", 5),
                object_pairs_hook=unique,
            )
            require(isinstance(rows, list) and len(rows) == 1, "redis_fixture_image")
            image = rows[0]
            require(
                image["Os"] == "linux" and image["Architecture"] == "amd64",
                "redis_fixture_platform",
            )
            hash_value(image["Id"])
            daemon = await source.daemon()
            nonce = uuid.uuid4().hex
            value = RedisResource(
                1,
                source.run,
                nonce,
                "ww-restore-ci-redis-" + source.run + "-" + nonce,
                daemon,
                source.network.id,
                image["Id"],
                digest(
                    canonical(
                        {
                            "command": COMMAND,
                            "tmpfs": TMPFS,
                            "image": image["Id"],
                            "network": source.network.id,
                        }
                    )
                ),
                None,
                "PLANNED",
            )
            await owned_thread(self.save, value)
        with source.window(30):
            args = [
                "create",
                "--name=" + value.name,
                "--platform=linux/amd64",
                "--pull=never",
                "--user=999:999",
                "--read-only",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges",
                "--network=" + value.network,
                "--restart=no",
                "--cpus=0.10",
                "--memory=67108864",
                "--pids-limit=128",
                "--publish=127.0.0.1::6379",
                "--label=ww.restore.run=" + source.run,
                "--label=ww.restore.nonce=" + nonce,
                "--label=ww.restore.kind=ci-redis",
                "--tmpfs=/data:" + TMPFS["/data"],
                "--entrypoint=/usr/local/bin/redis-server",
                value.image,
                *COMMAND,
            ]
            cid = (await source.command(args, "redis_create", 30)).decode("ascii").strip()
            require(bool(re.fullmatch(r"[0-9a-f]{64}", cid)), "redis_fixture_create_unknown")
            await owned_thread(self.save, dataclasses.replace(value, cid=cid, state="CREATED"))
            await self.inspect()

    async def inspect(self) -> dict:
        value, source = self.value, self.source
        require(
            value is not None and value.cid is not None and value.owner == source.run,
            "redis_fixture_unknown",
        )
        rows = json.loads(
            await source.command(["container", "inspect", value.cid], "redis_inspect", 5),
            object_pairs_hook=unique,
        )
        require(isinstance(rows, list) and len(rows) == 1, "redis_fixture_metadata")
        item = rows[0]
        config, host = item["Config"], item["HostConfig"]
        require(
            item["Id"] == value.cid
            and item["Name"] == "/" + value.name
            and item["Image"] == config["Image"] == value.image
            and config["User"] == "999:999"
            and config["Entrypoint"] == ["/usr/local/bin/redis-server"]
            and config["Cmd"] == COMMAND
            and config["Labels"]
            == {
                "ww.restore.run": source.run,
                "ww.restore.nonce": value.nonce,
                "ww.restore.kind": "ci-redis",
            },
            "redis_fixture_identity",
        )
        require(
            host["NanoCpus"] == 100000000
            and host["Memory"] == 67108864
            and host["PidsLimit"] == 128
            and host["ReadonlyRootfs"] is True
            and host["Privileged"] is False
            and host["CapDrop"] == ["ALL"]
            and not host["CapAdd"]
            and host["SecurityOpt"] == ["no-new-privileges"]
            and host["Tmpfs"] == TMPFS
            and host["NetworkMode"] == value.network
            and host["IpcMode"] == "private"
            and not host["Binds"]
            and not host["PublishAllPorts"]
            and not host["PidMode"]
            and not host["UTSMode"]
            and not host["Links"]
            and host["RestartPolicy"] == {"Name": "no", "MaximumRetryCount": 0},
            "redis_fixture_caps",
        )
        require(
            all(m["Type"] == "tmpfs" and m["Destination"] == "/data" for m in item["Mounts"]),
            "redis_fixture_mount",
        )
        bindings = host["PortBindings"]
        require(
            set(bindings) == {"6379/tcp"}
            and len(bindings["6379/tcp"]) == 1
            and bindings["6379/tcp"][0]["HostIp"] == "127.0.0.1",
            "redis_fixture_ports",
        )
        networks = item["NetworkSettings"]["Networks"]
        require(
            set(networks) == {source.network.name}
            and networks[source.network.name]["NetworkID"] in (value.network, "")
            and (
                networks[source.network.name]["NetworkID"] == value.network
                or item["State"]["Running"] is False
            ),
            "redis_fixture_networks",
        )
        if item["State"]["Running"]:
            published = item["NetworkSettings"]["Ports"]
            require(
                set(published) == {"6379/tcp"}
                and len(published["6379/tcp"]) == 1
                and published["6379/tcp"][0]["HostIp"] == "127.0.0.1",
                "redis_fixture_binding",
            )
            self.port = int(published["6379/tcp"][0]["HostPort"])
            require(0 < self.port <= 65535, "redis_fixture_port")
        await source.inspect_network()
        return item

    async def boot(self) -> None:
        source, value = self.source, self.value
        require(value is not None and value.state == "CREATED", "redis_fixture_state")
        with source.window(60):
            await self.inspect()
            await source.command(["start", value.cid], "redis_start", 30)
            await owned_thread(self.save, dataclasses.replace(value, state="STARTED"))
            await self.inspect()
            version = await source.command(
                ["exec", "--user=999:999", value.cid, "redis-server", "--version"],
                "redis_version",
                5,
            )
            require(version.startswith(b"Redis server v=7."), "redis_fixture_version")
            raw = await source.command(
                [
                    "exec",
                    "--user=999:999",
                    value.cid,
                    "redis-cli",
                    "--raw",
                    "CONFIG",
                    "GET",
                    "maxmemory",
                    "save",
                    "appendonly",
                ],
                "redis_config",
                5,
            )
            rows = raw.decode("ascii").splitlines()
            require(
                len(rows) == 6
                and dict(zip(rows[::2], rows[1::2], strict=True))
                == {"maxmemory": "33554432", "save": "", "appendonly": "no"},
                "redis_fixture_persistence",
            )

    async def cleanup(self, *, reviewed: bool) -> bool:
        source, value = self.source, self.value
        if value is None or value.cid is None:
            return False
        with source.window(60):
            creation = False
            for path in source.children.iterdir():
                child = Child.read(json.loads(private_file(path, 65536), object_pairs_hook=unique))
                require(
                    path.name == child.operation + ".json"
                    and (child.rc is not None or reviewed)
                    and confirmed_exit(
                        child.pid,
                        child.start,
                        process_identity(child.pid),
                        waited=child.rc is not None,
                    ),
                    "redis_fixture_child_unknown",
                )
                if re.fullmatch(r"redis_create_[0-9a-f]{32}", child.operation):
                    require(child.rc == 0, "redis_fixture_create_evidence")
                    creation = True
            require(creation and await source.daemon() == value.daemon, "redis_fixture_daemon")
            raw = await source.command(
                [
                    "container",
                    "ls",
                    "--all",
                    "--no-trunc",
                    "--filter=id=" + value.cid,
                    "--format={{.ID}}",
                ],
                "redis_exists",
                5,
            )
            present = raw.decode("ascii").split()
            require(present in ([], [value.cid]), "redis_fixture_lookup")
            if present:
                observed = await self.inspect()
                if observed["State"]["Running"]:
                    await source.command(["stop", "--time=10", value.cid], "redis_stop", 20)
                require(
                    (await self.inspect())["State"]["Running"] is False, "redis_fixture_running"
                )
                await source.command(["rm", value.cid], "redis_remove", 10)
                remaining = await source.command(
                    [
                        "container",
                        "ls",
                        "--all",
                        "--no-trunc",
                        "--filter=id=" + value.cid,
                        "--format={{.ID}}",
                    ],
                    "redis_removed",
                    5,
                )
                require(not remaining.strip(), "redis_fixture_retained")
            await owned_thread(self.save, dataclasses.replace(value, state="REMOVED"))
            return True
