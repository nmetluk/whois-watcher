"""Approved Q114-01/02 bounded job-private tooling; never used by shipping CLI."""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import platform
import select
import shutil
import signal
import stat
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.request
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

if __package__:
    from . import release_tool_artifacts as artifacts
else:
    import release_tool_artifacts as artifacts

BUILDX = (
    "https://github.com/docker/buildx/releases/download/v0.39.1/buildx-v0.39.1.linux-amd64",
    68296864,
    "903090816da68f8bc1a2ff5346dd163a5adacfce4548d003c75df42cd47a9bf4",
    80,
)
BUILDKIT = (
    "https://github.com/moby/buildkit/releases/download/v0.35.2/buildkit-v0.35.2.linux-amd64.tar.gz",
    94665900,
    "4c4f173e211d644cc02b04f6af5701d570888edcc28509e2b2835fa1cff49b67",
    128,
)
COMPOSE = (
    "https://github.com/docker/compose/releases/download/v5.8.1/docker-compose-linux-x86_64",
    33692701,
    "cf2713394ca63900da5d00e0be12045634cea93a504e1ab2f2ae24eed7f2d359",
    64,
)
TOOL_DOWNLOAD_SECONDS = 180  # Q127-01; extraction remains independently bounded at120s.

BUILDKIT_PROGRESS_SECONDS = 20
BUILDKIT_PROGRESS_BYTES = 8 * 1024**2
BUILDKIT_RETRY_MIN_SECONDS = 120

KIT_HASH = "9a7693963bf3f3e8b77a6077ede843f7b6d77a5cad2d6cf35da116731d440aeb"


def _alarm_error(reason: str) -> TimeoutError:
    error = TimeoutError(reason)
    error.release_alarm = reason
    return error


def _alarm_reason(error: BaseException) -> str | None:
    return getattr(error, "release_alarm", None) if type(error) is TimeoutError else None


class Cancellation:
    """One entry-owned cancellation, deferred through bounded owned cleanup."""

    def __init__(self) -> None:
        self.cleaning = False
        self.requested = False

    def interrupted(self, signum: int, frame: object) -> None:
        self.requested = True
        if not self.cleaning:
            self.cleaning = True
            raise KeyboardInterrupt


@contextmanager
def cancellation_signals() -> Iterator[Cancellation]:
    owner = Cancellation()
    previous = {}
    failed = False
    try:
        for number in (signal.SIGINT, signal.SIGTERM):
            previous[number] = signal.signal(number, owner.interrupted)
        try:
            yield owner
        except BaseException:
            failed = True
            raise
    finally:
        for number, handler in previous.items():
            signal.signal(number, handler)
        # A first signal during normal cleanup is deferred, never success.
        if owner.requested and not failed:
            raise KeyboardInterrupt


@contextmanager
def cleanup_phase(cancellation: Cancellation) -> Iterator[None]:
    try:
        yield
    finally:
        cancellation.cleaning = True


@contextmanager
def work_budget(seconds: float = 55 * 60):
    # Q114-12: nominal5min difference from60min hard limit. Earlier runner setup
    # consumes part of that reserve; report actual lifecycle times, not a minimum.
    print("Release work controller started:", datetime.now(UTC).isoformat(), flush=True)

    def expired(signum: int, frame: object) -> None:
        print("Release work deadline signal:", datetime.now(UTC).isoformat(), flush=True)
        raise _alarm_error("ci_work_deadline")

    main_thread = threading.main_thread().ident
    if main_thread is None:
        raise ValueError("ci_main_thread")
    previous = signal.signal(signal.SIGUSR1, expired)
    timer = threading.Timer(seconds, lambda: signal.pthread_kill(main_thread, signal.SIGUSR1))
    timer.daemon = True
    timer.start()
    try:
        yield timer
    finally:
        timer.cancel()
        timer.join(timeout=1)
        signal.signal(signal.SIGUSR1, previous)
        print("Release work controller exited:", datetime.now(UTC).isoformat(), flush=True)


def command(args: list[str], env: dict[str, str]) -> str:
    return subprocess.run(
        args, env=env, check=True, capture_output=True, text=True, timeout=30
    ).stdout.strip()


