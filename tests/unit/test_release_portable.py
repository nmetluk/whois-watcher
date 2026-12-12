"""Real source export, sealed binary framing and static cutover controls."""

import io
import json
import shutil
import subprocess
from dataclasses import replace
from pathlib import Path
from unittest.mock import create_autospec

import pytest

from scripts.release import parser
from scripts.release_lib.build import export
from scripts.release_lib.contracts import ReleaseError, canonical, digest
from scripts.release_lib.native import Native
from scripts.release_lib.preflight import disk
from scripts.release_lib.profile import Target
from scripts.release_lib.state import Store
from scripts.release_lib.transport import Planning, Request, argv, receive, send
from tests.release_helpers import SOURCE, bundle, receipt


def target(tmp_path):
    return Target(
        1,
        "owned",
        str(tmp_path / "private"),
        str(tmp_path / "compose.json"),
        "owned",
        str(tmp_path / "static"),
        str(tmp_path / "gate/closed"),
        str(tmp_path / "nginx.conf"),
        None,
        "http://127.0.0.1:12001",
        "http://127.0.0.1:12002",
        "/webhook",
        str(tmp_path),
        "postgres",
        SOURCE,
        digest(b"agent"),
        "operator@example.invalid",
        "/private/agent/scripts/release_agent.py",
    )


def test_actual_git_export_clean_exact_bytes_and_dirty_symlink_lfs_rejection(tmp_path):
    root = tmp_path / "git"
    root.mkdir()

    def git(*args):
        return subprocess.run(
            ["git", *args], cwd=root, check=True, capture_output=True, text=True
        ).stdout.strip()

    git("init", "--quiet")
    git("config", "user.name", "Synthetic test")
    git("config", "user.email", "test@example.invalid")
    (root / "file.txt").write_bytes(b"exact\r\nsource\n")
    git("add", ".")
    git("commit", "-qm", "owned fixture")
    source = git("rev-parse", "HEAD")
    export(root, source, tmp_path / "export")
    assert (tmp_path / "export/file.txt").read_bytes() == b"exact\r\nsource\n"
    (root / "untracked").write_text("must not leak")
    with pytest.raises(ReleaseError, match="dirty_source"):
        export(root, source, tmp_path / "dirty")
    (root / "untracked").unlink()
    (root / "link").symlink_to("file.txt")
    git("add", ".")
    git("commit", "-qm", "unsafe fixture")
    with pytest.raises(ReleaseError, match="source_member"):
        export(root, git("rev-parse", "HEAD"), tmp_path / "link-output")
    git("rm", "link")
    (root / "pointer").write_text(
        "version https://git-lfs.github.com/spec/v1\noid sha256:synthetic\n"
    )
    git("add", ".")
    git("commit", "-qm", "lfs fixture")
    with pytest.raises(ReleaseError, match="source_lfs"):
        export(root, git("rev-parse", "HEAD"), tmp_path / "lfs-output")


def test_actual_binary_transport_roundtrip_and_truncated_corrupt_path_controls(tmp_path):
    artifact = bundle(tmp_path)
    raw = io.BytesIO()
    send(artifact, raw)
    data = raw.getvalue()
    restored = receive(io.BytesIO(data), artifact.manifest, tmp_path / "received")
    assert restored.manifest == artifact.manifest
    with pytest.raises(ReleaseError, match="transport_truncated"):
        receive(io.BytesIO(data[:-1]), artifact.manifest, tmp_path / "truncated")
    header, body = data.split(b"\n", 1)
    changed = json.loads(header)
    changed["files"][0][0] = "../escape"
    with pytest.raises(ReleaseError, match="transport_inventory"):
        receive(
            io.BytesIO(canonical(changed) + b"\n" + body), artifact.manifest, tmp_path / "unsafe"
        )
    assert not (tmp_path / "unsafe").exists()
    changed = bytearray(body)
    changed[-1] ^= 1
    with pytest.raises(ReleaseError, match="transport_hash"):
        receive(io.BytesIO(header + b"\n" + changed), artifact.manifest, tmp_path / "corrupt")


