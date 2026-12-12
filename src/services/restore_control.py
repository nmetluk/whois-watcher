"""Closed operator-owned control profile and portable private wire records."""

from __future__ import annotations

import base64
import hashlib
import io
import ipaddress
import json
import os
import re
import stat
import struct
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Literal, Protocol

from scripts.release_lib.contracts import (
    Record,
    canonical,
    hash_value,
    require,
    source_sha,
    timestamp,
    unique,
)
from scripts.release_lib.profile import Target
from src.services.restore_contracts import RUN, CompletedArchive, DrillBounds, ErrorCode, Phase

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
            normalized = Path(value).as_posix()
            require(
                Path(value).is_absolute()
                and len(normalized) <= 4096
                and all(ord(c) >= 32 and ord(c) != 127 for c in normalized)
                and not any(c in normalized for c in '%$~"\\*?[]'),
                "control_path",
            )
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
            Path(self.identity_file).as_posix(),
            "-o",
            'UserKnownHostsFile="' + Path(self.known_hosts).as_posix() + '"',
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
    bounds: DrillBounds | None = None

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
            require(self.bounds is not None, "drill_bounds_required")
            assert self.bounds is not None
            self.bounds.validate()
            require(
                self.archive.size <= self.bounds.max_archive_bytes
                and self.archive.database.size <= self.bounds.max_source_db_bytes
                and sum(table.copy_bytes for table in self.archive.tables) * 2
                <= self.bounds.max_oracle_bytes
                and sum(table.rows for table in self.archive.tables) * 2
                <= self.bounds.max_oracle_rows,
                "drill_source_limits",
            )
            require(
                len(canonical(self.data())) <= self.bounds.max_metadata_bytes,
                "drill_metadata_limit",
            )
        else:
            require(self.bounds is None, "drill_readonly_bounds")


def frame(value: Record) -> bytes:
    value.validate()
    raw = canonical(value.data())
    require(1 <= len(raw) <= 65536, "drill_frame")
    return struct.pack("!I", len(raw)) + raw


class FrameReader(Protocol):
    def read(self, size: int) -> bytes: ...


def read_frame(stream: FrameReader) -> object:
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


@dataclass(frozen=True)
class AgentAttempt(Record):
    run: str
    sequence: int
    state: Phase
    error: ErrorCode | None
    started_at: str
    finished_at: str | None
    receipt: str | None
    verified_at: str | None

    def validate(self) -> None:
        require(bool(RUN.fullmatch(self.run)) and self.sequence >= 0, "attempt_identity")
        started = timestamp(self.started_at)
        for value in (self.finished_at, self.verified_at):
            if value is not None:
                timestamp(value)
        if self.receipt is not None:
            hash_value(self.receipt)
        if self.finished_at is not None:
            require(timestamp(self.finished_at) >= started, "attempt_times")
        if self.state == "VERIFIED":
            require(
                self.error is None
                and self.receipt is not None
                and self.verified_at is not None
                and self.finished_at is not None,
                "attempt_not_verified",
            )
            require(self.verified_at == self.finished_at, "attempt_times")
        else:
            require(self.verified_at is None, "attempt_not_verified")
        if self.state in ("FAILED", "UNKNOWN", "CANCELLED"):
            require(self.error is not None, "attempt_error")
        if self.state in ("VERIFIED", "FAILED", "CANCELLED", "RETIRED"):
            require(self.finished_at is not None, "attempt_not_finished")


@dataclass(frozen=True)
class AgentSuccess(Record):
    run: str
    target: str
    profile: str
    receipt: str
    verified_at: str

    def validate(self) -> None:
        require(bool(RUN.fullmatch(self.run)) and bool(self.target), "success_identity")
        hash_value(self.profile)
        hash_value(self.receipt)
        timestamp(self.verified_at)


def validate_success_receipt(attempt: AgentAttempt | None, success: AgentSuccess | None) -> None:
    """A repeated receipt identity cannot acquire a different verification time."""
    if attempt is None or success is None:
        return
    if attempt.run == success.run or attempt.receipt == success.receipt:
        require(
            attempt.state == "VERIFIED"
            and attempt.run == success.run
            and attempt.receipt == success.receipt
            and attempt.verified_at is not None
            and timestamp(attempt.verified_at) == timestamp(success.verified_at),
            "success_receipt_binding",
        )


@dataclass(frozen=True)
class AgentResponse(Record):
    version: Literal[1]
    kind: Literal["restore_response_v1"]
    operation: Literal["drill", "drill-status", "drill-retire"]
    target: str
    profile: str
    requested_run: str
    control_source: str
    control_hash: str
    as_of: str
    attempt: AgentAttempt | None
    last_verified: AgentSuccess | None
    availability: Literal["available", "busy", "unavailable"] = "available"
    error: ErrorCode | Literal["drill_busy"] | None = None

    def validate(self) -> None:
        source_sha(self.control_source)
        hash_value(self.control_hash)
        hash_value(self.profile)
        timestamp(self.as_of)
        if self.availability == "available":
            require(self.error is None, "response_availability")
        elif self.availability == "busy":
            require(self.error == "drill_busy" and self.attempt is None, "response_availability")
        else:
            require(self.error is not None, "response_availability")
        require(bool(re.fullmatch(r"[a-z][a-z0-9_-]{0,62}", self.target)), "control_target")
        require(
            bool(RUN.fullmatch(self.requested_run))
            or (self.requested_run == "latest" and self.operation == "drill-status"),
            "response_run",
        )
        if self.attempt is not None:
            self.attempt.validate()
            require(
                self.requested_run == "latest" or self.attempt.run == self.requested_run,
                "response_attempt",
            )
            require(
                all(
                    value is None or timestamp(value) <= timestamp(self.as_of)
                    for value in (
                        self.attempt.started_at,
                        self.attempt.finished_at,
                        self.attempt.verified_at,
                    )
                ),
                "response_times",
            )
        if self.last_verified is not None:
            self.last_verified.validate()
            require(self.last_verified.target == self.target, "response_success_target")
            require(
                self.last_verified.profile == self.profile
                and timestamp(self.last_verified.verified_at) <= timestamp(self.as_of),
                "response_success_binding",
            )
        validate_success_receipt(self.attempt, self.last_verified)


def decode_response(raw: bytes, request: DrillRequest, profile: ClientProfile) -> AgentResponse:
    require(4 < len(raw) <= 65540, "response_limit")
    stream = io.BytesIO(raw)
    value = AgentResponse.read(read_frame(stream))
    require(not stream.read(1), "response_trailing")
    require(
        (
            value.operation,
            value.target,
            value.profile,
            value.requested_run,
            value.control_source,
            value.control_hash,
        )
        == (
            request.operation,
            request.target,
            request.profile,
            request.run,
            profile.agent_source,
            profile.agent_hash,
        ),
        "response_binding",
    )
    return value
