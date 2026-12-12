"""Real closed framing/journal/guard; no SSH, Docker, SQL or endpoint probes."""

from __future__ import annotations

import dataclasses
import os
import time
from pathlib import Path
from unittest.mock import patch

import pytest

from scripts.release_lib import drill_rpc as rpc
from scripts.release_lib import drill_state
from scripts.release_lib.drill_state import DrillStore
from src.services.backup_store import BackupStore
from src.services.restore_contracts import DrillBounds
from src.services.restore_control import (
    AgentProfile,
    AgentResponse,
    DrillRequest,
    frame,
    read_frame,
)
from tests.unit.test_backup_store import archive
from tests.unit.test_release_portable import target
from tests.unit.test_restore_state import verify
from tests.unit.test_restore_transfer import read_pipe, wire


@pytest.fixture
def profile(tmp_path):
    value = dataclasses.replace(target(tmp_path), id="own")
    return AgentProfile(
        1, "restore_agent_v1", value, "123456", "synthetic", "pg16.16-bookworm-C-amd64-v1", True
    )


def request(profile, operation="drill-status", run="latest", archive=None):
    ack = {"drill-status": "readonly", "drill": "manual", "drill-retire": "reviewed"}[operation]
    return DrillRequest(
        1,
        "restore_request_v1",
        operation,
        profile.target.id,
        profile.identity,
        run,
        ack,
        archive,
        DrillBounds() if operation == "drill" else None,
    )


async def test_real_status_wire_never_creates_store_or_calls_business_boundary(tmp_path, profile):
    req = request(profile)
    source_fd, _ = read_pipe(frame(req))
    output_fd, writer = os.pipe()
    try:
        with (
            patch.object(rpc, "admit_profile", autospec=True, return_value=profile),
            patch.object(rpc, "managed_source", autospec=True) as source,
            patch.object(rpc, "DrillExecution", autospec=True) as execution,
        ):
            await rpc.rpc(tmp_path / "operator-profile.json", source_fd, writer)
        os.close(writer)
        writer = None
        with os.fdopen(output_fd, "rb") as stream:
            output_fd = None
            response = AgentResponse.read(read_frame(stream))
            assert not stream.read(1)
        assert response.operation == "drill-status" and response.availability == "available"
        assert response.attempt is None and response.last_verified is None
        source.assert_not_called()
        execution.assert_not_called()
        assert not (tmp_path / "private").exists()
    finally:
        os.close(source_fd)
        if writer is not None:
            os.close(writer)
        if output_fd is not None:
            os.close(output_fd)


@pytest.mark.parametrize("run", ["latest", "1" * 32, "3" * 32])
@pytest.mark.parametrize("after_failure", [False, True])
async def test_real_rpc_decodes_success_receipt_and_new_run_after_verified(
    tmp_path, profile, run, after_failure
):
    root = Path(profile.target.state)
    root.mkdir(mode=0o700)
    store = DrillStore(root / "restore-drill-v1", create=True)
    manifest = archive(BackupStore(tmp_path / "backups"))
    with (
        patch.object(drill_state, "process_identity", autospec=True, return_value="fixture:1"),
        store.exclusive(),
    ):
        value, _ = store.admit("1" * 32, profile.identity, manifest)
        success = verify(store, value)
        receipt = store.receipt(success.run)
        if after_failure:
            failed, _ = store.admit("2" * 32, profile.identity, manifest)
            failed = store.advance(failed, "CLEANING", error="source_invalid")
            store.finish(failed, None, manifest.schema, "FAILED", "source_invalid")
    before = {p: p.read_bytes() for p in store.root.rglob("*.json")}
    req = request(profile, run=run)
    source_fd, _ = read_pipe(frame(req))
    output_fd, writer = os.pipe()
    try:
        with (
            patch.object(rpc, "admit_profile", autospec=True, return_value=profile),
            patch.object(rpc, "managed_source", autospec=True) as source,
            patch.object(rpc, "DrillExecution", autospec=True) as execution,
        ):
            await rpc.rpc(tmp_path / "operator-profile.json", source_fd, writer)
        os.close(writer)
        writer = None
        with os.fdopen(output_fd, "rb") as stream:
            output_fd = None
            response = AgentResponse.read(read_frame(stream))
            assert not stream.read(1)
        assert response.last_verified.run == success.run
        assert response.last_verified.target == receipt.target
        assert response.last_verified.profile == receipt.profile == profile.identity
        assert response.last_verified.receipt == success.receipt
        assert response.last_verified.verified_at == receipt.verified_at
        if run == "3" * 32:
            assert response.attempt is None  # Next dispatch preflight still works.
        else:
            assert response.attempt.state == (
                "FAILED" if run == "latest" and after_failure else "VERIFIED"
            )
        source.assert_not_called()
        execution.assert_not_called()
        assert before == {p: p.read_bytes() for p in store.root.rglob("*.json")}
    finally:
        os.close(source_fd)
        if writer is not None:
            os.close(writer)
        if output_fd is not None:
            os.close(output_fd)


async def test_duplicate_run_drains_without_any_restore_auth_or_source_probe(tmp_path, profile):
    archive_store = BackupStore(tmp_path / "backups")
    manifest = archive(archive_store)
    root = tmp_path / "private"
    root.mkdir(mode=0o700)
    with patch.object(drill_state, "process_identity", autospec=True, return_value="fixture:1"):
        store = DrillStore(root / "restore-drill-v1", create=True)
        with store.exclusive():
            value, _ = store.admit("1" * 32, profile.identity, manifest)
        req = request(profile, "drill", value.run, manifest)
        fd, reader = read_pipe(wire((archive_store.root / manifest.name).read_bytes()))
        before = (store.path(value.run) / "journal.json").read_bytes()
        try:
            with (
                patch.object(rpc, "managed_source", autospec=True) as source,
                patch.object(rpc, "DrillExecution", autospec=True) as execution,
                patch.object(rpc, "reference", autospec=True) as reference,
            ):
                response = await rpc.operate(profile, req, reader, time.monotonic())
            assert response.attempt.run == value.run
            assert response.last_verified is None
            source.assert_not_called()
            execution.assert_not_called()
            reference.assert_not_called()
            assert before == (store.path(value.run) / "journal.json").read_bytes()
            assert not (store.path(value.run) / "input.dump").exists()
        finally:
            os.close(fd)


async def test_foreign_profile_is_rejected_before_root_creation(tmp_path, profile):
    req = dataclasses.replace(
        request(profile, "drill", "1" * 32, archive(BackupStore(tmp_path / "source"))),
        profile="sha256:" + "f" * 64,
    )
    fd, reader = read_pipe(b"")
    try:
        with pytest.raises(ValueError, match="drill_profile_binding"):
            await rpc.operate(profile, req, reader, time.monotonic())
        assert not (tmp_path / "private").exists()
    finally:
        os.close(fd)


async def test_readonly_request_with_extra_bytes_is_rejected_not_silently_accepted(profile):
    fd, reader = read_pipe(b"extra")
    try:
        with pytest.raises(ValueError, match="drill_receive_trailing"):
            await rpc.operate(profile, request(profile), reader, time.monotonic())
    finally:
        os.close(fd)
