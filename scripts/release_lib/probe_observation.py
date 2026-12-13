"""Closed private stderr labels; never a protocol field or readiness decision."""

from __future__ import annotations

import json
import sys
from typing import Literal

Origin = Literal["cli", "resident"]
Boundary = Literal[
    "configuration",
    "context",
    "marker",
    "lock",
    "identity",
    "ipc",
    "recheck",
    "output",
    "resident_reply",
    "work",
    "admission",
]
PREFIX = "WW_MANAGED_PROBE_OBSERVATION:"
ORIGINS = ("cli", "resident")
BOUNDARIES = (
    "configuration",
    "context",
    "marker",
    "lock",
    "identity",
    "ipc",
    "recheck",
    "output",
    "resident_reply",
    "work",
    "admission",
)
KINDS = (
    "negative",
    "TimeoutError",
    "ConnectionError",
    "PermissionError",
    "ValueError",
    "RuntimeError",
    "KeyError",
    "FileNotFoundError",
    "AuthenticationError",
    "ProgrammingError",
    "OperationalError",
    "other",
)
REASONS = (
    "unclassified",
    "unmanaged",
    "identity",
    "schema",
    "redis",
    "health_key",
    "heartbeat",
    "bot_health_size",
    "bot_health",
    "managed_configuration",
    "managed_identity",
    "probe_marker_changed",
)


def exact(value: object, kind: type[object]) -> bool:
    return type(value) is kind


def emit(
    origin: Origin, boundary: Boundary, status: int, error: BaseException | None = None
) -> None:
    try:
        if (
            origin not in ORIGINS
            or boundary not in BOUNDARIES
            or not exact(status, int)
            or status not in (1, 2)
        ):
            return
        kind = "negative" if error is None else type(error).__name__
        reason = str(error) if type(error) is ValueError else "unclassified"
        packet = {
            "version": 1,
            "origin": origin,
            "boundary": boundary,
            "status": status,
            "kind": kind if kind in KINDS else "other",
            "reason": reason if reason in REASONS else "unclassified",
        }
        sys.stderr.write(PREFIX + json.dumps(packet, sort_keys=True) + "\n")
        sys.stderr.flush()
    except Exception:
        pass  # Diagnostic I/O cannot replace the original outcome.


def read(raw: bytes) -> list[dict[str, object]]:
    if len(raw) > 4096:
        return []
    result: list[dict[str, object]] = []
    for line in raw.splitlines():
        if not line.startswith(PREFIX.encode()) or len(result) >= 4:
            continue
        try:

            def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
                value = dict(pairs)
                if len(value) != len(pairs):
                    raise ValueError("duplicate")
                return value

            packet = json.loads(line[len(PREFIX) :], object_pairs_hook=unique)
            if (
                isinstance(packet, dict)
                and set(packet) == {"version", "origin", "boundary", "status", "kind", "reason"}
                and exact(packet["version"], int)
                and packet["version"] == 1
                and packet["origin"] in ORIGINS
                and packet["boundary"] in BOUNDARIES
                and exact(packet["status"], int)
                and packet["status"] in (1, 2)
                and packet["kind"] in KINDS
                and packet["reason"] in REASONS
            ):
                result.append(packet)
        except Exception:
            pass
    return result


def role_log_observation(identity: str) -> dict[str, object]:
    """Drain only our read-only log child with bounded transfer and ring buffers.

    Raw pipe buffers live only in this non-raising frame, never in the caller's
    traceback locals. This does not inspect readiness or acknowledge a target child.
    """
    from scripts.release_lib.runtime import ProcessStream

    output = bytearray()
    error = bytearray()
    cap = 16 * 1024**2

    def stderr(chunk: bytes) -> None:
        error.extend(chunk)
        del error[:-4096]

    try:
        count = 0
        with ProcessStream(
            ["docker", "logs", "--tail", "30", identity],
            10,
            stderr_cap=cap,
            stderr_observer=stderr,
        ) as process:
            while chunk := process.read(4096):
                count += len(chunk)
                if count > cap:
                    return {"capture_state": "oversize", "records": []}
                output.extend(chunk)
                del output[:-4096]
            process.finish()
        return {"capture_state": "read", "records": (read(bytes(output)) + read(bytes(error)))[:4]}
    except Exception:
        return {"capture_state": "unavailable", "records": []}
