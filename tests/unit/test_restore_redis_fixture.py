"""Exact owned Redis metadata: unknown identities never reach removal."""

from __future__ import annotations

import copy
import json
import os
import time
from unittest.mock import patch

import pytest

from scripts.release_lib.drill_fixture import FixtureNetwork, SourceFixture
from scripts.release_lib.drill_redis_fixture import COMMAND, TMPFS, RedisFixture, RedisResource
from scripts.release_lib.state import Child, atomic

HASH = "sha256:" + "a" * 64
CID = "b" * 64
NETWORK = "c" * 64


@pytest.fixture
def fixture(tmp_path):
    source = SourceFixture(tmp_path / "source", "1" * 32, time.monotonic() + 60)
    source.network = FixtureNetwork(
        1,
        source.run,
        "2" * 32,
        "ww-restore-ci-" + source.run + "-" + "2" * 32,
        HASH,
        NETWORK,
        "CREATED",
    )
    value = RedisResource(
        1,
        source.run,
        "3" * 32,
        "ww-restore-ci-redis-" + source.run + "-" + "3" * 32,
        HASH,
        NETWORK,
        HASH,
        HASH,
        CID,
        "STARTED",
    )
    redis = RedisFixture(source)
    redis.save(value)
    item = {
        "Id": CID,
        "Name": "/" + value.name,
        "Image": HASH,
        "Config": {
            "Image": HASH,
            "User": "999:999",
            "Entrypoint": ["/usr/local/bin/redis-server"],
            "Cmd": COMMAND,
            "Labels": {
                "ww.restore.run": source.run,
                "ww.restore.nonce": value.nonce,
                "ww.restore.kind": "ci-redis",
            },
        },
        "HostConfig": {
            "NanoCpus": 100000000,
            "Memory": 67108864,
            "PidsLimit": 128,
            "ReadonlyRootfs": True,
            "Privileged": False,
            "CapDrop": ["ALL"],
            "CapAdd": [],
            "SecurityOpt": ["no-new-privileges"],
            "Tmpfs": TMPFS,
            "NetworkMode": NETWORK,
            "IpcMode": "private",
            "Binds": [],
            "PublishAllPorts": False,
            "PidMode": "",
            "UTSMode": "",
            "Links": [],
            "RestartPolicy": {"Name": "no", "MaximumRetryCount": 0},
            "PortBindings": {"6379/tcp": [{"HostIp": "127.0.0.1", "HostPort": ""}]},
        },
        "Mounts": [{"Type": "tmpfs", "Destination": "/data"}],
        "NetworkSettings": {
            "Networks": {source.network.name: {"NetworkID": NETWORK}},
            "Ports": {"6379/tcp": [{"HostIp": "127.0.0.1", "HostPort": "12345"}]},
        },
        "State": {"Running": True},
    }
    return redis, item


async def test_exact_metadata_records_port_and_only_own_network(fixture):
    redis, item = fixture
    with (
        patch.object(
            redis.source, "command", autospec=True, return_value=json.dumps([item]).encode()
        ),
        patch.object(redis.source, "inspect_network", autospec=True) as network,
    ):
        assert await redis.inspect() == item
    assert redis.port == 12345 and redis.source.redis_cid == CID
    network.assert_awaited_once_with()


@pytest.mark.parametrize("mutation", ["id", "image", "cpu", "port", "network", "mount", "foreign"])
async def test_swapped_or_unsafe_metadata_never_reaches_network_or_removal(fixture, mutation):
    redis, original = fixture
    item = copy.deepcopy(original)
    if mutation == "id":
        item["Id"] = "d" * 64
    elif mutation == "image":
        item["Image"] = "sha256:" + "d" * 64
    elif mutation == "cpu":
        item["HostConfig"]["NanoCpus"] = 400000000
    elif mutation == "port":
        item["NetworkSettings"]["Ports"]["6379/tcp"][0]["HostIp"] = "0.0.0.0"
    elif mutation == "network":
        item["NetworkSettings"]["Networks"]["unknown"] = {"NetworkID": "d" * 64}
    elif mutation == "mount":
        item["Mounts"].append({"Type": "bind", "Destination": "/data"})
    else:
        item["Config"]["Labels"]["ww.restore.run"] = "f" * 32
    with (
        patch.object(
            redis.source, "command", autospec=True, return_value=json.dumps([item]).encode()
        ) as command,
        patch.object(redis.source, "inspect_network", autospec=True) as network,
        pytest.raises(ValueError, match="redis_fixture_"),
    ):
        await redis.inspect()
    network.assert_not_awaited()
    assert all(call.args[0][:2] == ["container", "inspect"] for call in command.await_args_list)


async def test_missing_create_receipt_retains_exact_resource_without_any_docker_call(fixture):
    redis, _ = fixture
    with (
        patch.object(redis.source, "command", autospec=True) as command,
        patch.object(redis.source, "daemon", autospec=True) as daemon,
        pytest.raises(ValueError, match="redis_fixture_daemon"),
    ):
        await redis.cleanup(reviewed=False)
    command.assert_not_awaited()
    daemon.assert_not_awaited()
    assert redis.path.exists()


@pytest.mark.parametrize("foreign", [False, True])
async def test_cleanup_exact_known_id_positive_and_foreign_control(fixture, foreign):
    redis, item = fixture
    child = Child("redis_create_" + "4" * 32, os.getpid(), "fixture:1", None, 0)
    atomic(redis.source.children / (child.operation + ".json"), child.data())
    item["State"]["Running"] = False
    if foreign:
        item["Id"] = "d" * 64
    calls = []

    async def command(args, stage, timeout, **kwargs):
        calls.append(args)
        if args[:2] == ["container", "ls"]:
            return b"" if any(call[0] == "rm" for call in calls) else (CID + "\n").encode()
        if args[:2] == ["container", "inspect"]:
            return json.dumps([item]).encode()
        assert args == ["rm", CID]
        return b""

    with (
        patch.object(redis.source, "command", autospec=True, side_effect=command),
        patch.object(redis.source, "daemon", autospec=True, return_value=HASH),
        patch.object(redis.source, "inspect_network", autospec=True),
    ):
        if foreign:
            with pytest.raises(ValueError, match="redis_fixture_identity"):
                await redis.cleanup(reviewed=False)
        else:
            assert await redis.cleanup(reviewed=False)
            assert redis.value.state == "REMOVED" and redis.source.redis_cid is None
    assert (["rm", CID] in calls) is not foreign
    assert not any("--force" in call or "prune" in call for call in calls)
