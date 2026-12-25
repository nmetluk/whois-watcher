"""Private Linux probe framing/context; explicit managed clients use only stdlib."""

from __future__ import annotations

import json
import os
import re
import socket
import stat
import struct
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from scripts.release_lib.probe_observation import Boundary

CAP = 4096
WINDOW_NS = 10_000_000_000
SOCKET_NAME = "inspect.sock"
Stage = Literal["starting", "busy", "managed_probe"]


def exact(value: object, kind: type[object]) -> bool:
    return type(value) is kind


def require(value: bool) -> None:
    if not value:
        raise ValueError("private_probe_protocol")


def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        require(key not in result)
        result[key] = value
    return result


def decode(data: bytes) -> dict[str, object]:
    require(0 < len(data) <= CAP)
    result: object = json.loads(data, object_pairs_hook=unique)

    def bounded(value: object, depth: int) -> None:
        require(depth <= 12)
        if isinstance(value, dict):
            for key, item in value.items():
                require(exact(key, str))
                bounded(item, depth + 1)
        elif isinstance(value, list):
            for item in value:
                bounded(item, depth + 1)
        else:
            require(value is None or any(exact(value, kind) for kind in (str, int, bool)))

    bounded(result, 0)
    require(isinstance(result, dict))
    assert isinstance(result, dict)
    return result


