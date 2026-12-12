"""Closed operator-owned control profile and portable private wire records."""

from __future__ import annotations

import base64
import hashlib
import ipaddress
import json
import os
import re
import stat
import struct
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import BinaryIO, Literal

from scripts.release_lib.contracts import (
    Record,
    canonical,
    hash_value,
    require,
    source_sha,
    unique,
)
from scripts.release_lib.profile import Target
from src.services.restore_contracts import RUN, CompletedArchive

OPTIONS: tuple[str, ...] = (
    "BatchMode=yes",
    "IdentitiesOnly=yes",
    "IdentityAgent=none",
    "PreferredAuthentications=publickey",
    "PasswordAuthentication=no",
    "KbdInteractiveAuthentication=no",
    "StrictHostKeyChecking=yes",
    "UpdateHostKeys=no",
    "VerifyHostKeyDNS=no",
    "ClearAllForwardings=yes",
    "ForwardAgent=no",
    "ControlMaster=no",
    "ControlPath=none",
    "ProxyCommand=none",
    "ProxyJump=none",
    "PermitLocalCommand=no",
    "ConnectTimeout=5",
    "ConnectionAttempts=1",
    "Compression=no",
    "GSSAPIAuthentication=no",
    "GSSAPIKeyExchange=no",
    "GSSAPIDelegateCredentials=no",
    "HostbasedAuthentication=no",
    "EnableSSHKeysign=no",
    "HostKeyAlgorithms=ssh-ed25519",
    "PubkeyAcceptedAlgorithms=ssh-ed25519",
    "ForwardX11=no",
    "Tunnel=no",
    "RequestTTY=no",
    "CanonicalizeHostname=no",
    "KnownHostsCommand=none",
)
COMMAND = "restore-drill-v1"


def private_file(path: Path, limit: int) -> bytes:
    before = path.lstat()
    require(
        stat.S_ISREG(before.st_mode)
        and before.st_nlink == 1
        and before.st_mode & 0o077 == 0
        and (not hasattr(os, "getuid") or before.st_uid == os.getuid()),
        "profile_permissions",
    )
    require(before.st_size <= limit, "profile_limit")
    flags = os.O_RDONLY | os.O_NONBLOCK
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags)
    try:
        after = os.fstat(fd)
        require(
            (before.st_dev, before.st_ino, before.st_size)
            == (after.st_dev, after.st_ino, after.st_size),
            "profile_changed",
        )
        raw = os.read(fd, limit + 1)
        require(len(raw) == before.st_size and len(raw) <= limit, "profile_changed")
        return raw
    finally:
        os.close(fd)