def test_closed_request_and_ssh_argv_preserve_linux_paths_on_portable_control(tmp_path):
    artifact = bundle(tmp_path)
    profile = target(tmp_path)
    profile.validate()
    request = Request(1, "plan", profile, Planning(artifact.manifest, receipt(artifact)))
    assert Request.read(json.loads(canonical(request.data()))) == request
    wrong = replace(request, operation="apply")
    with pytest.raises(ReleaseError, match="operation_body"):
        Request.read(json.loads(canonical(wrong.data())))
    values = argv(profile, tmp_path)
    assert values[-2:] == [
        "operator@example.invalid",
        "python3 /private/agent/scripts/release_agent.py",
    ]
    assert "StrictHostKeyChecking=yes" in values and "BatchMode=yes" in values
    for url in (
        "http://127.0.0.1:12@outside.invalid",
        "http://127.0.0.1:12/?bypass=1",
        "https://outside.invalid",
    ):
        with pytest.raises(ReleaseError, match="probe_loopback_only"):
            replace(profile, private_url=url).validate()


def test_no_shipping_gate_bypass_flags(capsys):
    for flag in ("--skip-ci", "--force", "--test-mode"):
        with pytest.raises(SystemExit) as exc:
            parser().parse_args(["apply", flag])
        assert exc.value.code == 2
    capsys.readouterr()


def test_device_grouped_space_gate_and_static_collision_preserve_old_entry(tmp_path, monkeypatch):
    artifact = bundle(tmp_path)
    usage_type = type(shutil.disk_usage(tmp_path))
    usage = create_autospec(
        shutil.disk_usage, return_value=usage_type(100 * 1024**3, 0, 100 * 1024**3)
    )
    monkeypatch.setattr(shutil, "disk_usage", usage)
    disk(artifact, (tmp_path,) * 4)
    assert usage.call_count == 1  # one device; sizes are added before checking
    usage.return_value = usage_type(1024, 1024, 0)
    with pytest.raises(ReleaseError, match="space_insufficient"):
        disk(artifact, (tmp_path,) * 4)
    profile = target(tmp_path)
    static = Path(profile.static)
    (static / "assets").mkdir(parents=True)
    (static / "index.html").write_text("old entry")
    (static / "assets/old.js").write_text("retained")
    native = Native(profile, Store(Path(profile.state)))
    native._assets(artifact, activate=False)
    assert (static / "index.html").read_text() == "old entry"
    native._assets(artifact, activate=True)
    assert (static / "index.html").read_bytes() == (
        artifact.root / "frontend/index.html"
    ).read_bytes()
    assert (static / "assets/old.js").read_text() == "retained"
    (static / "assets/app.js").write_text("conflict")
    before = (static / "index.html").read_bytes()
    with pytest.raises(ReleaseError, match="static_collision"):
        native._assets(artifact, activate=True)
    assert (static / "index.html").read_bytes() == before


@pytest.mark.parametrize(
    "writers_stopped,gate_closed,live_cleared",
    [(False, True, True), (True, False, True), (True, True, False), (True, True, True)],
)
def test_reset_requires_live_stopped_writer_postcondition(
    tmp_path, monkeypatch, writers_stopped, gate_closed, live_cleared
):
    from scripts.release_lib import native
    from scripts.release_lib.state import atomic
    from tests.unit.test_release_state import controls

    artifact, store, plan, evidence, snapshot, ops, source = controls(tmp_path, monkeypatch)
    from scripts.release_lib.engine import Engine

    run = Engine(store, ops, source).begin(plan, evidence, snapshot, artifact)
    run = replace(run, reset_required=True)
    profile = target(tmp_path)
    gate = Path(profile.gate)
    gate.parent.mkdir()
    if gate_closed:
        gate.write_bytes(b"")
    adapter = Native(profile, store)
    monkeypatch.setattr(
        native, "observed_engine", create_autospec(native.observed_engine, return_value=plan.engine)
    )
    monkeypatch.setattr(
        adapter, "data_unchanged", create_autospec(adapter.data_unchanged, return_value=True)
    )
    monkeypatch.setattr(
        adapter, "_stopped", create_autospec(adapter._stopped, return_value=writers_stopped)
    )
    # The receipt is genuine-looking but cannot prove the current database state.
    from scripts.release_lib.contracts import ProbeMetadata
    from scripts.release_lib.schema import PROFILE_DIGEST

    atomic(
        store.runs / (run.id + "-reset.json"),
        ProbeMetadata(plan.database, PROFILE_DIGEST, True).data(),
    )
    monkeypatch.setattr(
        adapter, "database", create_autospec(adapter.database, return_value=plan.database)
    )
    # This read is repository-owned and performs no helper/container mutation.
    monkeypatch.setattr(
        adapter,
        "freshness_cleared",
        create_autospec(adapter.freshness_cleared, return_value=live_cleared),
    )
    assert adapter.confirmed("reset", run, artifact) is (
        writers_stopped and gate_closed and live_cleared
    )


