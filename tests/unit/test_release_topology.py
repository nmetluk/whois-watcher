"""Closed exact network evidence and fail-closed synthetic ingress topology."""

import copy
import dataclasses
import json
import subprocess
from unittest.mock import create_autospec

import pytest

from scripts.release_lib import sandbox_registry as registry
from scripts.release_lib.contracts import ReleaseError, load_json
from scripts.release_lib.owned import OwnedSandbox, topology

OWNER = "a" * 32
PROJECT = "ww-release-" + OWNER + "-sandbox"
RUN = subprocess.run


def pair():
    return tuple(
        dataclasses.replace(n, identity=str(i + 1) * 64)
        for i, n in enumerate(registry.network_intents(OWNER))
    )


def observations(records):
    return [
        {
            "Id": n.identity,
            "Name": n.name,
            "Driver": n.driver,
            "Internal": n.internal,
            "Labels": {
                "ww.release.sandbox": OWNER,
                "com.docker.compose.project": PROJECT,
                "com.docker.compose.network": n.kind,
            },
            "Containers": {},
        }
        for n in records
    ]


def state(tmp_path):
    root = tmp_path / "owned"
    root.mkdir(mode=0o700)
    record = registry.Allocation(1, OWNER, str(root), (), (), (), pair(), None)
    registry.save(root, record)
    return root, record, observations(record.networks)


def daemon(monkeypatch, networks, *, absent=()):
    def reply(args, **kwargs):
        if args[:3] == ["docker", "network", "inspect"]:
            if args[3] in absent:
                return subprocess.CompletedProcess(args, 1, b"", b"network not found")
            item = next(n for n in networks if n["Id"] == args[3])
            return subprocess.CompletedProcess(args, 0, json.dumps([item]).encode(), b"")
        return subprocess.CompletedProcess(args, 0, b"", b"")

    run = create_autospec(RUN, side_effect=reply)
    monkeypatch.setattr(registry.subprocess, "run", run)
    return run


def removed(run):
    return [
        c.args[0][3] for c in run.call_args_list if c.args[0][:3] == ["docker", "network", "rm"]
    ]


def test_exact_pair_cleanup_and_absence_never_lookup_reused_name(tmp_path, monkeypatch):
    root, record, networks = state(tmp_path)
    run = daemon(monkeypatch, networks)
    registry.reconcile(root, OWNER)
    assert removed(run) == [n.identity for n in record.networks]
    run = daemon(monkeypatch, networks, absent=(record.networks[0].identity,))
    registry.reconcile(root, OWNER)
    assert removed(run) == [record.networks[1].identity]
    assert all(c.args[0][:3] != ["docker", "network", "ls"] for c in run.call_args_list)
    assert not any(n.name in c.args[0] for n in record.networks for c in run.call_args_list)


@pytest.mark.parametrize(
    "field,value",
    [
        ("Name", "reused-foreign"),
        ("Driver", "macvlan"),
        ("Internal", True),
        ("Containers", {"f" * 64: {"Name": "foreign"}}),
        ("com.docker.compose.project", "foreign"),
        ("ww.release.sandbox", "b" * 32),
        ("com.docker.compose.network", "owned"),
    ],
)
def test_pair_validated_before_any_network_rm(tmp_path, monkeypatch, field, value):
    root, _, networks = state(tmp_path)
    # Valid positive first; the negative differs by exactly this field.
    run = daemon(monkeypatch, networks)
    registry.reconcile(root, OWNER)
    assert len(removed(run)) == 2
    target = networks[1]["Labels"] if "." in field else networks[1]
    target[field] = value
    run.reset_mock()
    with pytest.raises(ReleaseError, match="sandbox_network_ownership"):
        registry.reconcile(root, OWNER)
    assert removed(run) == []


