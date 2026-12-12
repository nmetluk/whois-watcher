"""Versioned stdin framing; fixed OpenSSH agent command, no mutation replay."""

from __future__ import annotations

import dataclasses
import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from typing import BinaryIO, Literal

from scripts.release_lib.bundle import Bundle, file_hash
from scripts.release_lib.contracts import (
    MAX_JSON,
    Backup,
    Manifest,
    Plan,
    Record,
    ReleaseError,
    Verification,
    canonical,
    digest,
    hash_value,
    require,
    unique,
)
from scripts.release_lib.profile import Target


class OperationUnknownError(ReleaseError):
    def __init__(self, run: str, code: str) -> None:
        super().__init__(code)
        self.run = run


@dataclasses.dataclass(frozen=True)
class Planning(Record):
    manifest: Manifest
    verification: Verification


@dataclasses.dataclass(frozen=True)
class Dumping(Record):
    ack: Literal["manual"]
    plan: Plan
    run: str
    output: str


@dataclasses.dataclass(frozen=True)
class Applying(Record):
    ack: Literal["maintenance"]
    manifest: Manifest
    verification: Verification
    plan: Plan
    backup: Backup


@dataclasses.dataclass(frozen=True)
class Observing(Record):
    run: str


@dataclasses.dataclass(frozen=True)
class Resuming(Record):
    ack: Literal["reviewed"]
    run: str
    expected: str
    renewal: Backup | None


@dataclasses.dataclass(frozen=True)
class Reverting(Record):
    ack: Literal["reviewed"]
    run: str
    previous: str


@dataclasses.dataclass(frozen=True)
class Request(Record):
    format: Literal[1]
    operation: Literal[
        "plan", "preflight", "backup", "apply", "status", "recover", "resume", "rollback-app"
    ]
    target: Target
    body: Planning | Dumping | Applying | Observing | Resuming | Reverting

    def validate(self) -> None:
        types = {
            "plan": Planning,
            "preflight": Planning,
            "backup": Dumping,
            "apply": Applying,
            "status": Observing,
            "recover": Observing,
            "resume": Resuming,
            "rollback-app": Reverting,
        }
        require(type(self.body) is types[self.operation], "operation_body")


def agent_hash(root: Path) -> str:
    files = [
        root / "scripts/release.py",
        root / "scripts/release_agent.py",
        root / "src/db/repositories/release_operational.py",
        root / "src/db/repositories/restore_inspection_sql.py",
        root / "src/db/repositories/restore_target_inspection.py",
        root / "src/db/repositories/restore_schema_profile.json",
        root / "src/services/restore_contracts.py",
        root / "src/services/restore_control.py",
        root / "src/services/restore_io.py",
        root / "src/services/restore_oracle.py",
        root / "src/services/restore_process.py",
        root / "src/services/restore_schema.py",
        root / "src/utils/restore_sql.py",
        root / "src/__init__.py",
        root / "src/services/__init__.py",
        root / "src/utils/__init__.py",
        root / "scripts/release_lib/drill_pg_image.json",
    ]
    files.extend(sorted((root / "scripts/release_lib").glob("*.py")))
    return digest(canonical({p.relative_to(root).as_posix(): file_hash(p) for p in files}))


def read_json(stream: BinaryIO) -> object:
    line = stream.readline(MAX_JSON + 1)
    require(line.endswith(b"\n") and len(line) <= MAX_JSON, "transport_header")
    return json.loads(
        line,
        object_pairs_hook=unique,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite")),
    )


def files(bundle: Bundle) -> tuple[tuple[str, int, str], ...]:
    inventory = {"manifest.json", "payload.json", "backend.oci.tar", "provenance/build.json"}
    inventory |= {"frontend/" + f.path for f in bundle.manifest.payload.files}
    return tuple(
        (name, (bundle.root / name).stat().st_size, file_hash(bundle.root / name))
        for name in sorted(inventory)
    )


def send(bundle: Bundle, stream: BinaryIO) -> None:
    inventory = files(bundle)
    stream.write(canonical({"files": [[n, size, value] for n, size, value in inventory]}) + b"\n")
    stream.flush()
    for name, _, _ in inventory:
        with (bundle.root / name).open("rb") as source:
            while chunk := source.read(1024 * 1024):
                stream.write(chunk)
        stream.flush()


