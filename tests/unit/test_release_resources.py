"""Fresh-owned CPU isolation; shipping has no resource/test-mode selection."""

import copy
import json
from dataclasses import replace
from pathlib import Path
from unittest.mock import create_autospec

import pytest

from scripts.release_lib import native
from scripts.release_lib.compose import override
from scripts.release_lib.contracts import ReleaseError, canonical
from scripts.release_lib.native import Native
from scripts.release_lib.owned import OwnedSandbox, _OwnedNative
from scripts.release_lib.sandbox_registry import network_intents
from tests.release_helpers import bundle
from tests.unit.test_release_portable import target

OPERATIONS = (
    "baseline",
    "baseline_down",
    "baseline_roundtrip",
    "migration",
    "schema",
    "reset",
    "chart_first",
    "backup_" + "b" * 32,
)


@pytest.fixture
def owned(tmp_path, monkeypatch):
    artifact = bundle(tmp_path, predecessors=("20261210_whois_intents",))
    value = object.__new__(OwnedSandbox)
    value.root = tmp_path / "sandbox"
    value.root.mkdir(mode=0o700)
    value.control = Path(__file__).resolve().parents[2]
    value.owner = "a" * 32
    value.project = "ww-release-" + value.owner + "-sandbox"
    value.config = value.root / "compose.json"
    value.base = ["docker", "compose", "-p", value.project, "-f", str(value.config)]
    value.previous = artifact
    value.networks = tuple(
        replace(n, identity=str(i + 1) * 64) for i, n in enumerate(network_intents(value.owner))
    )
    value.nginx_id = "3" * 64
    value.images = {
        r: "sha256:" + str(i + 1) * 64 for i, r in enumerate(("postgres", "redis", "nginx"))
    }
    value.loaded, value.recorded, value.run_ids = {}, {}, {"b" * 32}
    value.started, value.seeded, value.compiled = True, None, None
    value.config.write_bytes(canonical(value._configuration()))
    monkeypatch.setattr(value, "command", create_autospec(value.command, return_value=b""))
    monkeypatch.setattr(value, "_capture", create_autospec(value._capture))
    value._proxy()  # Actual generated full config, only daemon boundary doubled.
    value.command.reset_mock()
    value._save()  # Real closed persisted allocation, not labels alone.
    profile = replace(
        target(tmp_path),
        id=value.project,
        compose=str(value.config),
        project=value.project,
        state=str(value.root / "private"),
    )
    monkeypatch.setattr(value, "profile", create_autospec(value.profile, return_value=profile))
    adapter = _OwnedNative(value)
    path = adapter.store.root / "overrides" / (artifact.manifest.release[7:] + ".yaml")
    path.parent.mkdir()
    path.write_bytes(
        override(artifact, adapter.store.root / "bundles" / artifact.manifest.release[7:])
    )
    return value, adapter, artifact


def test_generated_runtime_caps_and_shipping_compose_are_separate(owned, tmp_path):
    sandbox, adapter, artifact = owned
    config = json.loads(sandbox.config.read_bytes())
    for role in ("bot", "worker", "scheduler"):
        assert config["services"][role]["cpus"] == 0.40
        assert config["services"][role]["mem_limit"] == "384m"
        assert config["services"][role]["pids_limit"] == 128
    assert {r: config["services"][r]["cpus"] for r in ("postgres", "redis", "nginx")} == {
        "postgres": 0.5,
        "redis": 0.1,
        "nginx": 0.1,
    }
    regular = Native(adapter.target, adapter.store)
    for operation in OPERATIONS:
        assert regular.helper_compose(artifact, operation) == regular.compose(artifact)
    assert not (sandbox.root / "helpers.json").exists()
    sandbox.command.assert_not_called()


@pytest.mark.parametrize("operation", OPERATIONS)
def test_every_helper_selects_explicit_quota_without_mutating_runtime(owned, operation):
    sandbox, adapter, artifact = owned
    before = sandbox.config.read_bytes()
    args = adapter.helper_compose(artifact, operation)
    helper = sandbox.root / "helpers.json"
    assert args[:7] == ["docker", "compose", "-p", sandbox.project, "-f", str(helper), "-f"]
    config, runtime = json.loads(helper.read_bytes()), json.loads(before)
    for role in ("bot", "worker", "scheduler"):
        assert config["services"][role]["cpus"] == 0.25
        config["services"][role]["cpus"] = 0.40
    assert config == runtime  # No environment/mount/network/image/cap drift.
    assert sandbox.config.read_bytes() == before
    assert adapter.helper_compose(artifact, operation) == args
    sandbox.command.assert_not_called()