def test_swapped_ids_unknown_partial_and_legacy_never_guess(tmp_path, monkeypatch):
    root, record, networks = state(tmp_path)
    run = daemon(monkeypatch, networks)
    swapped = tuple(
        dataclasses.replace(n, identity=record.networks[1 - i].identity)
        for i, n in enumerate(record.networks)
    )
    registry.save(root, dataclasses.replace(record, networks=swapped))
    with pytest.raises(ReleaseError, match="sandbox_network_ownership"):
        registry.reconcile(root, OWNER)
    assert removed(run) == []
    partial = (record.networks[0], dataclasses.replace(record.networks[1], identity=None))
    registry.save(root, dataclasses.replace(record, networks=partial))
    run.reset_mock()
    with pytest.raises(ReleaseError, match="sandbox_network_unknown"):
        registry.reconcile(root, OWNER)
    assert removed(run) == [record.networks[0].identity]
    assert not any(c.args[0][:3] == ["docker", "network", "ls"] for c in run.call_args_list)
    legacy = record.data()
    del legacy["networks"]
    (root / "allocation.json").write_text(json.dumps(legacy))
    run.reset_mock()
    with pytest.raises(ReleaseError):
        registry.reconcile(root, OWNER)
    run.assert_not_called()


@pytest.mark.parametrize("failure", ["lost_ack", "record_failure", "cancel"])
def test_creation_intent_before_command_no_attach_after_ambiguous_result(
    tmp_path, monkeypatch, failure
):
    sandbox = object.__new__(OwnedSandbox)
    sandbox.owner, sandbox.project, sandbox.root = OWNER, PROJECT, tmp_path
    sandbox.images, sandbox.loaded, sandbox.run_ids = {}, {}, set()
    sandbox.nginx_id = None
    sandbox.networks = registry.network_intents(OWNER)
    calls = []
    real_save = sandbox._save

    def persist():
        if failure == "record_failure" and sandbox.networks[0].identity is not None:
            raise OSError("synthetic disk failure")
        real_save()

    def command(args, timeout=120):
        persisted = registry.Allocation.read(load_json(tmp_path / "allocation.json"))
        assert persisted.networks[0].identity is None
        calls.append(args)
        if args[:3] == ["docker", "network", "create"]:
            if failure == "lost_ack":
                raise TimeoutError("synthetic lost reply")
            if failure == "cancel":
                raise KeyboardInterrupt()
            return b"1" * 64
        return json.dumps([observations(pair())[0]]).encode()

    monkeypatch.setattr(sandbox, "_save", create_autospec(real_save, side_effect=persist))
    monkeypatch.setattr(sandbox, "command", create_autospec(sandbox.command, side_effect=command))
    with pytest.raises((TimeoutError, OSError, KeyboardInterrupt)):
        sandbox.create_networks()
    assert all(
        c[:3] in (["docker", "network", "create"], ["docker", "network", "inspect"]) for c in calls
    )
    assert len([c for c in calls if c[:3] == ["docker", "network", "create"]]) == 1
    # Disk still has no confirmed first ID: no name-based adoption or next start.
    persisted = registry.Allocation.read(load_json(tmp_path / "allocation.json"))
    assert persisted.networks[0].identity is None
    sandbox.networks = persisted.networks
    with pytest.raises(ReleaseError, match="sandbox_network_unconfirmed"):
        sandbox.network_config()


def test_successful_creation_confirms_both_ids_before_configuration(tmp_path, monkeypatch):
    sandbox = object.__new__(OwnedSandbox)
    sandbox.owner, sandbox.project, sandbox.root = OWNER, PROJECT, tmp_path
    sandbox.images, sandbox.loaded, sandbox.run_ids = {}, {}, set()
    sandbox.nginx_id = None
    sandbox.networks = registry.network_intents(OWNER)
    creates = []

    def reply(args, timeout=120):
        persisted = registry.Allocation.read(load_json(tmp_path / "allocation.json"))
        if args[:3] == ["docker", "network", "create"]:
            index = len(creates)
            assert all(n.identity is not None for n in persisted.networks[:index])
            assert persisted.networks[index].identity is None
            creates.append(args)
            return pair()[index].identity.encode()
        return json.dumps([n for n in observations(pair()) if n["Id"] == args[3]]).encode()

    monkeypatch.setattr(sandbox, "command", create_autospec(sandbox.command, side_effect=reply))
    sandbox.create_networks()
    persisted = registry.Allocation.read(load_json(tmp_path / "allocation.json"))
    assert persisted.networks == pair()
    assert sandbox.network_config() == {
        n.kind: {"external": True, "name": n.identity} for n in pair()
    }
    assert "--internal" in creates[0] and "--internal" not in creates[1]


