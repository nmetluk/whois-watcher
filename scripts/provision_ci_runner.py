"""Provision a repository runner on an Ubuntu VDS over SSH (operator tool).

Run locally with Python 3.11+, gh and ssh. Registration tokens travel only
through SSH stdin; the local GitHub credential is never copied to the VDS.
The remote side requires root, but jobs run as a separate user without sudo
and use a private rootless Docker daemon. See docs/ci-runners.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path
from typing import Any

ACCOUNT = "gha-whois-watcher"
RUNNER_DIR = Path("/opt/github-runners") / ACCOUNT
TOOLS_DIR = Path("/opt/whois-watcher-ci")
DOCKER_VERSION = "29.10.1"
REPOSITORY = "nmetluk/whois-watcher"
LABEL = "whois-watcher-ci"


def checked(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
    """Never include argv in exceptions: runner config argv contains a token."""
    result = subprocess.run(args, text=True, **kwargs)
    if result.returncode:
        raise RuntimeError(f"{Path(args[0]).name} failed (exit {result.returncode})")
    return result


def unpack(url: str, destination: Path, checksum: str | None = None) -> None:
    """Download trusted HTTPS artifacts; reject path traversal during extraction."""
    with tempfile.TemporaryDirectory(prefix="ww-ci-") as temporary:
        archive = Path(temporary) / "archive.tgz"
        with urllib.request.urlopen(url, timeout=120) as response, archive.open("wb") as out:
            shutil.copyfileobj(response, out)
        if checksum and hashlib.sha256(archive.read_bytes()).hexdigest() != checksum:
            raise RuntimeError("Runner archive checksum mismatch")
        destination.mkdir(parents=True, exist_ok=True)
        with tarfile.open(archive) as source:
            source.extractall(destination, filter="data")


def provision_remote(payload: dict[str, Any]) -> None:
    import pwd
    import socket

    if os.geteuid() != 0 or sys.platform != "linux":
        raise RuntimeError("Remote provisioning requires root on Ubuntu Linux")
    service = (
        "actions.runner.nmetluk-whois-watcher."
        + socket.gethostname().split(".")[0]
        + "-whois-watcher.service"
    )
    registration = RUNNER_DIR / ".runner"
    if registration.exists():
        current = json.loads(registration.read_text(encoding="utf-8-sig"))
        if current.get("gitHubUrl", "").rstrip("/") != f"https://github.com/{REPOSITORY}":
            raise RuntimeError("Existing runner belongs to another repository")
        # Never execute or overwrite an existing job user's scripts as root.
        checked(["systemctl", "is-active", service])
        return
    if RUNNER_DIR.exists():
        raise RuntimeError("Incomplete runner installation: inspect it manually before retrying")
    for binary in ("newuidmap", "newgidmap", "dbus-daemon", "iptables", "curl", "git"):
        if not shutil.which(binary):
            raise RuntimeError(f"Install prerequisite first: {binary}")
    try:
        account = pwd.getpwnam(ACCOUNT)
    except KeyError:
        checked(["useradd", "--create-home", "--shell", "/usr/sbin/nologin", ACCOUNT])
        account = pwd.getpwnam(ACCOUNT)
    account_home = Path(account.pw_dir)
    if account_home != Path("/home") / ACCOUNT or account.pw_uid == 0:
        raise RuntimeError("Unexpected existing account configuration")
    if (
        subprocess.run(
            ["runuser", "-u", ACCOUNT, "--", "sudo", "-n", "true"], capture_output=True
        ).returncode
        == 0
    ):
        raise RuntimeError("Runner account must not have sudo permissions")
    account_home.chmod(0o700)
    for mapping in ("/etc/subuid", "/etc/subgid"):
        ranges = [line.split(":") for line in Path(mapping).read_text().splitlines()]
        if not any(row[0] == ACCOUNT and int(row[2]) >= 65536 for row in ranges):
            raise RuntimeError(f"Allocate a unique subordinate ID range in {mapping}")

    runtime = f"/run/user/{account.pw_uid}"
    user_env = [
        "runuser",
        "-u",
        ACCOUNT,
        "--",
        "env",
        f"HOME={account_home}",
        f"XDG_RUNTIME_DIR={runtime}",
        f"DBUS_SESSION_BUS_ADDRESS=unix:path={runtime}/bus",
        f"PATH={TOOLS_DIR}/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
        f"DOCKER_HOST=unix://{runtime}/docker.sock",
    ]
    checked(["loginctl", "enable-linger", ACCOUNT])
    checked(["systemctl", "start", f"user@{account.pw_uid}.service"])

    binaries = TOOLS_DIR / "bin"
    if not (binaries / "dockerd").exists():
        with tempfile.TemporaryDirectory(prefix="ww-docker-") as temporary:
            extracted = Path(temporary)
            for package in ("docker", "docker-rootless-extras"):
                unpack(
                    f"https://download.docker.com/linux/static/stable/x86_64/"
                    f"{package}-{DOCKER_VERSION}.tgz",
                    extracted,
                )
            binaries.mkdir(parents=True, exist_ok=True)
            for directory in extracted.iterdir():
                for binary in directory.iterdir():
                    shutil.copy2(binary, binaries / binary.name)
    # Scoped permission for this root-owned rootlesskit binary on Ubuntu 24.04.
    # Do not disable AppArmor or the host's user-namespace restrictions.
    profile = Path("/etc/apparmor.d/whois-watcher-rootlesskit")
    profile.write_text(
        "abi <abi/4.0>,\ninclude <tunables/global>\n"
        f"profile whois-watcher-rootlesskit {binaries}/rootlesskit flags=(unconfined) {{\n"
        "  userns,\n}\n"
    )
    checked(["apparmor_parser", "-r", str(profile)])
    config_dir = account_home / ".config/docker"
    config_dir.mkdir(parents=True, exist_ok=True)
    daemon_config = config_dir / "daemon.json"
    if not daemon_config.exists():
        daemon_config.write_text(
            json.dumps(
                {
                    "ip": "127.0.0.1",
                    "log-driver": "local",
                    "log-opts": {"max-size": "10m", "max-file": "3"},
                }
            )
            + "\n"
        )
    checked(["chown", "-R", f"{ACCOUNT}:{ACCOUNT}", str(account_home / ".config")])
    checked([*user_env, str(binaries / "dockerd-rootless-setuptool.sh"), "install"])
    checked([*user_env, "systemctl", "--user", "enable", "--now", "docker.service"])
    security = checked(
        [*user_env, "docker", "info", "--format", "{{json .SecurityOptions}}"], capture_output=True
    ).stdout
    if "rootless" not in security:
        raise RuntimeError("Docker is not rootless")

    RUNNER_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    artifact = payload["artifact"]
    unpack(artifact["download_url"], RUNNER_DIR, artifact["sha256_checksum"])
    checked(["chown", "-R", f"{ACCOUNT}:{ACCOUNT}", str(RUNNER_DIR)])
    checked(
        [
            *user_env,
            str(RUNNER_DIR / "config.sh"),
            "--unattended",
            "--url",
            f"https://github.com/{REPOSITORY}",
            "--token",
            payload["token"],
            "--labels",
            LABEL + "," + socket.gethostname().split(".")[0],
            "--name",
            socket.gethostname().split(".")[0] + "-whois-watcher",
            "--work",
            "_work",
        ],
        cwd=RUNNER_DIR,
    )
    (RUNNER_DIR / ".path").write_text(f"{binaries}:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin\n")
    (RUNNER_DIR / ".env").write_text(
        f"DOCKER_HOST=unix://{runtime}/docker.sock\n" f"XDG_RUNTIME_DIR={runtime}\n"
    )
    checked(["chown", f"{ACCOUNT}:{ACCOUNT}", str(RUNNER_DIR / ".path"), str(RUNNER_DIR / ".env")])
    shutil.copy2(RUNNER_DIR / "bin/runsvc.sh", RUNNER_DIR / "runsvc.sh")
    checked(["chown", f"{ACCOUNT}:{ACCOUNT}", str(RUNNER_DIR / "runsvc.sh")])
    # Write a root-owned unit directly. svc.sh is writable by jobs and must
    # never be executed as root when repairing/re-running provisioning.
    (Path("/etc/systemd/system") / service).write_text(
        "[Unit]\nDescription=Whois Watcher GitHub Actions runner\n"
        f"After=network-online.target user@{account.pw_uid}.service\n"
        "[Service]\n"
        f"User={ACCOUNT}\nWorkingDirectory={RUNNER_DIR}\nExecStart={RUNNER_DIR}/runsvc.sh\n"
        "KillMode=control-group\nKillSignal=SIGTERM\nTimeoutStopSec=5min\n"
        "Restart=on-failure\nRestartSec=10\n"
        "[Install]\nWantedBy=multi-user.target\n"
    )
    override = Path("/etc/systemd/system") / f"{service}.d"
    override.mkdir(exist_ok=True)
    (override / "isolation.conf").write_text(
        "[Unit]\n"
        f"After=user@{account.pw_uid}.service\n"
        "[Service]\nUMask=0077\nCPUQuota=200%\nMemoryMax=6G\nTasksMax=2048\n"
    )
    checked(["systemctl", "daemon-reload"])
    checked(["systemctl", "enable", "--now", service])
    checked(["systemctl", "is-active", service])
    # Pre-pull service images before routing jobs to this runner.
    for image in ("postgres:16", "redis:7"):
        checked([*user_env, "docker", "pull", image])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", help="SSH destination, e.g. root@runner-alias")
    parser.add_argument("--jump", help="Optional SSH jump host/alias")
    parser.add_argument("--remote", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.remote:
        provision_remote(json.load(sys.stdin))
        return
    if not args.host or args.host.startswith("-") or (args.jump and args.jump.startswith("-")):
        parser.error("--host is required; SSH destinations must not start with '-'")
    if not re.fullmatch(r"[A-Za-z0-9_.@:\[\]-]+", args.host):
        parser.error("Use a plain SSH hostname, IP address or alias")
    downloads = json.loads(
        checked(
            ["gh", "api", f"repos/{REPOSITORY}/actions/runners/downloads"],
            capture_output=True,
        ).stdout
    )
    artifact = next(
        item for item in downloads if item["os"] == "linux" and item["architecture"] == "x64"
    )
    token = json.loads(
        checked(
            [
                "gh",
                "api",
                "--method",
                "POST",
                f"repos/{REPOSITORY}/actions/runners/registration-token",
            ],
            capture_output=True,
        ).stdout
    )["token"]
    ssh = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15"]
    if args.jump:
        ssh.extend(["-J", args.jump])
    ssh.extend([args.host, "python3 -c " + shlex.quote(Path(__file__).read_text()) + " --remote"])
    checked(ssh, input=json.dumps({"artifact": artifact, "token": token}))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError) as exc:
        sys.exit(str(exc))