@pytest.mark.parametrize("observed", ["owned:123", "different:456", None])
def test_native_live_host_child_blocks_even_without_container(tmp_path, monkeypatch, observed):
    from scripts.release_lib import native
    from scripts.release_lib.engine import Engine
    from scripts.release_lib.state import Child, atomic
    from tests.unit.test_release_state import controls

    artifact, store, plan, evidence, snapshot, ops, source = controls(tmp_path, monkeypatch)
    run = Engine(store, ops, source).begin(plan, evidence, snapshot, artifact)
    atomic(
        store.runs / (run.id + "-load.child.json"),
        Child("load", 123, "owned:123", None, None).data(),
    )
    adapter = Native(target(tmp_path), store)
    identity = create_autospec(native.process_identity, return_value=observed)
    monkeypatch.setattr(native, "process_identity", identity)
    assert adapter.children_stopped(run) is (observed != "owned:123")
    identity.assert_called_once_with(123)


def test_native_compose_refuses_changed_override_before_any_child(tmp_path):
    from scripts.release_lib.compose import override

    artifact = bundle(tmp_path)
    store = Store(tmp_path / "private")
    adapter = Native(target(tmp_path), store)
    directory = store.root / "overrides"
    directory.mkdir()
    path = directory / (artifact.manifest.release[7:] + ".yaml")
    root = store.root / "bundles" / artifact.manifest.release[7:]
    path.write_bytes(override(artifact, root))
    assert adapter.compose(artifact) == [*adapter.base, "-f", str(path)]
    path.write_bytes(
        path.read_bytes().replace(
            artifact.manifest.runtime_identity.id.encode(), ("sha256:" + "f" * 64).encode()
        )
    )
    with pytest.raises(ReleaseError, match="compose_override_changed"):
        adapter.compose(artifact)
    path.unlink()
    path.symlink_to(tmp_path / "outside")
    with pytest.raises(ReleaseError, match="compose_override_changed"):
        adapter.compose(artifact)


def test_readonly_smoke_recovery_needs_completed_asset_observation(tmp_path, monkeypatch):
    from scripts.release_lib import native
    from scripts.release_lib.engine import Engine
    from tests.unit.test_release_state import controls

    artifact, store, plan, evidence, snapshot, ops, source = controls(tmp_path, monkeypatch)
    run = Engine(store, ops, source).begin(plan, evidence, snapshot, artifact)
    run = store.advance(run, "ENTRY_ACTIVE", action="smoke")
    adapter = Native(target(tmp_path), store)
    monkeypatch.setattr(
        native, "observed_engine", create_autospec(native.observed_engine, return_value=plan.engine)
    )
    monkeypatch.setattr(
        adapter, "data_unchanged", create_autospec(adapter.data_unchanged, return_value=True)
    )
    monkeypatch.setattr(adapter, "_readiness", create_autospec(adapter._readiness, return_value=()))
    # Journal says intended smoke; healthy roles alone cannot prove it completed.
    assert adapter.confirmed("smoke", run, artifact) is False

    from scripts.release_lib.smoke import Smoke
    from tests.unit.test_release_smoke import endpoint

    shutil.copytree(artifact.root / "frontend", adapter.target.static)
    with endpoint(artifact) as (url, mode, seen):
        mode["closed"] = False
        smoke = Smoke(replace(adapter.target, private_url=url), artifact, store, run.id)
        smoke.assets()
        assert adapter.confirmed("smoke", run, artifact) is True
        assert len(seen) == 1  # Readonly recovery did not replay the HTTP request.
        proof = store.runs / (run.id + "-assets.json")
        observed = json.loads(proof.read_bytes())
        observed["assets"][0]["sha256"] = digest(b"wrong served bytes")
        proof.write_text(json.dumps(observed))
        with pytest.raises(ReleaseError, match="asset_observation_bytes"):
            adapter.confirmed("smoke", run, artifact)


