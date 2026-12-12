from __future__ import annotations

import base64
import dataclasses
import hashlib
import io
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

import pytest

from src.services.restore_control import OPTIONS, ClientProfile, DrillRequest, frame, read_frame

HASH = "sha256:" + "a" * 64


def profile(root: Path) -> ClientProfile:
    root.chmod(0o700)
    key, known = root / "identity", root / "known_hosts"
    key.write_bytes(b"synthetic metadata fixture, NOT a real SSH private key")
    wire = struct.pack("!I", 11) + b"ssh-ed25519" + struct.pack("!I", 32) + b"k" * 32
    known.write_text("own.invalid ssh-ed25519 " + base64.b64encode(wire).decode() + "\n")
    key.chmod(0o600)
    known.chmod(0o600)
    return ClientProfile(
        1,
        "restore_client_v1",
        "own",
        "own.invalid",
        22,
        "restore",
        str(key),
        str(known),
        "sha256:" + hashlib.sha256(wire).hexdigest(),
        HASH,
        "b" * 40,
        HASH,
        "synthetic-reviewed-package",
        HASH,
        True,
    )


def test_closed_options_and_exact_profile_roundtrip(tmp_path: Path) -> None:
    value = profile(tmp_path)
    assert ClientProfile.read(value.data()) == value
    args = value.argv()
    assert args[-2:] == ["own.invalid", "restore-drill-v1"]
    assert args[:2] == ["-F", os.devnull]
    assert {
        "Compression=no",
        "GSSAPIAuthentication=no",
        "GSSAPIKeyExchange=no",
        "ControlMaster=no",
        "ClearAllForwardings=yes",
        "UpdateHostKeys=no",
    } <= set(args)
    assert set(OPTIONS) <= set(args)


@pytest.mark.parametrize(
    "field,bad",
    [
        ("user", "user$exec"),
        ("user", "u\\escaped"),
        ("user", "-oProxyCommand=x"),
        ("host", "ssh://own.invalid"),
        ("host", "-oProxyCommand=x"),
        ("host", "127.000.0.1"),
        ("host", "host%value"),
        ("port", True),
        ("port", 65536),
        ("operator_admitted", False),
    ],
)
def test_invalid_profile_rejects_before_any_command(
    tmp_path: Path, field: str, bad: object
) -> None:
    raw = profile(tmp_path).data()
    raw[field] = bad
    with pytest.raises(ValueError):
        ClientProfile.read(raw).argv()


def test_known_host_substitution_or_extra_key_cannot_be_accepted(tmp_path: Path) -> None:
    value = profile(tmp_path)
    known = Path(value.known_hosts)
    original = known.read_text()
    known.write_text(original.replace("own.invalid", "other.invalid"))
    with pytest.raises(ValueError, match="known_hosts"):
        value.argv()
    known.write_text(original + original)
    with pytest.raises(ValueError, match="known_hosts"):
        value.argv()
    known.write_text(original)
    with pytest.raises(ValueError, match="host_key"):
        dataclasses.replace(value, host_key_sha256=HASH).argv()


def test_unsafe_parent_or_identity_link_is_not_repaired(tmp_path: Path) -> None:
    value = profile(tmp_path)
    tmp_path.chmod(0o755)
    with pytest.raises(ValueError, match="profile_directory"):
        value.argv()
    assert tmp_path.stat().st_mode & 0o777 == 0o755
    tmp_path.chmod(0o700)
    key = Path(value.identity_file)
    preserved = tmp_path / "other"
    key.rename(preserved)
    key.symlink_to(preserved)
    with pytest.raises(ValueError, match="profile_permissions"):
        value.argv()
    assert preserved.read_bytes().startswith(b"synthetic")