def download(
    path: Path,
    asset: artifacts.Asset,
    *,
    delivery: artifacts.ArtifactDelivery | None = None,
    executable: bool = True,
) -> None:
    url, size, expected, mib = asset
    started = time.monotonic()
    total = 0
    cap = mib * 1024**2
    is_buildkit = url == BUILDKIT[0]
    attempt = 1
    count = 0

    def elapsed() -> float:
        return time.monotonic() - started

    def remaining() -> float:
        seconds = TOOL_DOWNLOAD_SECONDS - elapsed()
        if seconds <= 0:
            raise _alarm_error("tool_download_deadline")
        return seconds

    def can_retry() -> bool:
        return (
            is_buildkit
            and attempt == 1
            and TOOL_DOWNLOAD_SECONDS - elapsed() >= BUILDKIT_RETRY_MIN_SECONDS
            and cap - total >= size
        )

    def observe(kind: str, category: str | None = None) -> None:
        record = {
            "tool": label,
            "bytes_returned": count,
            "expected_bytes": size,
            "elapsed_seconds": round(elapsed(), 3),
        }
        if is_buildkit:
            record.update(attempt=attempt, total_bytes_returned=total)
        if category is not None:
            record.update(stage=stage, category=category)
        # A broken diagnostic stream is optional; the controller alarms are not.
        try:
            print(
                "Tool download " + kind + ": " + json.dumps(record, separators=(",", ":")),
                flush=True,
            )
        except Exception as error:
            if _alarm_reason(error) is not None:
                raise

    def verified() -> None:
        nonlocal stage
        stage = "checksum"
        if count != size or value.hexdigest() != expected:
            raise ValueError("tool_checksum")
        stage = "permissions"
        if delivery is not None:
            remaining()
        path.chmod(0o700 if executable else 0o600)
        observe("verified")

    alarm_code = "tool_download_deadline"

    def alarm(signum: int, frame: object) -> None:
        raise _alarm_error(alarm_code)

    previous = signal.signal(signal.SIGALRM, alarm)
    if signal.getitimer(signal.ITIMER_REAL)[0] != 0:
        signal.signal(signal.SIGALRM, previous)
        raise ValueError("unexpected_existing_timer")
    label = next(
        (
            name
            for name, spec in (("buildx", BUILDX), ("buildkit", BUILDKIT), ("compose", COMPOSE))
            if url == spec[0]
        ),
        "unknown",  # Fixed sentinel for synthetic/unrecognized specs; never a caller string.
    )
    stage = "open"
    try:
        try:
            if delivery is None:
                signal.setitimer(signal.ITIMER_REAL, TOOL_DOWNLOAD_SECONDS)
            else:
                if delivery.unresolved:
                    # Arm the earlier subdeadline, then only the remainder of the
                    # original file window. Neither lookup nor transfer buys more time.
                    alarm_code = "artifact_lookup_deadline"
                    signal.setitimer(
                        signal.ITIMER_REAL, artifacts._until(started + artifacts.LOOKUP_SECONDS)
                    )
                    delivery.select(started, remaining)
                    alarm_code = "tool_download_deadline"
                signal.setitimer(signal.ITIMER_REAL, remaining())
                if delivery.get(path, asset, started, remaining):
                    return
            while True:
                count = 0
                value = hashlib.sha256()
                assessed = False
                retry = None
                stage = "open"
                with urllib.request.urlopen(url, timeout=30) as source, path.open("xb") as output:
                    own = os.fstat(output.fileno())
                    while True:
                        stage = "read"
                        try:
                            chunk = source.read(min(1024 * 1024, cap - total + 1))
                        except TimeoutError as error:
                            # Socket timeout only. Both controller alarms bypass retry.
                            if _alarm_reason(error) is not None or not can_retry():
                                raise
                            retry = "read_timeout"
                            break
                        # Count returned application bytes, including any discarded attempt.
                        count += len(chunk)
                        total += len(chunk)
                        stage = "bounds"
                        if total > cap or elapsed() > TOOL_DOWNLOAD_SECONDS:
                            raise ValueError(
                                f"tool_download_bound bytes={total} elapsed={elapsed():.2f}"
                            )
                        if not chunk:
                            break
                        if is_buildkit and count > size:
                            raise ValueError("tool_checksum")
                        if (
                            is_buildkit
                            and attempt == 1
                            and not assessed
                            and elapsed() >= BUILDKIT_PROGRESS_SECONDS
                        ):
                            assessed = True
                            if count < min(size, BUILDKIT_PROGRESS_BYTES) and can_retry():
                                retry = "slow_progress"
                                break
                        stage = "write"
                        output.write(chunk)
                        value.update(chunk)
                if retry is None:
                    break
                observe("retry", retry)
                stage = "retry_cleanup"
                current = path.lstat()
                if (current.st_dev, current.st_ino) != (own.st_dev, own.st_ino):
                    raise ValueError("tool_download_partial_identity")
                path.unlink()
                stage = "retry_budget"
                if not can_retry():
                    raise TimeoutError("tool_download_retry_budget")
                attempt = 2
            if delivery is not None:
                verified()
                return
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous)
        verified()
    except BaseException as exc:
        category = next(
            (
                name
                for kind, name in (
                    (KeyboardInterrupt, "cancelled"),
                    (TimeoutError, "timeout"),
                    (OSError, "io"),
                    (ValueError, "validation"),
                )
                if isinstance(exc, kind)
            ),
            "unexpected",
        )
        if is_buildkit and _alarm_reason(exc) == "tool_download_deadline":
            category = "download_deadline"
        elif is_buildkit and _alarm_reason(exc) == "ci_work_deadline":
            category = "work_deadline"
        elif is_buildkit and stage == "read" and isinstance(exc, TimeoutError):
            category = "read_timeout"
        observe("failure", category)
        raise