def test_known_staged_bundle_is_re_attested_without_repeating_import(tmp_path, monkeypatch):
    from scripts.release_lib import compose, native
    from scripts.release_lib.engine import Engine
    from scripts.release_lib.runner import Runner
    from tests.unit.test_release_state import controls

    artifact, store, plan, evidence, snapshot, ops, source = controls(tmp_path, monkeypatch)
    run = Engine(store, ops, source).begin(plan, evidence, snapshot, artifact)
    staged = store.root / "bundles" / artifact.manifest.release[7:]
    staged.parent.mkdir()
    artifact.stage(staged)
    profile = target(tmp_path)
    Path(profile.static).mkdir()
    adapter = Native(profile, store)
    child = create_autospec(Runner, instance=True)
    monkeypatch.setattr(native, "Runner", create_autospec(Runner, return_value=child))
    attestation = create_autospec(native.attest, return_value=evidence.image_proof)
    monkeypatch.setattr(native, "attest", attestation)
    monkeypatch.setattr(
        native, "observed_engine", create_autospec(native.observed_engine, return_value=plan.engine)
    )
    monkeypatch.setattr(
        adapter, "database", create_autospec(adapter.database, return_value=plan.database)
    )
    monkeypatch.setattr(
        adapter,
        "one",
        create_autospec(adapter.one, side_effect=lambda role: {"Id": role + "-owned"}),
    )
    monkeypatch.setattr(
        compose,
        "validate",
        create_autospec(compose.validate, return_value=compose.override(artifact, staged)),
    )
    adapter.stage(run, artifact)
    child.execute.assert_not_called()
    attestation.assert_called_once()
    proof_file = store.runs / (run.id + "-image-proof.json")
    assert proof_file.is_file()
    proof_file.unlink()  # crash after staged bytes, before a fresh proof receipt
    attestation.side_effect = ReleaseError("readback_exit")
    with pytest.raises(ReleaseError, match="readback_exit"):
        adapter.stage(run, artifact)
    child.execute.assert_not_called()
    assert not proof_file.exists()


def test_role_inventory_separates_sealed_oneoff_and_blocks_live_helper(tmp_path, monkeypatch):
    from scripts.release_lib import native

    artifact = bundle(tmp_path)
    store = Store(tmp_path / "private")
    stored = store.root / "bundles" / artifact.manifest.release[7:]
    stored.parent.mkdir()
    artifact.stage(stored)
    adapter = Native(target(tmp_path), store)
    normal = {
        "Id": "a" * 64,
        "Config": {
            "Labels": {
                "com.docker.compose.project": adapter.target.project,
                "com.docker.compose.service": "bot",
                "com.docker.compose.oneoff": "False",
            }
        },
        "State": {"Running": True},
    }
    helper = {
        "Id": "b" * 64,
        "Image": artifact.manifest.runtime_identity.id,
        "Config": {
            "Labels": {
                "com.docker.compose.project": adapter.target.project,
                "com.docker.compose.service": "bot",
                "com.docker.compose.oneoff": "True",
                "ww.release.id": artifact.manifest.release,
            }
        },
        "State": {"Running": False},
    }
    wire = create_autospec(
        native.readonly,
        side_effect=lambda argv, **kwargs: (
            (normal["Id"] + "\n" + helper["Id"] + "\n").encode()
            if argv[0:2] != ["docker", "inspect"]
            else json.dumps([normal, helper]).encode()
        ),
    )
    monkeypatch.setattr(native, "readonly", wire)
    assert adapter.one("bot")["Id"] == normal["Id"]
    helper["State"]["Running"] = True
    with pytest.raises(ReleaseError, match="oneoff_writer_alive"):
        adapter.one("bot")


