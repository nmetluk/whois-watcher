"""Approved Q114-01 job-local CLI bootstrap; no daemon/builder/provisioner changes."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

URL = "https://github.com/docker/buildx/releases/download/v0.39.1/buildx-v0.39.1.linux-amd64"
EXPECTED = "903090816da68f8bc1a2ff5346dd163a5adacfce4548d003c75df42cd47a9bf4"
SIZE = 68296864
CAP = 80 * 1024 * 1024


def command(args: list[str], env: dict[str, str]) -> str:
    return subprocess.run(
        args, env=env, check=True, capture_output=True, text=True, timeout=30
    ).stdout.strip()


def download(path: Path) -> None:
    started = time.monotonic()
    count = 0
    value = hashlib.sha256()
    with urllib.request.urlopen(URL, timeout=120) as source, path.open("xb") as output:
        while chunk := source.read(1024 * 1024):
            count += len(chunk)
            if count > CAP or time.monotonic() - started > 120:
                raise ValueError("buildx_download_bound")
            output.write(chunk)
            value.update(chunk)
    if count != SIZE or value.hexdigest() != EXPECTED:
        raise ValueError("buildx_checksum")
    path.chmod(0o700)


@contextmanager
def plugin() -> Iterator[dict[str, str]]:
    if sys.platform != "linux" or platform.machine() not in ("x86_64", "amd64"):
        raise ValueError("buildx_job_platform")
    original = os.environ.copy()
    context = original.get("DOCKER_CONTEXT")
    if context:
        host = json.loads(
            command(
                [
                    "docker",
                    "context",
                    "inspect",
                    context,
                    "--format",
                    "{{json .Endpoints.docker.Host}}",
                ],
                original,
            )
        )
    elif original.get("DOCKER_HOST"):
        host = original["DOCKER_HOST"]
    else:
        host = json.loads(
            command(
                ["docker", "context", "inspect", "--format", "{{json .Endpoints.docker.Host}}"],
                original,
            )
        )
    if not isinstance(host, str) or not host.startswith("unix://"):
        raise ValueError("ci_daemon_not_local")
    before = command(["docker", "info", "--format", "{{.ID}}"], original)
    # Readonly prerequisite facts even when existing Compose is missing.
    kit = shutil.which("rootlesskit", path=original.get("PATH"))
    if kit:
        print("Existing RootlessKit:", command([kit, "--version"], original), flush=True)
        print("RootlessKit SHA256:", hashlib.sha256(Path(kit).read_bytes()).hexdigest(), flush=True)
    for helper in ("gvproxy", "vpnkit", "slirp4netns", "newuidmap", "newgidmap"):
        path = shutil.which(helper, path=original.get("PATH"))
        print("Existing helper", helper, "present" if path else "absent", flush=True)
    print(
        "Daemon driver:",
        command(["docker", "info", "--format", "{{json .DriverStatus}}"], original),
        flush=True,
    )
    print(
        "Daemon security:",
        command(["docker", "info", "--format", "{{json .SecurityOptions}}"], original),
        flush=True,
    )
    try:
        compose_version = command(["docker", "compose", "version", "--short"], original)
    except subprocess.CalledProcessError as exc:
        print("Compose version failure:", exc.stderr[:1000], flush=True)
        raise

    plugins = json.loads(
        command(["docker", "info", "--format", "{{json .ClientInfo.Plugins}}"], original)
    )
    compose = next((p.get("Path") for p in plugins if p.get("Name") == "compose"), None)
    if not isinstance(compose, str) or not Path(compose).is_file():
        raise ValueError("existing_compose_path_unknown")
    with tempfile.TemporaryDirectory(
        prefix="ww-release-cli-", dir=original.get("RUNNER_TEMP")
    ) as temporary:
        config = Path(temporary)
        folder = config / "cli-plugins"
        folder.mkdir(mode=0o700)
        download(folder / "docker-buildx")
        (folder / "docker-compose").symlink_to(Path(compose).resolve())
        env = original.copy()
        env.pop("DOCKER_CONTEXT", None)
        env["DOCKER_HOST"] = host
        env["DOCKER_CONFIG"] = str(config)
        after = command(["docker", "info", "--format", "{{.ID}}"], env)
        if not before or before != after:
            raise ValueError("ci_daemon_changed")
        if command(["docker", "compose", "version", "--short"], env) != compose_version:
            raise ValueError("ci_compose_changed")
        version = command(["docker", "buildx", "version"], env)
        if "v0.39.1 " not in version:
            raise ValueError("ci_buildx_version")
        print("Pinned Buildx0.39.1 verified; daemon and existing Compose unchanged", flush=True)
        # Readonly prerequisite evidence for Q114-02; never launch another builder.
        kit = shutil.which("rootlesskit", path=original.get("PATH"))
        if kit:
            print("Existing RootlessKit:", command([kit, "--version"], original), flush=True)
            print(
                "RootlessKit SHA256:",
                hashlib.sha256(Path(kit).read_bytes()).hexdigest(),
                flush=True,
            )
        print(
            "Daemon driver:",
            command(["docker", "info", "--format", "{{json .DriverStatus}}"], env),
            flush=True,
        )
        yield env


def main() -> int:
    def interrupted(signum: int, frame: object) -> None:
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupted)
    with plugin() as env:
        process = subprocess.Popen([sys.executable, "-m", "pytest", "tests/release", "-v"], env=env)
        try:
            return process.wait()
        except BaseException:
            process.terminate()
            try:
                process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            raise


if __name__ == "__main__":
    raise SystemExit(main())