class ExpandedReader:
    def __init__(self, source, limit=512 * 1024**2):
        self.source, self.remaining = source, limit
        self.started = time.monotonic()

    def read(self, size):
        if size < 0 or size > self.remaining or time.monotonic() - self.started > 120:
            raise ValueError("tool_archive_expansion")
        value = self.source.read(size)
        self.remaining -= len(value)
        return value


def extract(path: Path, folder: Path) -> None:
    selected = {"bin/buildkitd", "bin/buildctl", "bin/buildkit-runc"}
    seen: set[str] = set()
    expanded = 0
    started = time.monotonic()
    with (
        gzip.open(path, "rb") as compressed,
        tarfile.open(fileobj=ExpandedReader(compressed), mode="r|") as archive,
    ):
        for index, member in enumerate(archive):
            parts = member.name.rstrip("/").split("/")
            if (
                index >= 256
                or time.monotonic() - started > 120
                or member.name.startswith("/")
                or any(p in ("", ".", "..") for p in parts)
                or member.name in seen
                or not (member.isfile() or member.isdir())
            ):
                raise ValueError("tool_archive_member")
            seen.add(member.name)
            expanded += member.size
            if expanded > 512 * 1024**2 or member.size < 0:
                raise ValueError("tool_archive_expansion")
            if member.name in selected:
                with archive.extractfile(member) as source, (folder / parts[-1]).open("xb") as out:
                    shutil.copyfileobj(source, out, length=1024 * 1024)
                (folder / parts[-1]).chmod(0o700)
    if not selected <= seen:
        raise ValueError("tool_archive_missing")


def compose_missing(error: subprocess.CalledProcessError) -> bool:
    # CLI version is local; these exact errors denote absent/unsupported CLI.
    message = error.stderr.lower()
    return error.returncode in (1, 125) and any(
        value in message
        for value in (
            "unknown flag: --short",
            "'compose' is not a docker command",
            "unknown command: docker compose",
            'unknown command "compose"',
            "docker: unknown command: docker compose",
        )
    )


def protected_helper(name: str, env: dict[str, str]) -> Path:
    found = shutil.which(name, path=env.get("PATH"))
    if found is None:
        raise ValueError("missing_prerequisite_" + name)
    path = Path(found).resolve()
    for component in (path, *path.parents):
        mode = component.stat()
        if mode.st_uid != 0 or mode.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
            raise ValueError("unprotected_prerequisite_" + name)
    return path