@pytest.mark.parametrize(
    "broken",
    [
        "unknown",
        "external",
        "allocation",
        "config",
        "unconfirmed",
        "public",
        "symlink",
        "not_started",
    ],
)
def test_unknown_or_changed_context_cannot_select_helper_override(owned, broken):
    sandbox, adapter, artifact = owned
    operation = "schema"
    if broken == "unknown":
        operation = "arbitrary-helper"
    elif broken == "external":
        adapter.target = replace(adapter.target, project="external")
    elif broken == "allocation":
        sandbox.nginx_id = "4" * 64
    elif broken == "config":
        sandbox.config.write_bytes(sandbox.config.read_bytes() + b" ")
    elif broken == "unconfirmed":
        sandbox.networks = network_intents(sandbox.owner)
    elif broken == "public":
        sandbox.root.chmod(0o755)
    elif broken == "symlink":
        original = sandbox.root / "copy.json"
        sandbox.config.rename(original)
        sandbox.config.symlink_to(original)
    else:
        sandbox.started = False
    code = "sandbox_helper_operation" if broken == "unknown" else "sandbox_helper_context"
    with pytest.raises(ReleaseError, match=code):
        adapter.helper_compose(artifact, operation)
    assert not (sandbox.root / "helpers.json").exists()
    sandbox.command.assert_not_called()


def test_changed_helper_and_sealed_override_are_rejected(owned):
    sandbox, adapter, artifact = owned
    args = adapter.helper_compose(artifact, "reset")
    helper = sandbox.root / "helpers.json"
    data = helper.read_bytes()
    helper.write_bytes(data.replace(b'"cpus":0.25', b'"cpus":0.4'))
    with pytest.raises(ReleaseError, match="sandbox_helper_config_changed"):
        adapter.helper_compose(artifact, "reset")
    helper.write_bytes(data)
    Path(args[-1]).write_bytes(b"services: {}\n")
    with pytest.raises(ReleaseError, match="compose_override_changed"):
        adapter.helper_compose(artifact, "reset")


def item(sandbox, *, helper, role="bot", cpu=None):
    return {
        "Id": "c" * 64,
        "HostConfig": {
            "NanoCpus": cpu or (250000000 if helper else 400000000),
            "Memory": 402653184,
            "PidsLimit": 128,
        },
        "State": {
            "Running": not helper,
            "StartedAt": "2026-12-11T12:00:00Z" if helper else "2026-12-11T11:00:00Z",
            "FinishedAt": "2026-12-11T12:01:00Z" if helper else "0001-01-01T00:00:00Z",
        },
        "Config": {
            "Labels": {
                "ww.release.sandbox": sandbox.owner,
                "ww.release.run": "b" * 32,
                "com.docker.compose.project": sandbox.project,
                "com.docker.compose.service": role,
                "com.docker.compose.oneoff": "True" if helper else "False",
            }
        },
    }


@pytest.mark.parametrize("helper", [False, True])
def test_actual_metadata_has_valid_control_and_rejects_wrong_cpu_identity(owned, helper):
    sandbox, _, _ = owned
    valid = item(sandbox, helper=helper)
    sandbox.resource_caps(valid, helper=helper, phase="control")
    for change in ("cpu", "foreign", "oneoff", "memory", "pids"):
        invalid = copy.deepcopy(valid)
        if change == "cpu":
            invalid["HostConfig"]["NanoCpus"] = 400000000 if helper else 250000000
        elif change in ("memory", "pids"):
            invalid["HostConfig"]["Memory" if change == "memory" else "PidsLimit"] = 1
        else:
            invalid["Config"]["Labels"][
                "ww.release.sandbox" if change == "foreign" else "com.docker.compose.oneoff"
            ] = "foreign"
        with pytest.raises(
            ReleaseError, match="sandbox_(helper_caps|runtime_caps|resource_identity)"
        ):
            sandbox.resource_caps(invalid, helper=helper, phase="negative")


@pytest.mark.parametrize(
    "operation,mode",
    [("migration", "upgrade"), ("schema", "schema"), ("reset", "invalidate-freshness")],
)
def test_actual_schema_dispatch_uses_helper_config_before_first_child(
    owned, monkeypatch, operation, mode
):
    sandbox, adapter, artifact = owned
    from scripts.release_lib.contracts import Deadlines, Plan
    from scripts.release_lib.state import Run

    run = create_autospec(Run, instance=True)
    run.id = "b" * 32
    run.plan = create_autospec(Plan, instance=True)
    run.plan.deadlines = Deadlines(1800, 900, 600, 300, 90, 120)

    class DispatchedError(Exception):
        pass

    def execute(args, *pos, **kwargs):
        assert args[5] == str(sandbox.root / "helpers.json")
        assert json.loads(Path(args[5]).read_bytes())["services"]["bot"]["cpus"] == 0.25
        raise DispatchedError

    constructor = create_autospec(native.Runner)
    constructor.return_value.execute.side_effect = execute
    monkeypatch.setattr(native, "Runner", constructor)
    with pytest.raises(DispatchedError):
        adapter._schema_container(run, artifact, operation, mode)


