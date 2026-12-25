"""Closed private stderr labels; never a protocol field or readiness decision."""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from scripts.release_lib.contracts import ReleaseError

Origin = Literal["cli", "resident"]
Boundary = Literal[
    "configuration",
    "context",
    "marker",
    "lock",
    "identity",
    "ipc",
    "ipc_parent",
    "ipc_lock",
    "ipc_socket_before",
    "ipc_connect",
    "ipc_peer",
    "ipc_socket_after_connect",
    "ipc_request",
    "ipc_response",
    "ipc_socket_after_reply",
    "ipc_marker",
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
    "ipc_parent",
    "ipc_lock",
    "ipc_socket_before",
    "ipc_connect",
    "ipc_peer",
    "ipc_socket_after_connect",
    "ipc_request",
    "ipc_response",
    "ipc_socket_after_reply",
    "ipc_marker",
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
            if valid_probe(packet):
                result.append(packet)
        except Exception:
            pass
    return result


def valid_probe(packet: object) -> bool:
    return (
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
    )


STDOUT_RESULTS = ("accepted", "oversize", "invalid_json", "invalid_shape", "exit_body_mismatch")


def stdout_rejection(raw: bytes, status: int) -> str:
    """Classify an already rejected response. This cannot admit a probe."""
    from scripts.release_lib.contracts import (
        ProbeNegative,
        ProbeSnapshot,
        ReleaseError,
        probe_packet,
    )

    if status not in (0, 1, 2):
        return "exit_body_mismatch"
    if len(raw) > 4096:
        return "oversize"
    try:
        body = probe_packet(raw)
    except ReleaseError as error:
        return "invalid_json" if error.__cause__ is not None else "invalid_shape"
    try:
        if status != 0:
            negative = ProbeNegative.read(body)
            if status == 2 and negative.stage != "managed_probe":
                return "exit_body_mismatch"
        else:
            ProbeSnapshot.read(body)
    except ReleaseError:
        # A valid readiness body with the opposite exit class is a mismatch.
        try:
            if status == 0:
                ProbeNegative.read(body)
            else:
                ProbeSnapshot.read(body)
        except ReleaseError:
            return "invalid_shape"
        return "exit_body_mismatch"
    return "invalid_shape"


def probe_failure(
    error: ReleaseError,
    status: int,
    raw: bytes,
    stderr: bytes,
    *,
    accepted: bool = False,
    oversize: bool = False,
) -> ReleaseError:
    """Keep the original controlled error without raw traceback frames or process output."""
    error.__traceback__ = error.__cause__ = error.__context__ = None
    try:
        if accepted:
            stdout = "accepted"
        elif oversize:
            stdout = "oversize"
        else:
            stdout = stdout_rejection(raw, status)
        error.probe_observation = {
            "exit_status": status if status in (0, 1, 2) else "other",
            "stdout": stdout,
            "stderr": read(stderr),
        }
        from scripts.release_lib.contracts import canonical

        error.add_note("Managed probe observation: " + canonical(error.probe_observation).decode())
    except Exception:
        pass
    return error


def role_log_observation(
    identity: str, *, since: str | None = None, timeout: float = 10
) -> dict[str, object]:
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
        argv = ["docker", "logs", "--tail", "30"]
        if since is not None:
            argv += ["--since", since]
        with ProcessStream(
            [*argv, identity],
            timeout,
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
        # Forward at most one candidate line to the closed role parser. Never
        # put raw process output in the observed result returned to readiness.
        lines = (bytes(output) + b"\n" + bytes(error)).splitlines()
        results = [line for line in lines if line.startswith(ROLE_FAILURE_PREFIX.encode())]
        observation = {
            "capture_state": "read",
            "records": (read(bytes(output)) + read(bytes(error)))[:4],
        }
        if len(results) == 1:
            for role in ROLES:
                if role_cause(results[0], role) == REDIS_WATCH_TIMEOUT:
                    observation["watch_timeout_role"] = role
                    break
        return observation
    except Exception:
        return {"capture_state": "unavailable", "records": []}


ROLE_FAILURE_PREFIX = "WW_OWNED_ROLE_CAUSE:"
ROLES = ("bot", "worker", "scheduler")
REDIS_WATCH_TIMEOUT = "arq_cron_redis_connect_timeout"
ROLE_CAUSES = (REDIS_WATCH_TIMEOUT, "unknown")


def role_failure(role: str, error: BaseException) -> None:
    """Called by the synthetic entrypoint only, from its original exception frame."""
    try:
        from arq.connections import ArqRedis
        from arq.worker import Worker
        from redis.asyncio.client import Pipeline
        from redis.asyncio.connection import AbstractConnection, ConnectionPool
        from redis.exceptions import TimeoutError as RedisTimeout

        if role not in ROLES:
            return
        cause = "unknown"
        if role in ("worker", "scheduler") and isinstance(error, RedisTimeout):
            ordered = iter(
                (
                    Worker.run_cron.__code__,
                    ArqRedis.enqueue_job.__code__,
                    Pipeline.watch.__code__,
                    ConnectionPool.ensure_connection.__code__,
                    AbstractConnection.connect.__code__,
                    None,
                )
            )
            part = next(ordered)
            trace = error.__traceback__
            while trace is not None and part is not None:
                if trace.tb_frame.f_code is part:
                    part = next(ordered)
                trace = trace.tb_next
            if part is None:
                cause = REDIS_WATCH_TIMEOUT
        if cause != REDIS_WATCH_TIMEOUT:
            return  # Absence is an unknown cause, including cancellation.
        packet = {"version": 1, "role": role, "cause": cause}
        # Exception notes are printed after the traceback and remain in the
        # existing short container log tail even for the full ARQ stack.
        error.add_note(ROLE_FAILURE_PREFIX + json.dumps(packet, sort_keys=True))
    except Exception:
        pass


def role_cause(raw: bytes, role: str) -> str:
    records = [line for line in raw.splitlines() if line.startswith(ROLE_FAILURE_PREFIX.encode())]
    if len(raw) > 8192 or len(records) != 1 or len(records[0]) > 256:
        return "unknown"
    try:
        from scripts.release_lib.contracts import unique

        packet = json.loads(records[0][len(ROLE_FAILURE_PREFIX) :], object_pairs_hook=unique)
        if (
            isinstance(packet, dict)
            and set(packet) == {"version", "role", "cause"}
            and exact(packet["version"], int)
            and packet["version"] == 1
            and packet["role"] == role
            and packet["cause"] == REDIS_WATCH_TIMEOUT
            and role in ("worker", "scheduler")
        ):
            return REDIS_WATCH_TIMEOUT
    except Exception:
        pass
    return "unknown"


def role_observation(identity: str, owner: str, project: str, role: str) -> dict[str, object]:
    """Only inspect the exact container observed by the failing controller."""
    from scripts.release_lib import native

    result: dict[str, object] = {
        "role": role,
        "state": "unavailable",
        "exit": "unknown",
        "oom": None,
        "cause": "unknown",
        "capture_state": "unavailable",
        "records": [],
    }
    until = time.monotonic() + 10  # Share the previous per-role log budget with exact inspect.
    try:
        if (
            role not in ROLES
            or len(identity) != 64
            or any(c not in "0123456789abcdef" for c in identity)
        ):
            return result
        (item,) = json.loads(native.readonly(["docker", "inspect", identity], timeout=10))
        labels = item["Config"]["Labels"]
        if (
            item["Id"] != identity
            or labels.get("ww.release.sandbox") != owner
            or labels.get("com.docker.compose.project") != project
            or labels.get("com.docker.compose.service") != role
            or labels.get("com.docker.compose.oneoff") != "False"
        ):
            return result
        state = item["State"]
        running = state["Running"]
        if not exact(running, bool):
            return result
        result["state"] = "running" if running else "exited"
        if exact(state.get("OOMKilled"), bool):
            result["oom"] = state["OOMKilled"]
        code = state.get("ExitCode")
        if not running and exact(code, int) and 0 <= code <= 255:
            result["exit"] = "clean" if code == 0 else "nonzero"
    except Exception:
        return result
    try:
        started = state.get("StartedAt")
        since = (
            started
            if isinstance(started, str)
            and re.fullmatch(
                r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,9})?Z", started
            )
            else None
        )
        remaining = until - time.monotonic()
        if remaining <= 0:
            return result
        captured = role_log_observation(identity, since=since, timeout=remaining)
        result.update(capture_state=captured["capture_state"], records=captured["records"])
        if (
            since is not None
            and result["oom"] is False
            and result["exit"] == "nonzero"
            and captured["capture_state"] == "read"
            and captured.get("watch_timeout_role") == role
        ):
            result["cause"] = REDIS_WATCH_TIMEOUT
    except Exception:
        pass
    return result


