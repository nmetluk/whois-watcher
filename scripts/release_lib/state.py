"""Durable target ownership. Timeouts never turn a live child into a stale lock."""

from __future__ import annotations

import dataclasses
import os
import re
import stat
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

from scripts.release_lib.bundle import Bundle
from scripts.release_lib.contracts import (
    Backup,
    Manifest,
    Payload,
    Plan,
    Record,
    ReleaseError,
    canonical,
    hash_value,
    load_json,
    require,
)

State = Literal[
    "PREPARED",
    "STAGED",
    "INGRESS_CLOSED",
    "OLD_STOPPED",
    "SCHEMA_READY",
    "WRITERS_READY",
    "BACKEND_READY",
    "ENTRY_ACTIVE",
    "VERIFIED",
    "ACTIVE",
    "HOLD",
    "ROLLED_BACK",
]
Action = Literal[
    "stage",
    "gate_on",
    "stop",
    "migrate",
    "reset",
    "workers",
    "bot",
    "static",
    "smoke",
    "gate_off",
    "rollback",
]


def atomic(path: Path, value: object, mode: int = 0o600) -> None:
    require(
        path.parent.is_dir() and not path.parent.is_symlink() and not path.is_symlink(),
        "unsafe_state",
    )
    temp = path.parent / ("." + path.name + "-" + uuid.uuid4().hex)
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(canonical(value))
            out.flush()
            os.fsync(out.fileno())
        os.replace(temp, path)
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        temp.unlink(missing_ok=True)


def secure_dir(path: Path) -> None:
    require(not path.is_symlink(), "unsafe_state")
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    require(path.is_dir() and path.stat().st_mode & 0o077 == 0, "state_permissions")
    if hasattr(os, "getuid"):
        require(path.stat().st_uid == os.getuid(), "state_owner")


def process_identity(pid: int) -> str | None:
    """Target Linux /proc starttime + boot ID; unknown is not proof of death."""
    try:
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        if fields[0] == "Z":
            return None
        return boot + ":" + fields[19]
    except FileNotFoundError:
        return None
    except (OSError, IndexError) as exc:
        raise ReleaseError("process_unknown") from exc


@dataclasses.dataclass(frozen=True)
class Child(Record):
    operation: str
    pid: int
    start: str
    container: str | None
    rc: int | None

    def validate(self) -> None:
        require(self.pid > 0 and bool(self.start) and ":" in self.start, "child_identity")
        require(bool(re.fullmatch(r"[a-zA-Z0-9_]{1,128}", self.operation)), "operation")
        require(self.rc is None or 0 <= self.rc <= 255, "child_rc")
        require(
            self.container is None or bool(re.fullmatch(r"[a-z][a-z0-9_-]{0,127}", self.container)),
            "child_container",
        )


@dataclasses.dataclass(frozen=True)
class Run(Record):
    format: Literal[1]
    id: str
    plan: Plan
    state: State
    sequence: int
    owner_pid: int
    owner_start: str
    action: Action | None
    children: tuple[Child, ...]
    original_backup: Backup
    renewals: tuple[Backup, ...]
    reset_confirmed: bool
    reset_required: bool
    error: str | None
    manifest: Manifest

    def validate(self) -> None:
        require(
            self.owner_pid > 0 and bool(self.owner_start) and ":" in self.owner_start,
            "owner_identity",
        )
        require(len(self.id) == 32 and all(c in "0123456789abcdef" for c in self.id), "run_id")
        require(self.original_backup.plan == self.plan.identity, "original_backup_binding")
        require(
            all(b.plan == self.plan.identity and b.run == self.id for b in self.renewals),
            "renewal_binding",
        )
        require(self.original_backup.run == self.id, "run_backup_binding")
        require(
            self.manifest.release == self.plan.release
            and self.manifest.runtime_identity == self.plan.runtime_identity,
            "run_artifact",
        )


@dataclasses.dataclass(frozen=True)
class Current(Record):
    format: Literal[1]
    target: str
    release: str
    inventory: str
    tainted: bool
    active_run: str | None

    def validate(self) -> None:
        hash_value(self.release)
        hash_value(self.inventory)
        require(bool(self.target), "target")
        require(
            self.active_run is None or bool(re.fullmatch(r"[0-9a-f]{32}", self.active_run)),
            "run_id",
        )