def test_runtime_staging_preserves_exact_source_bytes_and_paths(tmp_path):
    from scripts.release_lib.build import runtime_context
    from scripts.release_lib.bundle import tree

    source = tmp_path / "source"
    source.mkdir()
    (source / "alembic.ini").write_bytes(b"[alembic]\r\n")
    for name in ("src", "scripts", "migrations"):
        (source / name / "nested").mkdir(parents=True)
        (source / name / "nested/file.py").write_bytes((name + " exact\n").encode())
    dockerfile = Path(__file__).resolve().parents[2] / "Dockerfile"
    shutil.copyfile(dockerfile, source / "Dockerfile")
    before = {
        item.path: (item.sha256, item.size) for item in tree(source) if item.path != "Dockerfile"
    }
    runtime_context(source)
    after = {item.path: (item.sha256, item.size) for item in tree(source / ".release-runtime")}
    assert after == before
    with pytest.raises(ReleaseError, match="runtime_context_exists"):
        runtime_context(source)


def test_verifier_profile_cannot_address_an_existing_target_or_allocate_before_validation(
    tmp_path, monkeypatch
):
    from scripts.release_lib import sandbox

    allocation = create_autospec(sandbox.OwnedSandbox)
    monkeypatch.setattr(sandbox, "OwnedSandbox", allocation)
    for value in (
        {"format": 1, "previous_bundle": "relative"},
        {"format": 1, "previous_bundle": str(tmp_path), "target": "production"},
        {"format": 1, "previous_bundle": None},
        {"format": 1, "previous_bundle": str(tmp_path), "ssh": "host"},
    ):
        with pytest.raises((ReleaseError, ValueError, TypeError)):
            sandbox.SandboxSpec.read(value)
    artifact = bundle(tmp_path)
    spec = sandbox.SandboxSpec.read({"format": 1, "previous_bundle": str(artifact.root)})
    with pytest.raises(ReleaseError, match="synthetic_distinct_pair"):
        sandbox.verify_artifact(artifact, tmp_path, spec)
    allocation.assert_not_called()


@pytest.mark.parametrize("changed", ["lease", "cursor", "observation", "snapshot"])
def test_rehearsal_continuity_rejects_nonmetadata_changes_with_valid_reset_control(changed):
    from copy import deepcopy

    from scripts.release_lib.owned import assert_continuity

    before = {
        "whois_check_intents": [{"id": "owned", "lease_token": "original", "dispatch_epoch": 7}],
        "whois_check_download_batches": [{"next_ordinal": 1, "anchor_ordinal": 0}],
        "whois_cache": [{"last_result_code": "ok", "fetched_at": "recorded", "registrar": "kept"}],
        "ssl_cache": [{"last_result_code": "ok"}],
        "dns_cache": [{"last_result_code": "ok"}],
        "email_intel_cache": [{"last_result_code": "ok", "last_attempt_at": "recorded"}],
    }
    reset = deepcopy(before)
    for key in ("whois_cache", "ssl_cache", "dns_cache", "email_intel_cache"):
        reset[key][0]["last_result_code"] = None
    reset["email_intel_cache"][0]["last_attempt_at"] = None
    assert_continuity(before, reset)
    if changed == "lease":
        reset["whois_check_intents"][0]["lease_token"] = "replacement"
    elif changed == "cursor":
        reset["whois_check_download_batches"][0]["next_ordinal"] = 0
    elif changed == "observation":
        reset["whois_cache"][0]["fetched_at"] = "invented"
    else:
        reset["whois_cache"][0]["registrar"] = "lost"
    with pytest.raises(ReleaseError, match="synthetic_continuity_changed"):
        assert_continuity(before, reset)


