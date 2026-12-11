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


def test_historical_cleanup_requires_the_one_known_job_metadata_window():
    from scripts.ci_release_cleanup import historical_candidate

    owner = "ww-release-" + "a" * 32
    valid = {
        "id": "b" * 64,
        "name": owner + "_default",
        "containers": 0,
        "driver": "bridge",
        "scope": "local",
        "internal": False,
        "attachable": False,
        "created": "2026-12-11T05:00:21.123456789Z",
        "labels": {
            "com.docker.compose.project": owner,
            "com.docker.compose.network": "default",
            "com.docker.compose.version": "5.8.1",
        },
    }
    assert historical_candidate(valid) == owner
    for field, value in (
        ("created", "2026-12-11T05:10:21Z"),
        ("containers", 1),
        ("name", "foreign_default"),
        ("driver", "overlay"),
        ("internal", True),
    ):
        assert historical_candidate({**valid, field: value}) is None
    for field in (
        "com.docker.compose.project",
        "com.docker.compose.version",
        "com.docker.compose.network",
    ):
        assert (
            historical_candidate({**valid, "labels": {**valid["labels"], field: "foreign"}}) is None
        )