def child_environment(root: Path, original: dict[str, str]) -> dict[str, str]:
    env = {
        "PATH": str(root / "bin") + ":" + original.get("PATH", "/usr/bin:/bin"),
        "HOME": str(root / "home"),
        "XDG_RUNTIME_DIR": str(root / "runtime"),
        "TMPDIR": str(root / "tmp"),
        "LANG": "C.UTF-8",
    }
    if "RUNNER_TRACKING_ID" in original:
        env["RUNNER_TRACKING_ID"] = original["RUNNER_TRACKING_ID"]
    return env


def signal_owned(fd: int, sig: int) -> None:
    if not select.select([fd], [], [], 0)[0]:
        signal.pidfd_send_signal(fd, sig)


@contextmanager
def builder(
    root: Path,
    env: dict[str, str],
    cancellation: Cancellation,
    *,
    delivery: artifacts.ArtifactDelivery | None = None,
) -> Iterator[dict[str, str]]:
    kit = protected_helper("rootlesskit", env)
    if (
        "3.3.0" not in command([str(kit), "--version"], env)
        or hashlib.sha256(kit.read_bytes()).hexdigest() != KIT_HASH
    ):
        raise ValueError("rootlesskit_identity")
    for helper in ("slirp4netns", "newuidmap", "newgidmap"):
        path = protected_helper(helper, env)
        print(
            "Existing prerequisite:",
            helper,
            hashlib.sha256(path.read_bytes()).hexdigest(),
            flush=True,
        )
    command([str(protected_helper("slirp4netns", env)), "--version"], env)
    for name in ("bin", "home", "runtime", "tmp"):
        (root / name).mkdir(mode=0o700)
    download(root / "buildkit.tgz", BUILDKIT, delivery=delivery)
    extract(root / "buildkit.tgz", root / "bin")
    nonce = uuid.uuid4().hex
    config = {
        "nonce": nonce,
        "kit_hash": KIT_HASH,
        "parent_pidns": os.readlink("/proc/self/ns/pid"),
    }
    config.update(
        {"parent_" + n: os.readlink("/proc/self/ns/" + n) for n in ("user", "mnt", "net")}
    )
    (root / "namespace.json").write_text(json.dumps(config))
    child_env = child_environment(root, env)
    name = "ww-" + nonce
    argv = [
        str(kit),
        "--state-dir=" + str(root / "rootlesskit"),
        "--pidns",
        "--reaper=false",
        "--net=slirp4netns",
        "--copy-up=/etc",
        "--copy-up=/run",
        "--disable-host-loopback",
        sys.executable,
        str(Path(__file__).with_name("ci_buildkit_child.py").resolve()),
        str(root),
    ]
    with (root / "builder.log").open("w") as log:
        process = subprocess.Popen(
            argv,
            env=child_env,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            start_new_session=True,
        )
        fd = os.pidfd_open(process.pid)
        registered = False
        tracked = []
        try:
            until = time.monotonic() + 45
            while True:
                if process.poll() is not None:
                    raise ValueError(
                        "rootless_builder_exited: " + (root / "builder.log").read_text()[-6000:]
                    )
                if (root / "buildkit.sock").exists():
                    break
                if time.monotonic() >= until:
                    raise ValueError("rootless_builder_timeout")
                time.sleep(0.1)
            marker = json.loads((root / "namespace-ready.json").read_text())
            if marker["nonce"] != nonce or marker["pidns"] == config["parent_pidns"]:
                raise ValueError("namespace_ownership")
            command(
                [
                    "docker",
                    "buildx",
                    "create",
                    "--name",
                    name,
                    "--driver",
                    "remote",
                    "unix://" + str(root / "buildkit.sock"),
                ],
                env,
            )
            registered = True
            command(["docker", "buildx", "inspect", "--builder", name, "--bootstrap"], env)
            from ci_release_ownership import descendants

            tracked = descendants(process.pid)
            if len(tracked) < 2:
                raise ValueError("rootless_descendants_unobserved")
            yield dict(env, WW_RELEASE_BUILDER=name)
        finally:
            cancellation.cleaning = True
            from ci_release_ownership import alive, close, descendants, stop

            if process.poll() is None:
                more = descendants(process.pid)
                known = {(item.pid, item.start) for item in tracked}
                for item in more:
                    if (item.pid, item.start) in known:
                        os.close(item.fd)
                    else:
                        tracked.append(item)
            removal_error = None
            try:
                if registered:
                    command(["docker", "buildx", "rm", name], env)
            except Exception as exc:
                removal_error = exc
            (root / "stop").touch()
            try:
                process.wait(timeout=40)
            except subprocess.TimeoutExpired:
                signal_owned(fd, signal.SIGTERM)
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    signal_owned(fd, signal.SIGKILL)
                    process.wait(timeout=5)
            finally:
                os.close(fd)
            try:
                stop(tracked)
                if alive(tracked):
                    raise ValueError("owned_descendants_alive")
                print(
                    "Owned descendant exit proof:",
                    len(tracked),
                    "pidfd-bound processes exited",
                    flush=True,
                )
            finally:
                close(tracked)
            clean = root / "namespace-clean.json"
            if not clean.exists() or json.loads(clean.read_text()).get("nonce") != nonce:
                raise ValueError(
                    "rootless_cleanup_unconfirmed: " + (root / "builder.log").read_text()[-6000:]
                )
            with (root / "builder.log").open("rb") as diagnostic:
                diagnostic.seek(max(0, diagnostic.seek(0, 2) - 65536))
                print(
                    "Owned builder diagnostic tail:",
                    diagnostic.read(65536).decode(errors="replace"),
                    flush=True,
                )
            if removal_error is not None:
                raise removal_error
            # Original protected prerequisite must not have changed.
            if hashlib.sha256(kit.read_bytes()).hexdigest() != KIT_HASH:
                raise ValueError("rootlesskit_changed")


