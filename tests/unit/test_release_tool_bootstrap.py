"""Bounded CI transport/extraction controls, without installing or starting tools."""

import hashlib
import io
import subprocess
import tarfile
from unittest.mock import create_autospec

import pytest

from scripts import ci_release


def test_verified_download_and_checksum_rejection(tmp_path, monkeypatch):
    body = b"bounded public binary fixture"
    fetch = create_autospec(ci_release.urllib.request.urlopen)
    fetch.side_effect = lambda *a, **k: io.BytesIO(body)
    monkeypatch.setattr(ci_release.urllib.request, "urlopen", fetch)
    spec = ("https://example.invalid/tool", len(body), hashlib.sha256(body).hexdigest(), 1)
    good = tmp_path / "good"
    ci_release.download(good, spec)
    assert good.read_bytes() == body
    assert good.stat().st_mode & 0o777 == 0o700
    with pytest.raises(ValueError, match="tool_checksum"):
        ci_release.download(tmp_path / "wrong", (spec[0], spec[1], "0" * 64, 1))
    with pytest.raises(ValueError, match="tool_download_bound"):
        ci_release.download(tmp_path / "over", (*spec[:3], 0))


def archive(path, extra=None):
    with tarfile.open(path, "w:gz") as out:
        for name in ("bin/buildkitd", "bin/buildctl", "bin/buildkit-runc", "bin/not-selected"):
            member = tarfile.TarInfo(name)
            member.size = 3
            out.addfile(member, io.BytesIO(b"one"))
        if extra is not None:
            out.addfile(extra)


def test_named_extraction_positive_and_link_traversal_duplicate_controls(tmp_path):
    good = tmp_path / "good.tgz"
    archive(good)
    folder = tmp_path / "out"
    folder.mkdir()
    ci_release.extract(good, folder)
    assert {p.name for p in folder.iterdir()} == {"buildkitd", "buildctl", "buildkit-runc"}
    for i, name in enumerate(("../escape", "/absolute", "bin/buildkitd", "bin/link")):
        bad = tmp_path / f"bad{i}.tgz"
        member = tarfile.TarInfo(name)
        if name == "bin/link":
            member.type = tarfile.SYMTYPE
            member.linkname = "/etc/passwd"
        archive(bad, member)
        target = tmp_path / f"out{i}"
        target.mkdir()
        with pytest.raises(ValueError, match="tool_archive_member"):
            ci_release.extract(bad, target)
    assert not (tmp_path / "escape").exists()


def test_child_env_preserves_runner_cleanup_identity_only(tmp_path):
    original = {
        "PATH": "/usr/bin",
        "HOME": "/parent",
        "RUNNER_TRACKING_ID": "unchanged",
        "GH_TOKEN": "synthetic",
        "SSH_AUTH_SOCK": "/synthetic",
        "GITHUB_TOKEN": "synthetic",
    }
    env = ci_release.child_environment(tmp_path, original)
    assert env["RUNNER_TRACKING_ID"] == "unchanged"
    assert not {"GH_TOKEN", "SSH_AUTH_SOCK", "GITHUB_TOKEN"} & env.keys()
    assert env["HOME"] == str(tmp_path / "home")
    assert original["HOME"] == "/parent"
    assert "RUNNER_TRACKING_ID" not in ci_release.child_environment(tmp_path, {})


def test_compose_transport_permission_errors_do_not_allow_replacement():
    def failure(message, code=125):
        return subprocess.CalledProcessError(code, ["docker", "compose", "version"], stderr=message)

    assert ci_release.compose_missing(failure("unknown flag: --short"))
    for message in ("permission denied", "Cannot connect to Docker daemon", "context unavailable"):
        assert not ci_release.compose_missing(failure(message))


def test_expanded_stream_cap_applies_before_metadata_allocation():
    body = io.BytesIO(b"small normal data")
    reader = ci_release.ExpandedReader(body, limit=5)
    assert reader.read(3) == b"sma"
    with pytest.raises(ValueError, match="tool_archive_expansion"):
        reader.read(3)
    assert body.tell() == 3


def test_controlled_work_deadline_is_independent_of_download_timer():
    import signal
    import time

    previous = signal.getsignal(signal.SIGUSR1)
    with pytest.raises(TimeoutError, match="ci_work_deadline"), ci_release.work_budget(0.03):
        assert signal.getitimer(signal.ITIMER_REAL)[0] == 0
        time.sleep(2)
    assert signal.getsignal(signal.SIGUSR1) == previous
    with ci_release.work_budget(0.03) as budget:
        budget.cancel()
        time.sleep(0.05)
    assert signal.getsignal(signal.SIGUSR1) == previous