class Store:
    def __init__(self, root: Path) -> None:
        self.root = root
        secure_dir(root)
        self.runs = root / "runs"
        secure_dir(self.runs)

    @contextmanager
    def exclusive(self) -> Iterator[None]:
        """Serialize Linux target controllers on one persistent, never-unlinked inode.

        The durable run lock still records uncertainty and live children. This fd
        only makes its validation/ownership transfer atomic between contenders.
        """
        with file_guard(self.root, "ownership.guard", "release_busy"):
            yield

    def current(self) -> Current:
        require((self.root / "current.json").exists(), "unmanaged_target")
        return Current.read(load_json(self.root / "current.json"))

    def manifest(self, release: str) -> Manifest:
        hash_value(release)
        path = self.root / "bundles" / release[7:]
        require(path.is_dir() and not path.is_symlink(), "stored_release_path")
        value = Manifest.read(load_json(path / "manifest.json"))
        require(value.release == release, "stored_release_identity")
        return value

    def bundle(self, release: str) -> Bundle:
        manifest = self.manifest(release)
        value = Bundle.open(self.root / "bundles" / release[7:])
        require(value.manifest == manifest, "stored_release_identity")
        return value

    def retained_contracts(self, candidate: Payload) -> None:
        # Staged/rolled-back chunks can still be used by an open old WebView.
        # Current alone cannot describe this append-only history. Read only
        # bounded sealed manifests, never rehash every historical OCI archive.
        folder = self.root / "bundles"
        require(folder.is_dir() and not folder.is_symlink(), "stored_release_path")
        for number, path in enumerate(folder.iterdir()):
            require(number < 4096, "stored_release_cap")
            require(bool(re.fullmatch(r"[0-9a-f]{64}", path.name)), "stored_release_path")
            candidate.retains(self.manifest("sha256:" + path.name).payload)

    def update_current(self, current: Current) -> None:
        atomic(self.root / "current.json", current.data())

    def path(self, run: str) -> Path:
        require(len(run) == 32 and all(c in "0123456789abcdef" for c in run), "run_id")
        return self.runs / (run + ".json")

    def read(self, run: str) -> Run:
        return Run.read(load_json(self.path(run)))

    def save(self, run: Run) -> Run:
        run.validate()
        atomic(self.path(run.id), run.data())
        return run

    def acquire(self, run: str) -> None:
        lock = self.root / "lock"
        try:
            lock.mkdir(mode=0o700)
        except FileExistsError as exc:
            raise ReleaseError("release_busy") from exc
        try:
            identity = process_identity(os.getpid())
            require(identity is not None, "owner_unknown")
            atomic(lock / "owner.json", {"run": run, "pid": os.getpid(), "start": identity})
        except BaseException:
            # Incomplete ownership stays visible; never silently take over it.
            raise

    def assert_recoverable(self, run: Run) -> None:
        owner = load_json(self.root / "lock/owner.json")
        require(
            isinstance(owner, dict)
            and set(owner) == {"run", "pid", "start"}
            and owner["run"] == run.id
            and (isinstance(owner["pid"], int) and not isinstance(owner["pid"], bool))
            and isinstance(owner["start"], str),
            "lock_evidence",
        )
        require(process_identity(owner["pid"]) != owner["start"], "owner_alive")
        for path in self.runs.glob(run.id + "-*.child.json"):
            child = Child.read(load_json(path))
            require(process_identity(child.pid) != child.start, "child_alive")
        # Docker children are checked by the native observer, not inferred from PID death.

    def release(self, run: Run) -> None:
        require(run.state in ("ACTIVE", "ROLLED_BACK") and run.action is None, "unfinished_run")
        current = self.current()
        require(current.active_run == run.id, "current_run")
        self.update_current(dataclasses.replace(current, active_run=None))
        (self.root / "lock/owner.json").unlink()
        (self.root / "lock").rmdir()

    def advance(self, run: Run, state: State, **changes: object) -> Run:
        return self.save(
            dataclasses.replace(run, state=state, sequence=run.sequence + 1, **changes)
        )


def sync_directory(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def gate(path: Path, closed: bool) -> None:
    require(
        path.parent.is_dir()
        and not path.parent.is_symlink()
        and path.parent.stat().st_mode & 0o022 == 0
        and not path.is_symlink(),
        "gate_permissions",
    )
    if closed:
        temp = path.parent / (".closed-" + uuid.uuid4().hex)
        fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        os.fsync(fd)
        os.close(fd)
        os.replace(temp, path)
    else:
        path.unlink()
    sync_directory(path.parent)


def atomic_bytes(path: Path, value: bytes, mode: int = 0o600) -> None:
    require(
        path.parent.is_dir() and not path.parent.is_symlink() and not path.is_symlink(),
        "unsafe_state",
    )
    temporary = path.parent / ("." + path.name + "-" + uuid.uuid4().hex)
    fd = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY, mode)
    try:
        with os.fdopen(fd, "wb") as output:
            output.write(value)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
        sync_directory(path.parent)
    finally:
        temporary.unlink(missing_ok=True)


@contextmanager
def file_guard(root: Path, filename: str, busy_code: str) -> Iterator[None]:
    """Persistent exact-inode exclusion, also used by the ordinary backup owner."""
    import fcntl

    require(bool(re.fullmatch(r"[a-z_.-]{1,64}", filename)), "ownership_guard_name")
    require(bool(re.fullmatch(r"[a-z_]{1,64}", busy_code)), "ownership_guard_code")
    path = root / filename
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:

        def validate() -> None:
            observed = os.fstat(fd)
            named = path.lstat()
            require(
                stat.S_ISREG(observed.st_mode)
                and observed.st_nlink == 1
                and stat.S_IMODE(observed.st_mode) == 0o600
                and observed.st_uid == os.getuid()
                and (observed.st_dev, observed.st_ino) == (named.st_dev, named.st_ino),
                "ownership_guard_unsafe",
            )

        validate()
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ReleaseError(busy_code) from exc
        validate()
        yield
    finally:
        # Closing the exact owned fd releases exclusion, including cancellation.
        # Never unlink: another process may already have this inode open.
        os.close(fd)