@contextmanager
def plugin(
    cancellation: Cancellation, *, delivery: artifacts.ArtifactDelivery | None = None
) -> Iterator[dict[str, str]]:
    if sys.platform != "linux" or platform.machine() not in ("x86_64", "amd64"):
        raise ValueError("ci_tool_platform")
    original = {key: os.environ[key] for key in os.environ if key != artifacts.TOKEN_ENV}
    context = original.get("DOCKER_CONTEXT")
    host = original.get("DOCKER_HOST")
    if context or not host:
        args = ["docker", "context", "inspect", *([context] if context else [])]
        host = json.loads(command([*args, "--format", "{{json .Endpoints.docker.Host}}"], original))
    if not isinstance(host, str) or not host.startswith("unix://"):
        raise ValueError("ci_daemon_not_local")
    before = command(["docker", "info", "--format", "{{.ID}}"], original)
    compose_version = None
    try:
        compose_version = command(["docker", "compose", "version", "--short"], original)
    except subprocess.CalledProcessError as exc:
        if not compose_missing(exc):
            raise
        print("Approved missing/unusable Compose replacement:", exc.stderr[:1000], flush=True)
    plugins = json.loads(
        command(["docker", "info", "--format", "{{json .ClientInfo.Plugins}}"], original)
    )
    compose = next((p.get("Path") for p in plugins if p.get("Name") == "compose"), None)
    if original.get("RUNNER_TEMP"):
        from ci_release_diagnostics import inspect

        inspect(Path(original["RUNNER_TEMP"]))
    with (
        tempfile.TemporaryDirectory(
            prefix="ww-release-", dir=original.get("RUNNER_TEMP")
        ) as temporary,
        cleanup_phase(cancellation),
    ):
        root = Path(temporary)
        config = root / "docker"
        folder = config / "cli-plugins"
        folder.mkdir(parents=True, mode=0o700)
        download(folder / "docker-buildx", BUILDX, delivery=delivery)
        if compose_version is None:
            download(folder / "docker-compose", COMPOSE, delivery=delivery)
        elif isinstance(compose, str) and Path(compose).is_file():
            (folder / "docker-compose").symlink_to(Path(compose).resolve())
        else:
            raise ValueError("existing_compose_path_unknown")
        env = original.copy()
        env.pop("DOCKER_CONTEXT", None)
        env.update(
            DOCKER_HOST=host, DOCKER_CONFIG=str(config), WW_RELEASE_JOB_UUID=uuid.uuid4().hex
        )
        if command(["docker", "info", "--format", "{{.ID}}"], env) != before:
            raise ValueError("ci_daemon_changed")
        version = command(["docker", "compose", "version", "--short"], env).lstrip("v")
        if version != (compose_version.lstrip("v") if compose_version else "5.8.1"):
            raise ValueError("ci_compose_changed")
        if "v0.39.1 " not in command(["docker", "buildx", "version"], env):
            raise ValueError("ci_buildx_version")
        targets = root / "sandboxes"
        targets.mkdir(mode=0o700)
        env["WW_RELEASE_TARGET_ROOT"] = str(targets)
        env["WW_RELEASE_TEST_ROOT"] = str(root / "pytest")
        env["WW_RELEASE_BUILD_LOG"] = str(root / "build-progress.log")
        with builder(root, env, cancellation, delivery=delivery) as built:
            yield built
        if command(["docker", "info", "--format", "{{.ID}}"], env) != before:
            raise ValueError("ci_daemon_changed")