def receive(stream: BinaryIO, manifest, destination: Path) -> Bundle:
    header = read_json(stream)
    require(
        isinstance(header, dict) and set(header) == {"files"} and isinstance(header["files"], list),
        "transport_inventory",
    )
    expected = {
        "manifest.json": None,
        "payload.json": (len(canonical(manifest.payload.data())), manifest.payload.identity),
        "backend.oci.tar": (manifest.archive_size, manifest.archive),
        "provenance/build.json": None,
    }
    expected.update({"frontend/" + f.path: (f.size, f.sha256) for f in manifest.payload.files})
    require(len(header["files"]) == len(expected), "transport_inventory")
    seen = set()
    rows = []
    for row in header["files"]:
        require(isinstance(row, list) and len(row) == 3, "transport_inventory")
        name, size, value = row
        require(
            isinstance(name, str)
            and name in expected
            and name not in seen
            and isinstance(size, int)
            and not isinstance(size, bool)
            and 0 <= size <= 16 * 1024**3
            and isinstance(value, str),
            "transport_inventory",
        )
        hash_value(value)
        require(expected[name] is None or expected[name] == (size, value), "transport_binding")
        require(
            name not in ("manifest.json", "provenance/build.json") or size <= MAX_JSON,
            "transport_cap",
        )
        seen.add(name)
        rows.append((name, size, value))
    require(seen == set(expected) and not destination.exists(), "transport_inventory")
    destination.mkdir(mode=0o700)
    import hashlib

    for name, size, value in rows:
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        result = hashlib.sha256()
        with path.open("xb") as output:
            remaining = size
            while remaining:
                chunk = stream.read(min(remaining, 1024 * 1024))
                require(bool(chunk), "transport_truncated")
                remaining -= len(chunk)
                result.update(chunk)
                output.write(chunk)
            output.flush()
            os.fsync(output.fileno())
        path.chmod(0o600)
        require("sha256:" + result.hexdigest() == value, "transport_hash")
    bundle = Bundle.open(destination)
    require(bundle.manifest == manifest, "transport_manifest")
    return bundle


def argv(target: Target, root: Path) -> list[str]:
    if target.ssh is None:
        require(sys.platform == "linux", "local_target_linux_only")
        return [sys.executable, target.agent]
    # Profile syntax forbids shell metacharacters/whitespace; command is fixed.
    return [
        "ssh",
        "-o",
        "BatchMode=yes",
        "-o",
        "StrictHostKeyChecking=yes",
        "--",
        target.ssh,
        "python3 " + target.agent,
    ]


def rpc(request: Request, root: Path, bundle: Bundle | None = None, timeout: int = 900) -> dict:
    request.validate()
    process = subprocess.Popen(
        argv(request.target, root),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    unknown = threading.Event()

    def deadline() -> None:
        unknown.set()
        # Only the local SSH observer is cancelled. Target Run/children remain owned.
        process.terminate()

    timer = threading.Timer(timeout, deadline)
    timer.start()
    try:
        require(process.stdin is not None and process.stdout is not None, "transport_pipe")
        process.stdin.write(canonical(request.data()) + b"\n")
        process.stdin.flush()
        first = read_json(process.stdout)
        require(isinstance(first, dict), "agent_response")
        if bundle is not None and first.get("stage") == "receive":
            send(bundle, process.stdin)
            process.stdin.close()
            first = read_json(process.stdout)
        else:
            process.stdin.close()
        require(isinstance(first, dict) and process.wait(timeout=10) == 0, "agent_failed")
        return first
    except BaseException as exc:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
        # Preserve the UUID in the machine error. Killing this observer is not
        # evidence that a target operation was canceled or rolled back.
        body = request.body
        run = body.backup.run if isinstance(body, Applying) else None
        if isinstance(body, Dumping | Resuming | Reverting):
            run = body.run
        if run is not None and isinstance(exc, Exception):
            code = "observer_timeout" if unknown.is_set() else "transport_outcome_unknown"
            raise OperationUnknownError(run, code) from exc
        # Source cancellation remains cancellation, with no automatic replay.
        raise
    finally:
        timer.cancel()
        if process.stdin is not None and not process.stdin.closed:
            process.stdin.close()
        if process.stdout is not None:
            process.stdout.close()