# Closed failure codes for the synthetic actor.
ACTOR_CODES = (
    "probe_protocol",
    "readiness_fatal",
    "readiness_timeout",
    "readiness_attempts",
    "readiness_identity",
    "running_image",
    "native_output_cap",
    "record_fields",
    "invalid_object",
    "invalid_literal",
    "invalid_union",
    "invalid_type",
    "invalid_string",
    "invalid_integer",
    "invalid_null",
    "invalid_list",
    "readiness_process_changed",
    "rollback_failed",
    "synthetic_recovery_failed",
    "sandbox_resource_identity",
    "hash_format",
    "source_sha",
    "release_error",
    "io_error",
    "timeout",
    "cancelled",
    "unexpected",
)


def actor_code(error: BaseException) -> str:
    from scripts.release_lib.contracts import ReleaseError

    if isinstance(error, ReleaseError):
        value = error.args[0] if len(error.args) == 1 else None
        return value if isinstance(value, str) and value in ACTOR_CODES else "release_error"
    if isinstance(error, KeyboardInterrupt | SystemExit):
        return "cancelled"
    if isinstance(error, TimeoutError):
        return "timeout"
    if isinstance(error, OSError):
        return "io_error"
    return "unexpected"


# 72/73 are the test's intentional lost-ack exits. Reserve a disjoint range
# for failure categories so a failed diagnostic write cannot hide the code.
_ACTOR_FAILURE_EXIT = 74