def test_real_observer_disconnect_keeps_target_work_and_reports_uuid_without_replay(
    tmp_path, monkeypatch
):
    import sys

    from scripts.release_lib import transport

    run = "1" * 32
    profile = target(tmp_path)
    request = transport.Request(
        1, "resume", profile, transport.Resuming("reviewed", run, "STAGED", None)
    )
    root = tmp_path / "remote"
    root.mkdir()
    started, completed = root / "started", root / "completed"
    server = subprocess.Popen(
        [
            sys.executable,
            "-c",
            "import time,sys;from pathlib import Path;p=Path(sys.argv[1]);"
            "p.joinpath('started').touch();time.sleep(.4);p.joinpath('completed').touch()",
            str(root),
        ]
    )
    try:
        command = create_autospec(
            transport.argv,
            return_value=[
                sys.executable,
                "-c",
                "import sys,time;sys.stdin.buffer.readline();time.sleep(5)",
            ],
        )
        monkeypatch.setattr(transport, "argv", command)
        with pytest.raises(transport.OperationUnknownError, match="observer_timeout") as outcome:
            transport.rpc(request, tmp_path, timeout=0.1)
        assert outcome.value.run == run
        command.assert_called_once()
        assert server.wait(timeout=3) == 0
        assert started.is_file() and completed.is_file()
        # The same real framed stdout boundary also accepts a valid positive.
        command.return_value = [
            sys.executable,
            "-c",
            'import sys;sys.stdin.buffer.readline();print(\'{"state":"ACTIVE"}\',flush=True)',
        ]
        assert transport.rpc(request, tmp_path, timeout=2) == {"state": "ACTIVE"}
        assert command.call_count == 2
    finally:
        if server.poll() is None:
            server.terminate()
            server.wait(timeout=3)


def test_native_not_switched_static_needs_exact_old_entry_closed_gate_and_live_new_roles(
    tmp_path, monkeypatch
):
    from scripts.release_lib.engine import Engine
    from tests.unit.test_release_state import controls

    artifact, store, plan, proof, snapshot, ops, source = controls(tmp_path, monkeypatch)
    previous = bundle(tmp_path / "previous", source="b" * 40)
    directory = store.root / "bundles"
    directory.mkdir()
    previous.stage(directory / previous.manifest.release[7:])
    plan = replace(plan, previous=previous.manifest.release)
    snapshot = replace(snapshot, plan=plan.identity, previous=previous.manifest.release)
    store.update_current(replace(store.current(), release=previous.manifest.release))
    run = Engine(store, ops, source).begin(plan, proof, snapshot, artifact)
    adapter = Native(target(tmp_path), store)
    gate = Path(adapter.target.gate)
    gate.parent.mkdir()
    gate.touch()
    shutil.copytree(previous.root / "frontend", adapter.target.static)
    ready = create_autospec(adapter._readiness, return_value=())
    monkeypatch.setattr(adapter, "_readiness", ready)
    monkeypatch.setattr(
        adapter, "data_unchanged", create_autospec(adapter.data_unchanged, return_value=True)
    )
    assert adapter.not_started("static", run, artifact)
    ready.assert_called_once_with(("bot", "worker", "scheduler"), artifact, 10, renew=False)
    index = Path(adapter.target.static) / "index.html"
    old = index.read_bytes()
    index.write_bytes(b"unrecognized bytes")
    assert not adapter.not_started("static", run, artifact)
    index.write_bytes(old)
    gate.unlink()
    assert not adapter.not_started("static", run, artifact)
    gate.touch()
    ready.side_effect = ReleaseError("readiness_process_changed")
    with pytest.raises(ReleaseError, match="readiness_process_changed"):
        adapter.not_started("static", run, artifact)
    assert not adapter.not_started("migrate", run, artifact)


@pytest.mark.parametrize("bad", ["cluster", "name", "head", "missing", "duplicate", "version"])
def test_backup_receipt_requires_actual_dump_source_identity_not_only_target_metadata(bad):
    from scripts.release_lib.contracts import Database
    from scripts.release_lib.native import dump_identity

    database = Database("123", "owned", "20261211_freshness")
    prefix = "WW_PG_DUMP_VERSION=pg_dump (PostgreSQL) 16.11\n"
    identity = "WW_PG_DUMP_DATABASE=" + json.dumps(database.data()) + "\n"
    assert dump_identity(prefix + identity, database) == "pg_dump (PostgreSQL) 16.11"
    if bad == "missing":
        invalid = prefix
    elif bad == "duplicate":
        invalid = prefix + identity * 2
    elif bad == "version":
        invalid = (prefix + identity).replace("16.11", "15.11")
    else:
        value = database.data() | {bad: "456" if bad == "cluster" else "other"}
        invalid = prefix + "WW_PG_DUMP_DATABASE=" + json.dumps(value) + "\n"
    with pytest.raises(ReleaseError, match="backup_(source_identity|tool)"):
        dump_identity(invalid, database)