def test_private_umask_does_not_hide_only_owned_fixture_bind_roots(tmp_path):
    import os
    from pathlib import Path

    sandbox = object.__new__(OwnedSandbox)
    sandbox.root = tmp_path / "private-allocation"
    sandbox.root.mkdir(mode=0o700)
    sandbox.control, sandbox.previous = Path(__file__).resolve().parents[2], None
    old = os.umask(0o077)
    try:
        sandbox.prepare_paths()
    finally:
        os.umask(old)
    assert sandbox.root.stat().st_mode & 0o077 == 0
    for name in ("gate", "probe", "static", "entry"):
        assert (sandbox.root / name).stat().st_mode & 0o777 == 0o755
    assert (sandbox.root / "static/index.html").stat().st_mode & 0o777 == 0o644
    assert (sandbox.root / "static/index.html").read_bytes() == b"owned-topology-capability\n"


def topology_fixture():
    records = pair()
    networks = observations(records)
    nginx, postgres = "c" * 64, "d" * 64
    networks[0]["Containers"] = {nginx: {}, postgres: {}}
    networks[1]["Containers"] = {nginx: {}}
    members = []
    for identity, role in ((nginx, "nginx"), (postgres, "postgres")):
        assigned = records if role == "nginx" else records[:1]
        ports = {"5432/tcp": None}
        if role == "nginx":
            ports = {"80/tcp": None}
            for port in (8088, 8089):
                ports[str(port) + "/tcp"] = [{"HostIp": "127.0.0.1", "HostPort": str(port + 10000)}]
        members.append(
            {
                "Id": identity,
                "Config": {
                    "Labels": {
                        "ww.release.sandbox": OWNER,
                        "com.docker.compose.project": PROJECT,
                        "com.docker.compose.service": role,
                    }
                },
                "NetworkSettings": {
                    "Networks": {n.name: {"NetworkID": n.identity} for n in assigned},
                    "Ports": ports,
                },
            }
        )
    return records, networks, members, nginx


@pytest.mark.parametrize(
    "change,code",
    [
        ("null", "sandbox_loopback"),
        ("wildcard", "sandbox_loopback"),
        ("missing", "sandbox_loopback"),
        ("extra_port", "sandbox_loopback"),
        ("data_port", "sandbox_loopback"),
        ("data_ingress", "sandbox_ingress_membership"),
        ("extra_network", "sandbox_network_membership"),
    ],
)
def test_actual_topology_positive_and_single_invalid_observation(change, code):
    records, networks, members, nginx = topology_fixture()
    topology(OWNER, PROJECT, records, networks, members, nginx)
    networks, members = copy.deepcopy((networks, members))
    ports = members[0]["NetworkSettings"]["Ports"]
    if change == "null":
        ports["8088/tcp"] = None
    elif change == "wildcard":
        ports["8088/tcp"][0]["HostIp"] = "0.0.0.0"
    elif change == "missing":
        del ports["8089/tcp"]
    elif change == "extra_port":
        ports["1234/tcp"] = ports["8088/tcp"]
    elif change == "data_port":
        members[1]["NetworkSettings"]["Ports"]["5432/tcp"] = ports["8088/tcp"]
    elif change == "data_ingress":
        networks[1]["Containers"][members[1]["Id"]] = {}
    elif change == "extra_network":
        members[1]["NetworkSettings"]["Networks"]["default"] = {"NetworkID": "e" * 64}
    with pytest.raises(ReleaseError, match=code):
        topology(OWNER, PROJECT, records, networks, members, nginx)