@pytest.mark.parametrize("entry", ["backup", "baseline", "chart"])
def test_distinct_actual_helper_entries_select_owned_config(owned, tmp_path, monkeypatch, entry):
    from scripts.release_lib import runner
    from scripts.release_lib.state import Current
    from tests.unit.test_release_state import controls

    sandbox, adapter, artifact = owned
    fixture = tmp_path / "plan-fixture"
    fixture.mkdir()
    _, _, plan, _, _, _, _ = controls(fixture, monkeypatch)
    plan = replace(plan, previous=artifact.manifest.release, target=sandbox.project)
    adapter.store.update_current(
        Current(1, sandbox.project, artifact.manifest.release, plan.inventory, False, None)
    )
    root = adapter.store.root / "bundles" / artifact.manifest.release[7:]
    root.parent.mkdir()
    artifact.stage(root)
    monkeypatch.setattr(
        adapter, "database", create_autospec(adapter.database, return_value=plan.database)
    )
    # Controlled positive provider; no actual dump or host disk allocation.
    usage = type(native.shutil.disk_usage(tmp_path))(8 * 1024**3, 1024**3, 7 * 1024**3)
    monkeypatch.setattr(
        native.shutil, "disk_usage", create_autospec(native.shutil.disk_usage, return_value=usage)
    )

    class DispatchedError(Exception):
        pass

    def execute(args, operation, *pos, **kwargs):
        assert args[5] == str(sandbox.root / "helpers.json")
        services = json.loads(Path(args[5]).read_bytes())["services"]
        assert services["worker" if entry == "chart" else "bot"]["cpus"] == 0.25
        assert operation == {"baseline": "baseline", "chart": "chart_first"}.get(entry, operation)
        raise DispatchedError

    constructor = create_autospec(native.Runner)
    constructor.return_value.execute.side_effect = execute
    monkeypatch.setattr(native, "Runner", constructor)
    monkeypatch.setattr(runner, "Runner", constructor)
    with pytest.raises(DispatchedError):
        if entry == "backup":
            adapter.backup(plan, sandbox.root / "manual.dump", "b" * 32)
        elif entry == "baseline":
            sandbox.baseline_schema(adapter)
        else:
            sandbox.first_chart(adapter, artifact)


def test_actual_runtime_adapter_rejects_reverted_quota(owned, monkeypatch):
    sandbox, adapter, _ = owned
    current = item(sandbox, helper=False)

    def read(args, timeout=30):
        return (current["Id"] + "\n").encode() if "ps" in args else canonical([current])

    monkeypatch.setattr(native, "readonly", create_autospec(native.readonly, side_effect=read))
    assert adapter.containers("bot") == [current]
    current["HostConfig"]["NanoCpus"] = 250000000
    with pytest.raises(ReleaseError, match="sandbox_runtime_caps"):
        adapter.containers("bot")


def test_actual_metadata_records_backup_overlap_not_steady_as_peak(owned, capsys):
    sandbox, adapter, _ = owned
    helper = item(sandbox, helper=True)
    active = []
    for i, (role, cpu) in enumerate(
        (
            ("bot", 400000000),
            ("worker", 400000000),
            ("scheduler", 400000000),
            ("postgres", 500000000),
            ("redis", 100000000),
            ("nginx", 100000000),
        )
    ):
        current = item(sandbox, helper=False, role=role, cpu=cpu)
        current["Id"] = str(i + 1) * 64
        active.append(current)
    all_items = [*active, helper]

    def command(args, timeout=120):
        if "ps" in args:
            return ("\n".join(v["Id"] for v in all_items)).encode()
        assert args == ["docker", "inspect", *(v["Id"] for v in all_items)]
        return canonical(all_items)

    sandbox.command.side_effect = command
    adapter.observe_helper(helper, "backup_" + "b" * 32)
    output = capsys.readouterr().out
    assert "'configuredRunningPlusHelperNanoCpus': 2150000000" in output
    assert "'helperNanoCpus': 250000000" in output
    helper["HostConfig"]["NanoCpus"] = 400000000
    sandbox.command.reset_mock()
    with pytest.raises(ReleaseError, match="sandbox_helper_caps"):
        adapter.observe_helper(helper, "backup_" + "b" * 32)
    sandbox.command.assert_not_called()