def test_prepare_rejects_bad_contract_evidence_before_export_tools_or_build(tmp_path, monkeypatch):
    from scripts.release_lib import build

    external = create_autospec(
        build.command, side_effect=AssertionError("external command before input validation")
    )
    monkeypatch.setattr(build, "command", external)
    with pytest.raises(ReleaseError, match="contract_evidence"):
        build.prepare(
            tmp_path,
            SOURCE,
            tmp_path / "output",
            "linux/amd64",
            "explicit",
            (),
            "webapp-v1/source-" + SOURCE,
        )
    external.assert_not_called()
    assert list(tmp_path.iterdir()) == []
    with pytest.raises(AssertionError, match="external command before input validation"):
        build.prepare(
            tmp_path,
            SOURCE,
            tmp_path / "output",
            "linux/amd64",
            "explicit",
            (),
            "https://github.com/nmetluk/whois-watcher/blob/"
            + SOURCE
            + "/webapp/src/App.portfolio-contract.test.tsx",
        )
    assert external.call_count == 1


def test_known_reset_commit_can_be_reconciled_without_receipt_rewrite_or_second_mutation(
    tmp_path, monkeypatch
):
    from scripts.release_lib import native
    from scripts.release_lib.engine import Engine
    from scripts.release_lib.schema import PROFILE_DIGEST
    from scripts.release_lib.state import Child, atomic
    from tests.unit.test_release_state import controls

    artifact, store, plan, proof, snapshot, ops, source = controls(tmp_path, monkeypatch)
    run = Engine(store, ops, source).begin(plan, proof, snapshot, artifact)
    run = replace(run, reset_required=True)
    adapter = Native(target(tmp_path), store)
    gate = Path(adapter.target.gate)
    gate.parent.mkdir()
    gate.touch()
    monkeypatch.setattr(
        native, "observed_engine", create_autospec(native.observed_engine, return_value=plan.engine)
    )
    monkeypatch.setattr(
        adapter, "data_unchanged", create_autospec(adapter.data_unchanged, return_value=True)
    )
    monkeypatch.setattr(adapter, "_stopped", create_autospec(adapter._stopped, return_value=True))
    live = create_autospec(adapter.freshness_cleared, return_value=True)
    monkeypatch.setattr(adapter, "freshness_cleared", live)
    monkeypatch.setattr(
        adapter, "database", create_autospec(adapter.database, return_value=plan.database)
    )
    child = Child("reset", 12345, "owned:1", "ww-release-" + run.id + "-reset", None)
    atomic(store.runs / (run.id + "-reset.child.json"), child.data())
    frame = store.runs / (run.id + "-reset.stdout")
    frame.write_bytes(
        canonical(
            {"database": plan.database.data(), "fingerprint": PROFILE_DIGEST, "cleared": True}
        )
    )
    before = frame.read_bytes()
    item = {
        "Config": {"Labels": {"ww.release.run": run.id}},
        "Image": artifact.manifest.runtime_identity.id,
        "State": {"Running": False, "ExitCode": 0},
    }
    wire = create_autospec(native.readonly, return_value=json.dumps([item]).encode())
    monkeypatch.setattr(native, "readonly", wire)
    assert adapter.confirmed("reset", run, artifact)
    assert not (store.runs / (run.id + "-reset.json")).exists()
    assert frame.read_bytes() == before
    live.return_value = False
    assert not adapter.confirmed("reset", run, artifact)
    live.return_value = True
    for state in ({"Running": True, "ExitCode": 0}, {"Running": False, "ExitCode": 1}):
        wire.return_value = json.dumps([{**item, "State": state}]).encode()
        assert not adapter.confirmed("reset", run, artifact)
    wire.return_value = json.dumps([{**item, "Image": artifact.manifest.image_config}]).encode()
    with pytest.raises(ReleaseError, match="reset_identity"):
        adapter.confirmed("reset", run, artifact)
    wire.return_value = json.dumps([item]).encode()
    assert adapter.confirmed("reset", run, artifact)
    # Malformed present receipt must not fall through to the otherwise valid stdout.
    atomic(store.runs / (run.id + "-reset.json"), {"cleared": True})
    previous_reads = wire.call_count
    with pytest.raises(ReleaseError, match="record_fields"):
        adapter.confirmed("reset", run, artifact)
    assert wire.call_count == previous_reads
    assert frame.read_bytes() == before