def test_wire_rejects_extra_duplicate_wrong_operation_and_truncated_frames() -> None:
    value = DrillRequest(
        1, "restore_request_v1", "drill-status", "own", HASH, "latest", "readonly", None
    )
    assert DrillRequest.read(read_frame(io.BytesIO(frame(value)))) == value
    raw = value.data()
    raw["extra"] = True
    with pytest.raises(ValueError, match="record_fields"):
        DrillRequest.read(raw)
    with pytest.raises(ValueError, match="drill_operation"):
        frame(dataclasses.replace(value, operation="drill", run="0" * 32))
    encoded = (
        json.dumps(value.data()).encode().replace(b'"version": 1', b'"version": 1, "version": 1')
    )
    with pytest.raises(ValueError, match="duplicate_key"):
        read_frame(io.BytesIO(struct.pack("!I", len(encoded)) + encoded))
    with pytest.raises(ValueError, match="drill_truncated"):
        read_frame(io.BytesIO(frame(value)[:-1]))
    with pytest.raises(ValueError, match="drill_frame"):
        read_frame(io.BytesIO(struct.pack("!I", 65537)))


def test_private_control_repository_contracts_import_in_fresh_stdlib_process() -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-S",
            "-c",
            "import sys,src.services.restore_control,src.services.restore_schema;"
            "assert 'sqlalchemy' not in sys.modules;assert 'pydantic' not in sys.modules",
        ],
        capture_output=True,
        timeout=5,
    )
    assert result.returncode == 0, result.stderr.decode()[:1024]


@pytest.mark.parametrize("token", ["%h", "${HOME}", "~", '"', "\\n", "\\x7f", "*", "?"])
def test_ssh_path_expansion_or_config_tokens_are_rejected_before_file_access(tmp_path, token):
    value = profile(tmp_path)
    token = {"\\n": "\n", "\\x7f": "\x7f"}.get(token, token)
    changed = dataclasses.replace(value, known_hosts=str(tmp_path / ("known" + token)))
    with pytest.raises(ValueError, match="control_path"):
        changed.validate()


def test_spaced_private_path_is_one_quoted_known_hosts_filename(tmp_path):
    folder = tmp_path / "private control files"
    folder.mkdir(mode=0o700)
    value = profile(folder)
    args = value.argv()
    assert 'UserKnownHostsFile="' + Path(value.known_hosts).as_posix() + '"' in args
    assert args[args.index("-i") + 1] == Path(value.identity_file).as_posix()


def test_exact_typed_agent_response_and_no_cross_operation_or_identity_fallback(tmp_path):
    from src.services.restore_control import (
        AgentAttempt,
        AgentResponse,
        AgentSuccess,
        decode_response,
    )

    settings = profile(tmp_path)
    request = DrillRequest(
        1, "restore_request_v1", "drill-status", "own", HASH, "1" * 32, "readonly", None
    )
    date = "2026-12-12T12:00:00+00:00"
    attempt = AgentAttempt("1" * 32, 9, "VERIFIED", None, date, date, HASH, date)
    success = AgentSuccess(attempt.run, "own", HASH, HASH, date)
    value = AgentResponse(
        1,
        "restore_response_v1",
        "drill-status",
        "own",
        HASH,
        "1" * 32,
        settings.agent_source,
        settings.agent_hash,
        date,
        attempt,
        success,
    )
    assert decode_response(frame(value), request, settings) == value
    for field, wrong in (
        ("operation", "drill"),
        ("target", "other"),
        ("profile", "sha256:" + "c" * 64),
        ("requested_run", "2" * 32),
        ("control_source", "c" * 40),
        ("control_hash", "sha256:" + "c" * 64),
    ):
        raw = value.data()
        raw[field] = wrong
        if field == "target":
            raw["last_verified"]["target"] = wrong
        if field == "profile":
            raw["last_verified"]["profile"] = wrong
        if field == "requested_run":
            raw["attempt"]["run"] = wrong
            raw["last_verified"]["run"] = wrong
        # Foreign values form valid envelopes; only the request/agent binding
        # rejects them, rather than an unrelated item/envelope mismatch.
        AgentResponse.read(raw)
        payload = json.dumps(raw).encode()
        with pytest.raises(ValueError):
            decode_response(struct.pack("!I", len(payload)) + payload, request, settings)
    for key in ("verified_at", "receipt", "finished_at"):
        raw = value.data()
        raw["attempt"][key] = None
        payload = json.dumps(raw).encode()
        with pytest.raises(ValueError):
            decode_response(struct.pack("!I", len(payload)) + payload, request, settings)
    with pytest.raises(ValueError, match="response_trailing"):
        decode_response(frame(value) + b"\n", request, settings)