def actor_failure_status(error: BaseException) -> int:
    return _ACTOR_FAILURE_EXIT + ACTOR_CODES.index(actor_code(error))


def actor_failure_code(status: int) -> str | None:
    index = status - _ACTOR_FAILURE_EXIT
    return ACTOR_CODES[index] if 0 <= index < len(ACTOR_CODES) else None


def valid_probe_failure(value: object) -> bool:
    return (
        isinstance(value, dict)
        and set(value) == {"exit_status", "stdout", "stderr"}
        and (
            (exact(value["exit_status"], int) and value["exit_status"] in (0, 1, 2))
            or value["exit_status"] == "other"
        )
        and value["stdout"] in STDOUT_RESULTS
        and isinstance(value["stderr"], list)
        and len(value["stderr"]) <= 4
        and all(valid_probe(record) for record in value["stderr"])
    )


def valid_role(value: object) -> bool:
    return (
        isinstance(value, dict)
        and set(value) == {"role", "state", "exit", "oom", "cause", "capture_state", "records"}
        and value["role"] in ROLES
        and value["state"] in ("running", "exited", "unavailable")
        and value["exit"] in ("clean", "nonzero", "unknown")
        and (value["oom"] is None or exact(value["oom"], bool))
        and value["cause"] in ROLE_CAUSES
        and (
            value["cause"] == "unknown"
            or (
                value["role"] in ("worker", "scheduler")
                and value["state"] == "exited"
                and value["exit"] == "nonzero"
                and value["oom"] is False
                and value["capture_state"] == "read"
            )
        )
        and value["capture_state"] in ("read", "unavailable", "oversize")
        and isinstance(value["records"], list)
        and len(value["records"]) <= 4
        and all(valid_probe(record) for record in value["records"])
    )


def write_actor(path: Path, error: BaseException) -> None:
    from scripts.release_lib.contracts import ReleaseError, canonical
    from scripts.release_lib.state import atomic

    code = actor_code(error)
    # Engine.drive journals HOLD and wraps the same code in a fresh ReleaseError.
    # Only use that immediate, explicitly chained observation. Never search context
    # or inherit a different failure that maps to the same generic actor code.
    cause = error.__cause__
    if (
        type(error) is ReleaseError
        and error.probe_observation is None
        and error.role_observations is None
        and type(cause) is ReleaseError
        and error.args == cause.args == (code,)
        and code != "release_error"
    ):
        error = cause
    probe = error.probe_observation if isinstance(error, ReleaseError) else None
    roles = error.role_observations if isinstance(error, ReleaseError) else None
    record = {
        "version": 1,
        "code": code,
        "probe": probe if valid_probe_failure(probe) else None,
        "roles": [role for role in (roles or [])[:3] if valid_role(role)],
    }
    if len(canonical(record)) <= 4096:
        atomic(path, record)
    else:
        atomic(path, {"version": 1, "code": code, "probe": None, "roles": []})


def read_actor(path: Path) -> dict[str, object] | None:
    import os
    import stat

    from scripts.release_lib.contracts import unique

    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(descriptor, "rb") as source:
            info = os.fstat(source.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1:
                return None
            raw = source.read(4097)
        if len(raw) > 4096:
            return None
        value = json.loads(raw, object_pairs_hook=unique)
        if (
            isinstance(value, dict)
            and set(value) == {"version", "code", "probe", "roles"}
            and exact(value["version"], int)
            and value["version"] == 1
            and value["code"] in ACTOR_CODES
            and (value["probe"] is None or valid_probe_failure(value["probe"]))
            and isinstance(value["roles"], list)
            and len(value["roles"]) <= 3
            and all(valid_role(role) for role in value["roles"])
        ):
            return value
    except Exception:
        pass
    return None