def test_historical_inventory_requires_source_and_window_and_never_mutates(tmp_path, capsys):
    import json
    import os

    from scripts import ci_release_diagnostics as audit

    root = tmp_path / "ww-release-abcdefgh"
    root.mkdir()
    metadata = root / "namespace.json"
    metadata.write_text(json.dumps({"kit_hash": audit.KIT_HASH, "nonce": "a" * 32}))
    os.utime(metadata, (audit.START + 1, audit.START + 1))
    source = root / "pytest/test_owned_real_image0/ww-build-owned/source/src/_build_info.py"
    source.parent.mkdir(parents=True)
    source.write_text("GIT_COMMIT = '" + audit.SOURCE + "'\n")
    sentinel = root / "keep-untouched"
    sentinel.write_bytes(b"owned private fixture")
    audit.inspect(tmp_path)
    assert '"deleted": false' in capsys.readouterr().out
    assert sentinel.read_bytes() == b"owned private fixture" and source.exists()
    source.write_text("GIT_COMMIT = '" + "f" * 40 + "'\n")
    audit.inspect(tmp_path)
    assert "matched roots: 0" in capsys.readouterr().out
    source.write_text("GIT_COMMIT = '" + audit.SOURCE + "'\n")
    os.utime(metadata, (audit.END + 1, audit.END + 1))
    audit.inspect(tmp_path)
    assert "matched roots: 0" in capsys.readouterr().out
    assert sentinel.exists()


@pytest.mark.parametrize("owner", ["ww-release-" + "a" * 32, "ww-release-" + "f" * 32])
def test_unknown_historical_network_matching_all_heuristics_is_not_removed(monkeypatch, owner):
    import json

    from scripts import ci_release_cleanup as cleanup

    identity = "b" * 64
    unknown = {
        "id": identity,
        "name": owner + "_default",
        "containers": 0,
        "created": "2026-12-11T05:00:21.123456789Z",
        "driver": "bridge",
        "scope": "local",
        "internal": False,
        "attachable": False,
        "labels": {
            "com.docker.compose.project": owner,
            "com.docker.compose.network": "default",
            "com.docker.compose.version": "5.8.1",
        },
    }

    def reply(args, env):
        if args[:2] == ["docker", "events"]:
            return ""
        if args[:3] == ["docker", "network", "ls"]:
            return identity + "\n"
        if args[:3] == ["docker", "network", "inspect"]:
            return json.dumps(unknown)
        raise AssertionError("Unexpected Docker mutation")

    command = create_autospec(cleanup.command, side_effect=reply)
    removal = create_autospec(cleanup.network)
    monkeypatch.setattr(cleanup, "command", command)
    monkeypatch.setattr(cleanup, "network", removal)
    cleanup.historical_956_network({})
    removal.assert_not_called()
    command.assert_not_called()  # No automatic historical discovery without an own record.


def test_exact_persisted_allocation_allows_only_its_empty_network_cleanup(tmp_path, monkeypatch):
    import json

    from scripts.release_lib import sandbox_registry as registry
    from scripts.release_lib.contracts import ReleaseError

    owner = "a" * 32
    root = tmp_path / "owned"
    root.mkdir(mode=0o700)
    from tests.unit.test_release_topology import observations, pair

    record = registry.Allocation(1, owner, str(root), (), (), (), pair(), None)
    identity = "b" * 64
    networks = observations(record.networks)
    network = networks[0]
    identity = network["Id"]

    def reply(args, **kwargs):
        if args[:3] == ["docker", "network", "ls"]:
            output = (identity + "\n").encode()
        elif args[:3] == ["docker", "network", "inspect"]:
            output = json.dumps([next(n for n in networks if n["Id"] == args[3])]).encode()
        else:
            output = b""
        return subprocess.CompletedProcess(args, 0, output, b"")

    process = create_autospec(registry.subprocess.run, side_effect=reply)
    monkeypatch.setattr(registry.subprocess, "run", process)
    with pytest.raises(ReleaseError, match="invalid_record_file"):
        registry.reconcile(root, owner)
    process.assert_not_called()  # A guessed owner/name cannot substitute the private record.
    registry.save(root, record)
    registry.reconcile(root, owner)
    mutations = [
        call.args[0]
        for call in process.call_args_list
        if call.args[0][:3] == ["docker", "network", "rm"]
    ]
    assert mutations == [["docker", "network", "rm", n.identity] for n in record.networks]
    process.reset_mock()
    network["Labels"]["com.docker.compose.project"] = "foreign"
    with pytest.raises(ReleaseError, match="sandbox_network_ownership"):
        registry.reconcile(root, owner)
    assert not any(
        call.args[0][:3] == ["docker", "network", "rm"] for call in process.call_args_list
    )