def test_windows_npm_argv_uses_node_cli_without_cmd_or_shell_and_oci_csv_keeps_paths(
    tmp_path, monkeypatch
):
    import csv
    from pathlib import PureWindowsPath

    from scripts.release_lib import build

    folder = tmp_path / "Program Files" / "nodejs"
    cli = folder / "node_modules/npm/bin/npm-cli.js"
    cli.parent.mkdir(parents=True)
    cli.write_text("controlled npm-cli fixture")
    paths = {"npm": str(folder / "npm.cmd"), "node": str(folder / "node.exe")}
    lookup = create_autospec(build.shutil.which, side_effect=lambda name: paths.get(name))
    monkeypatch.setattr(build.shutil, "which", lookup)
    literal = "private path, with spaces &$(literal)"
    assert build.npm_argv(["ci", "--cache", literal], platform="nt") == [
        paths["node"],
        str(cli),
        "ci",
        "--cache",
        literal,
    ]
    for path in (
        tmp_path / 'archive,"quoted".tar',
        PureWindowsPath(r"C:\Program Files\releases,own\backend.oci.tar"),
    ):
        assert next(csv.reader([build.oci_output(path)])) == ["type=oci", "dest=" + str(path)]
    cli.unlink()
    with pytest.raises(ReleaseError, match="npm_cli_missing"):
        build.npm_argv(["ci"], platform="nt")


def test_owned_private_nginx_probe_uses_two_random_loopback_bindings_not_long_unix_path(
    tmp_path, monkeypatch
):
    from scripts.release_lib.owned import OwnedSandbox
    from tests.unit.test_release_topology import topology_fixture

    records, networks, members, nginx_id = topology_fixture()
    members[0]["State"] = {"Running": True}
    sandbox = object.__new__(OwnedSandbox)
    sandbox.root = tmp_path / ("long-own-job-path-" + "x" * 80)
    sandbox.root.mkdir()
    sandbox.owner = "a" * 32
    sandbox.project = "ww-release-" + sandbox.owner + "-sandbox"
    sandbox.control = Path(__file__).resolve().parents[2]
    sandbox.config = sandbox.root / "compose.json"
    sandbox.config.write_bytes(canonical({"services": {}, "networks": {}}))
    sandbox.base = ["docker", "compose", "-f", str(sandbox.config)]
    sandbox.images = {"nginx": digest(b"own-nginx")}
    sandbox.recorded = {nginx_id: "nginx"}
    sandbox.networks, sandbox.previous = records, None
    sandbox.nginx_id = nginx_id

    def reply(args, timeout=120):
        if args[:2] == ["docker", "inspect"]:
            if args[2:] == [sandbox.project + "-nginx-1"]:
                return json.dumps([members[0]]).encode()
            return json.dumps([m for m in members if m["Id"] in args[2:]]).encode()
        if args[:3] == ["docker", "network", "inspect"]:
            return json.dumps([n for n in networks if n["Id"] == args[3]]).encode()
        if args[:2] == ["docker", "info"]:
            return b"/own/docker-root\n"
        if args[:1] == ["git"]:
            return SOURCE.encode()
        return b""

    monkeypatch.setattr(sandbox, "command", create_autospec(sandbox.command, side_effect=reply))
    monkeypatch.setattr(sandbox, "_capture", create_autospec(sandbox._capture))
    sandbox._proxy()
    ports = json.loads(sandbox.config.read_bytes())["services"]["nginx"]["ports"]
    assert ports == [
        {"target": port, "published": "0", "host_ip": "127.0.0.1", "protocol": "tcp"}
        for port in (8088, 8089)
    ]
    profile = sandbox.profile()
    profile.validate()
    assert profile.private_url == "http://127.0.0.1:18089"
    assert profile.public_url == "http://127.0.0.1:18088"