def frame(value: dict[str, object]) -> bytes:
    data = json.dumps(value, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()
    decode(data)
    return struct.pack("!I", len(data)) + data


def length(header: bytes) -> int:
    require(len(header) == 4)
    size = struct.unpack("!I", header)[0]
    require(0 < size <= CAP)
    return int(size)


def remaining(deadline_ns: int) -> float:
    value = deadline_ns - time.monotonic_ns()
    if value <= 0:
        raise TimeoutError("private_probe_deadline")
    return value / 1_000_000_000


def integer(value: object, low: int, high: int) -> int:
    require(exact(value, int))
    assert isinstance(value, int)
    require(low <= value <= high)
    return value


def text(value: object, pattern: str | None = None) -> str:
    require(exact(value, str))
    assert isinstance(value, str)
    require(0 < len(value) <= 1024 and "\0" not in value)
    require(pattern is None or re.fullmatch(pattern, value) is not None)
    return value


@dataclass(frozen=True)
class Identity:
    role: str
    pid: int
    start: str
    nonce: str
    source: str
    payload: str
    release: str
    health_key: str | None

    @classmethod
    def read(cls, value: object) -> Identity:
        require(isinstance(value, dict))
        assert isinstance(value, dict)
        require(
            set(value)
            == {"role", "pid", "start", "nonce", "source", "payload", "release", "health_key"}
        )
        role = text(value["role"])
        require(role in ("bot", "worker", "scheduler"))
        key = value["health_key"]
        require(key is None or isinstance(key, str))
        if key is not None:
            key = text(key)
        result = cls(
            role,
            integer(value["pid"], 1, 2**31 - 1),
            text(value["start"]),
            text(value["nonce"], r"[0-9a-f]{32}"),
            text(value["source"], r"[0-9a-f]{40}"),
            text(value["payload"], r"sha256:[0-9a-f]{64}"),
            text(value["release"], r"sha256:[0-9a-f]{64}"),
            key,
        )
        require(
            key == (None if role == "bot" else f"ww:release:{result.release}:{role}:{result.nonce}")
        )
        return result

    def data(self) -> dict[str, object]:
        return {name: getattr(self, name) for name in self.__dataclass_fields__}


def process_start(pid: int) -> str:
    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    return Path("/proc/sys/kernel/random/boot_id").read_text().strip() + ":" + fields[19]


def peer(sock: socket.socket, identity: Identity | None = None) -> None:
    if sys.platform != "linux":
        raise ValueError("private_probe_linux_only")
    pid, uid, _gid = struct.unpack("3i", sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
    require(uid == os.getuid())
    if identity is not None:
        require(pid == identity.pid and process_start(pid) == identity.start)


@dataclass(frozen=True)
class Request:
    request_id: str
    deadline_ns: int
    budget_ms: int
    identity: Identity

    def data(self) -> dict[str, object]:
        return {
            "version": 1,
            "method": "inspect",
            "requestId": self.request_id,
            "deadline_ns": self.deadline_ns,
            "budget_ms": self.budget_ms,
            "identity": self.identity.data(),
        }

    @classmethod
    def read(cls, value: dict[str, object], accepted_ns: int) -> Request:
        require(
            set(value) == {"version", "method", "requestId", "deadline_ns", "budget_ms", "identity"}
        )
        require(
            exact(value["version"], int) and value["version"] == 1 and value["method"] == "inspect"
        )
        result = cls(
            text(value["requestId"], r"[0-9a-f]{32}"),
            integer(value["deadline_ns"], 1, 2**63 - 1),
            integer(value["budget_ms"], 1, 10000),
            Identity.read(value["identity"]),
        )
        require(
            result.deadline_ns <= accepted_ns + WINDOW_NS
            and result.deadline_ns <= accepted_ns + result.budget_ms * 1_000_000
        )
        remaining(result.deadline_ns)
        return result


def body(status: int, packet: object, identity: Identity) -> dict[str, object]:
    # These are stdlib records, never HTTP/Redis/ORM imports. Cheap starting/busy
    # paths do not import them at all.
    from scripts.release_lib.contracts import ProbeNegative, ProbeSnapshot

    if status == 0:
        result = ProbeSnapshot.read(packet).data()
        require(Identity.read({k: result[k] for k in identity.data()}) == identity)
        return result
    rejection = ProbeNegative.read(packet)
    require(
        (status == 1 and rejection.stage in ("busy", "managed_probe"))
        or (status == 2 and rejection.stage == "managed_probe")
    )
    return rejection.data()


def reply(request: Request, status: int, packet: object) -> dict[str, object]:
    integer(status, 0, 2)
    return {
        "version": 1,
        "requestId": request.request_id,
        "status": status,
        "body": body(status, packet, request.identity),
    }


def read_reply(value: dict[str, object], request: Request) -> tuple[int, dict[str, object]]:
    require(set(value) == {"version", "requestId", "status", "body"})
    require(
        exact(value["version"], int)
        and value["version"] == 1
        and value["requestId"] == request.request_id
    )
    status = integer(value["status"], 0, 2)
    return status, body(status, value["body"], request.identity)


def private_parent(info: os.stat_result) -> None:
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and info.st_mode & 0o077 == 0)


def private_file(info: os.stat_result) -> None:
    require(
        stat.S_ISREG(info.st_mode)
        and info.st_nlink == 1
        and info.st_uid == os.getuid()
        and stat.S_IMODE(info.st_mode) == 0o600
    )


class Context:
    def __init__(self, path: Path) -> None:
        self.path = path.absolute()
        self.parent = os.open(self.path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        os.set_inheritable(self.parent, False)
        self.lock: int | None = None
        self.marker_seen: tuple[int, int] | None = None
        self.held = False
        self.probe_step: Boundary | None = None
        try:
            self.check()
        except BaseException:
            self.close()
            raise

    def check(self) -> None:
        step = self.probe_step
        if step is not None:
            self.probe_step = "ipc_parent"
        current, opened = self.path.lstat(), os.fstat(self.parent)
        private_parent(current)
        private_parent(opened)
        require(
            (current.st_dev, current.st_ino) == (opened.st_dev, opened.st_ino)
            and not os.get_inheritable(self.parent)
        )
        if self.lock is not None:
            if step is not None:
                self.probe_step = "ipc_lock"
            current = os.stat(".probe.lock", dir_fd=self.parent, follow_symlinks=False)
            opened = os.fstat(self.lock)
            private_file(current)
            private_file(opened)
            require(
                (current.st_dev, current.st_ino) == (opened.st_dev, opened.st_ino)
                and not os.get_inheritable(self.lock)
            )
        self.probe_step = step

    def marker(self) -> Identity:
        self.check()
        fd = os.open("ready.json", os.O_RDONLY | os.O_NOFOLLOW, dir_fd=self.parent)
        try:
            os.set_inheritable(fd, False)
            opened = os.fstat(fd)
            private_file(opened)
            require(0 < opened.st_size <= CAP)
            data = os.read(fd, CAP + 1)
            current = os.stat("ready.json", dir_fd=self.parent, follow_symlinks=False)
            require((opened.st_dev, opened.st_ino) == (current.st_dev, current.st_ino))
            private_file(current)
            inode = opened.st_dev, opened.st_ino
            require(self.marker_seen is None or self.marker_seen == inode)
            self.marker_seen = inode  # Instance binding, never cached observation data.
            self.check()
            return Identity.read(decode(data))
        finally:
            os.close(fd)

    def open_lock(self) -> None:
        require(self.lock is None)
        self.lock = os.open(
            ".probe.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600, dir_fd=self.parent
        )
        os.set_inheritable(self.lock, False)
        self.check()

    def acquire(self) -> bool:
        import fcntl

        self.open_lock()
        assert self.lock is not None
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            self.check()
            return False
        self.held = True
        self.check()
        return True

    def release(self) -> None:
        import fcntl

        if self.held:
            assert self.lock is not None
            fcntl.flock(self.lock, fcntl.LOCK_UN)
            self.held = False

    def socket_inode(self, *, private: bool = True) -> tuple[int, int]:
        self.check()
        value = os.stat(SOCKET_NAME, dir_fd=self.parent, follow_symlinks=False)
        require(
            stat.S_ISSOCK(value.st_mode)
            and value.st_uid == os.getuid()
            and value.st_nlink == 1
            and (not private or stat.S_IMODE(value.st_mode) == 0o600)
        )
        return value.st_dev, value.st_ino

    def close(self) -> None:
        for fd in (self.lock, self.parent):
            if fd is not None and fd >= 0:
                os.close(fd)
        self.lock = None
        self.parent = -1
        self.held = False


def inspect_client(
    context: Context, identity: Identity, deadline_ns: int
) -> tuple[int, dict[str, object]]:
    context.probe_step = "ipc_socket_before"
    inode = context.socket_inode()
    deadline = remaining(deadline_ns)
    request = Request(
        os.urandom(16).hex(), deadline_ns, min(10000, int(deadline * 1000) + 1), identity
    )
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(remaining(deadline_ns))
        context.probe_step = "ipc_connect"
        connection.connect(str(context.path / SOCKET_NAME))
        context.probe_step = "ipc_peer"
        peer(connection, identity)
        context.probe_step = "ipc_socket_after_connect"
        require(context.socket_inode() == inode)
        context.probe_step = "ipc_request"
        connection.settimeout(remaining(deadline_ns))
        connection.sendall(frame(request.data()))
        connection.shutdown(socket.SHUT_WR)

        def exact(size: int) -> bytes:
            result = b""
            while len(result) < size:
                connection.settimeout(remaining(deadline_ns))
                chunk = connection.recv(size - len(result))
                require(bool(chunk))
                result += chunk
            return result

        context.probe_step = "ipc_response"
        packet = decode(exact(length(exact(4))))
        connection.settimeout(remaining(deadline_ns))
        require(connection.recv(1) == b"")
        result = read_reply(packet, request)
        context.check()
        context.probe_step = "ipc_socket_after_reply"
        require(context.socket_inode() == inode)
        context.probe_step = "ipc_marker"
        require(context.marker() == identity)
        context.probe_step = "ipc_peer"
        peer(connection, identity)
        remaining(deadline_ns)
        return result
