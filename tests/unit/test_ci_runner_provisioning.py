"""Safety checks for the operator's root-level runner bootstrap."""

from __future__ import annotations

import hashlib
import io
import json
import subprocess
import tarfile
from pathlib import Path
from unittest.mock import patch

import pytest

from scripts.provision_ci_runner import checked, provision_remote, unpack


def archive_with(name: str) -> bytes:
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w:gz") as archive:
        member = tarfile.TarInfo(name)
        member.size = 4
        archive.addfile(member, io.BytesIO(b"test"))
    return stream.getvalue()


def test_failed_command_does_not_expose_registration_token() -> None:
    command = ["config.sh", "--token", "private-registration-token"]
    with (
        patch(
            "scripts.provision_ci_runner.subprocess.run",
            autospec=True,
            return_value=subprocess.CompletedProcess(command, 1),
        ),
        pytest.raises(RuntimeError, match="config.sh failed") as failure,
    ):
        checked(command)
    assert "private-registration-token" not in str(failure.value)


def test_runner_archive_checksum_is_verified_before_extraction(tmp_path: Path) -> None:
    data = archive_with("run.sh")
    destination = tmp_path / "runner"
    with (
        patch(
            "scripts.provision_ci_runner.urllib.request.urlopen",
            autospec=True,
            return_value=io.BytesIO(data),
        ),
        pytest.raises(RuntimeError, match="checksum mismatch"),
    ):
        unpack("https://example.com/runner.tgz", destination, "0" * 64)
    assert not destination.exists()


def test_valid_runner_archive_is_extracted(tmp_path: Path) -> None:
    data = archive_with("run.sh")
    with patch(
        "scripts.provision_ci_runner.urllib.request.urlopen",
        autospec=True,
        return_value=io.BytesIO(data),
    ):
        unpack("https://example.com/runner.tgz", tmp_path, hashlib.sha256(data).hexdigest())
    assert (tmp_path / "run.sh").read_bytes() == b"test"


def test_archive_cannot_write_outside_runner_directory(tmp_path: Path) -> None:
    data = archive_with("../outside")
    with (
        patch(
            "scripts.provision_ci_runner.urllib.request.urlopen",
            autospec=True,
            return_value=io.BytesIO(data),
        ),
        pytest.raises(tarfile.OutsideDestinationError),
    ):
        unpack("https://example.com/runner.tgz", tmp_path / "runner")
    assert not (tmp_path / "outside").exists()


@pytest.mark.parametrize("repository", ["nmetluk/whois-watcher", "other/repository"])
def test_existing_runner_never_executes_writable_bootstrap_as_root(
    tmp_path: Path, repository: str
) -> None:
    registration = tmp_path / ".runner"
    registration.write_text(json.dumps({"gitHubUrl": f"https://github.com/{repository}"}))
    with (
        patch("scripts.provision_ci_runner.RUNNER_DIR", tmp_path),
        patch("scripts.provision_ci_runner.os.geteuid", autospec=True, return_value=0),
        patch("scripts.provision_ci_runner.sys.platform", "linux"),
        patch("scripts.provision_ci_runner.checked", autospec=True) as command,
    ):
        if repository == "nmetluk/whois-watcher":
            provision_remote({})
            command.assert_called_once()
            assert command.call_args.args[0][:2] == ["systemctl", "is-active"]
        else:
            with pytest.raises(RuntimeError, match="another repository"):
                provision_remote({})
            command.assert_not_called()
    assert json.loads(registration.read_text())["gitHubUrl"].endswith(repository)