def _tools() -> tuple[artifacts.Tool, ...]:
    return artifacts.toolset(BUILDX, BUILDKIT, COMPOSE)


def prepare_tools(path: Path) -> None:
    artifacts.producer_guard(os.environ)

    def download_bytes(path: Path, asset: artifacts.Asset) -> None:
        download(path, asset, executable=False)

    with cancellation_signals():
        artifacts.prepare(path, _tools(), download_bytes, seconds=TOOL_DOWNLOAD_SECONDS)
    print(artifacts.pinset(_tools()), flush=True)


def main() -> int:
    with cancellation_signals() as cancellation:
        if os.environ.get(artifacts.SWITCH_ENV) == "1":
            transport = artifacts.Transport(os.environ.pop(artifacts.TOKEN_ENV, ""))
            return run(cancellation, delivery=artifacts.ArtifactDelivery(_tools(), transport))
        return run(cancellation)


def run(cancellation: Cancellation, *, delivery: artifacts.ArtifactDelivery | None = None) -> int:
    configuration = (
        plugin(cancellation) if delivery is None else plugin(cancellation, delivery=delivery)
    )
    with work_budget() as budget, configuration as env:
        process = subprocess.Popen(
            [
                sys.executable,
                "-u",
                "-m",
                "pytest",
                "tests/release",
                "--capture=tee-sys",
                "-v",
                "-x",
                "-rP",
                "--basetemp",
                env["WW_RELEASE_TEST_ROOT"],
            ],
            env=env,
            start_new_session=True,
        )
        fd = os.pidfd_open(process.pid)
        tracked = []
        try:
            return process.wait()
        except BaseException:
            cancellation.cleaning = True
            from ci_release_ownership import descendants

            if process.poll() is None:
                tracked = descendants(process.pid)
            signal_owned(fd, signal.SIGTERM)
            try:
                process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                signal_owned(fd, signal.SIGKILL)
                process.wait(timeout=5)
            raise
        finally:
            cancellation.cleaning = True
            budget.cancel()
            print("Release owned cleanup started:", datetime.now(UTC).isoformat(), flush=True)
            log = Path(env["WW_RELEASE_BUILD_LOG"])
            if log.is_file():
                with log.open("rb") as diagnostic:
                    diagnostic.seek(max(0, diagnostic.seek(0, 2) - 65536))
                    print(
                        "Owned build diagnostic tail:",
                        diagnostic.read(65536).decode(errors="replace"),
                        flush=True,
                    )
            os.close(fd)
            from ci_release_cleanup import tiny
            from ci_release_ownership import close, stop

            try:
                stop(tracked)
            finally:
                close(tracked)
            try:
                tiny("ww-release-" + env["WW_RELEASE_JOB_UUID"] + "-oci", env)
            finally:
                sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
                from scripts.release_lib.sandbox_registry import reconcile

                target = Path(env["WW_RELEASE_TARGET_ROOT"]) / (
                    "sandbox-" + env["WW_RELEASE_JOB_UUID"]
                )
                if (target / "allocation.json").exists():
                    reconcile(target, env["WW_RELEASE_JOB_UUID"], env)
                    shutil.rmtree(target)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        raise SystemExit(main())
    if len(sys.argv) != 3 or sys.argv[1] != "--prepare-tools":
        raise SystemExit("release_entry_args")
    prepare_tools(Path(sys.argv[2]))