@dataclass(frozen=True)
class ClientProfile(Record):
    format: Literal[1]
    kind: Literal["restore_client_v1"]
    target: str
    host: str
    port: int
    user: str
    identity_file: str
    known_hosts: str
    host_key_sha256: str
    remote_profile: str
    agent_source: str
    agent_hash: str
    server_package: str
    server_policy: str
    operator_admitted: bool

    def validate(self) -> None:
        require(bool(re.fullmatch(r"[a-z][a-z0-9_-]{0,62}", self.target)), "control_target")
        require(bool(re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", self.user)), "control_user")
        require(0 < self.port <= 65535, "control_port")
        try:
            address = ipaddress.ip_address(self.host)
            require(str(address) == self.host and "%" not in self.host, "control_host")
        except ValueError:
            require(
                0 < len(self.host) <= 253
                and not all(c in "0123456789." for c in self.host)
                and all(
                    re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part)
                    for part in self.host.split(".")
                ),
                "control_host",
            )
        for value in (self.identity_file, self.known_hosts):
            require(Path(value).is_absolute() and "\0" not in value, "control_path")
        require(self.identity_file != self.known_hosts, "control_files")
        require(Path(self.identity_file).parent == Path(self.known_hosts).parent, "control_files")
        for value in (
            self.host_key_sha256,
            self.remote_profile,
            self.agent_hash,
            self.server_policy,
        ):
            hash_value(value)
        source_sha(self.agent_source)
        require(self.operator_admitted and bool(self.server_package), "operator_admission")

    def admit_files(self) -> None:
        self.validate()
        root = Path(self.identity_file).parent.lstat()
        require(
            stat.S_ISDIR(root.st_mode)
            and root.st_mode & 0o077 == 0
            and (not hasattr(os, "getuid") or root.st_uid == os.getuid()),
            "profile_directory",
        )
        require(bool(private_file(Path(self.identity_file), 65536)), "profile_identity_empty")
        host = self.host if self.port == 22 else "[" + self.host + "]:" + str(self.port)
        lines = private_file(Path(self.known_hosts), 65536).decode("ascii").splitlines()
        require(len(lines) == 1, "known_hosts")
        fields = lines[0].split()
        require(
            len(fields) == 3 and fields[0] == host and fields[1] == "ssh-ed25519", "known_hosts"
        )
        raw = base64.b64decode(fields[2], validate=True)
        require(
            len(raw) == 51
            and raw[:15] == struct.pack("!I", 11) + b"ssh-ed25519"
            and raw[15:19] == struct.pack("!I", 32)
            and "sha256:" + hashlib.sha256(raw).hexdigest() == self.host_key_sha256,
            "host_key",
        )

    def argv(self) -> list[str]:
        self.admit_files()
        value = [
            "-F",
            os.devnull,
            "-T",
            "-i",
            self.identity_file,
            "-o",
            "UserKnownHostsFile=" + self.known_hosts,
            "-o",
            "GlobalKnownHostsFile=" + os.devnull,
        ]
        for option in OPTIONS:
            value.extend(("-o", option))
        return [*value, "-l", self.user, "-p", str(self.port), "--", self.host, COMMAND]


@dataclass(frozen=True)
class AgentProfile(Record):
    format: Literal[1]
    kind: Literal["restore_agent_v1"]
    target: Target
    source_cluster: str
    source_database: str
    image_profile: Literal["pg16.16-bookworm-C-amd64-v1"]
    operator_admitted: bool

    def validate(self) -> None:
        self.target.validate()
        require(
            self.operator_admitted
            and bool(self.source_database)
            and bool(re.fullmatch(r"[0-9]{1,24}", self.source_cluster)),
            "operator_admission",
        )
        require(PurePosixPath(self.target.state).is_absolute(), "control_state")

    @property
    def identity(self) -> str:
        return "sha256:" + hashlib.sha256(canonical(self.data())).hexdigest()


@dataclass(frozen=True)
class DrillRequest(Record):
    version: Literal[1]
    kind: Literal["restore_request_v1"]
    operation: Literal["drill", "drill-status", "drill-retire"]
    target: str
    profile: str
    run: str
    ack: Literal["automatic", "manual", "readonly", "reviewed"]
    archive: CompletedArchive | None

    def validate(self) -> None:
        hash_value(self.profile)
        require(bool(re.fullmatch(r"[a-z][a-z0-9_-]{0,62}", self.target)), "control_target")
        require(
            bool(RUN.fullmatch(self.run))
            or (self.run == "latest" and self.operation == "drill-status"),
            "drill_run",
        )
        require(
            (
                self.operation == "drill"
                and self.ack in ("automatic", "manual")
                and self.archive is not None
            )
            or (
                self.operation == "drill-status" and self.ack == "readonly" and self.archive is None
            )
            or (
                self.operation == "drill-retire" and self.ack == "reviewed" and self.archive is None
            ),
            "drill_operation",
        )
        if self.archive is not None:
            self.archive.validate()


def frame(value: Record) -> bytes:
    value.validate()
    raw = canonical(value.data())
    require(1 <= len(raw) <= 65536, "drill_frame")
    return struct.pack("!I", len(raw)) + raw


def read_frame(stream: BinaryIO) -> object:
    def exact(size: int) -> bytes:
        result = bytearray()
        while len(result) < size:
            value = stream.read(size - len(result))
            require(bool(value), "drill_truncated")
            result.extend(value)
        return bytes(result)

    size = struct.unpack("!I", exact(4))[0]
    require(1 <= size <= 65536, "drill_frame")
    return json.loads(
        exact(size),
        object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("drill_nonfinite")),
    )