def test_owned_capture_reuses_scoped_retired_oneoff_filter(tmp_path, monkeypatch):
    from scripts.release_lib import native
    from scripts.release_lib.state import Store
    from tests.release_helpers import bundle
    from tests.unit.test_release_portable import target

    artifact = bundle(tmp_path)
    store = Store(tmp_path / "private")
    root = store.root / "bundles" / artifact.manifest.release[7:]
    root.parent.mkdir()
    artifact.stage(root)
    profile = target(tmp_path)
    items = []
    for index in range(3):
        items.append(
            {
                "Id": str(index + 1) * 64,
                "Image": artifact.manifest.runtime_identity.id,
                "State": {"Running": index == 0},
                "HostConfig": {
                    "NanoCpus": 400000000 if index == 0 else 250000000,
                    "Memory": 402653184,
                    "PidsLimit": 128,
                },
                "Config": {
                    "Labels": {
                        "com.docker.compose.project": profile.project,
                        "com.docker.compose.service": "bot",
                        "com.docker.compose.oneoff": "False" if index == 0 else "True",
                        "ww.release.sandbox": OWNER,
                        "ww.release.id": artifact.manifest.release,
                    }
                },
            }
        )

    def reply(args, timeout=30):
        if "ps" in args:
            return "\n".join(i["Id"] for i in items).encode()
        return json.dumps([i for i in items if i["Id"] in args[2:]]).encode()

    monkeypatch.setattr(native, "readonly", create_autospec(native.readonly, side_effect=reply))
    sandbox = object.__new__(OwnedSandbox)
    sandbox.owner, sandbox.project, sandbox.root = OWNER, profile.project, tmp_path
    sandbox.base, sandbox.recorded = ["docker", "compose"], {}
    monkeypatch.setattr(sandbox, "profile", create_autospec(sandbox.profile, return_value=profile))
    monkeypatch.setattr(sandbox, "command", create_autospec(sandbox.command, side_effect=reply))
    sandbox._capture(("bot",))
    assert sandbox.recorded == {items[0]["Id"]: "bot"}
    items[1]["State"]["Running"] = True
    with pytest.raises(ReleaseError, match="oneoff_writer_alive"):
        sandbox._capture(("bot",))
    items[1]["State"]["Running"] = False
    items[1]["Image"] = "sha256:" + "f" * 64
    with pytest.raises(ReleaseError, match="oneoff_image"):
        sandbox._capture(("bot",))


@pytest.mark.parametrize("foreign", [False, True])
def test_failure_diagnostics_never_dispatch_another_full_probe(monkeypatch, foreign):
    import subprocess
    from unittest.mock import create_autospec

    sandbox = object.__new__(OwnedSandbox)
    sandbox.owner, sandbox.project = "own", "project"
    identity = "a" * 64
    sandbox.recorded = {identity: "worker"}
    item = {
        "Id": identity,
        "Config": {
            "Labels": {
                "ww.release.sandbox": "foreign" if foreign else "own",
                "com.docker.compose.project": "project",
            }
        },
        "State": {"Running": True, "ExitCode": 0, "OOMKilled": False, "StartedAt": "known"},
        "HostConfig": {"NanoCpus": 250000000, "Memory": 384 * 1024**2, "PidsLimit": 128},
    }
    sandbox.command = create_autospec(sandbox.command, return_value=json.dumps([item]).encode())
    command = create_autospec(
        subprocess.run, return_value=subprocess.CompletedProcess([], 0, b"bounded", b"")
    )
    monkeypatch.setattr(subprocess, "run", command)
    sandbox.role_diagnostics(("worker",))
    if foreign:
        command.assert_not_called()
    else:
        assert command.call_count == 5
        for call in command.call_args_list:
            args = call.args[0]
            assert identity in args and "python" not in args and "src.release_probe" not in args
            assert call.kwargs["timeout"] == 10
        assert [c.args[0][1] for c in command.call_args_list] == [
            "logs",
            "top",
            "stats",
            "exec",
            "exec",
        ]
