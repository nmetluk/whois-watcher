"""Real source pins/frames/cache codecs, autospec transport and borrowed DI."""

from __future__ import annotations

import asyncio
import io
import json
import struct
import threading
from datetime import datetime
from pathlib import Path
from unittest.mock import AsyncMock, create_autospec, patch

import pytest
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine

from src.config.limits import Limits
from src.config.settings import Settings
from src.db.session import _get_engine
from src.services import restore_dispatch as dispatch
from src.services.backup_store import BackupStore
from src.services.restore_control import AgentResponse, DrillRequest, frame, read_frame
from src.tasks.restore_drill import restore_drill
from tests.unit.test_backup_store import NOW, archive
from tests.unit.test_restore_control import profile as client_profile


class Frozen(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW


@pytest.fixture
def service(tmp_path):
    root = tmp_path / "keys"
    root.mkdir(mode=0o700)
    client = client_profile(root)
    path = root / "client.json"
    path.write_text(json.dumps(client.data()))
    path.chmod(0o600)
    settings = Settings(
        _env_file=None,
        bot_token="synthetic",
        webhook_base_url="https://own.invalid",
        webhook_secret="synthetic",
        restore_drill_enabled=True,
        restore_drill_control_profile=path,
        backup_dir=str(tmp_path / "backups"),
    )
    redis = create_autospec(Redis, instance=True, spec_set=True)
    redis.get = AsyncMock(spec=Redis.get, return_value=None)
    redis.set = AsyncMock(spec=Redis.set, return_value=True)
    provider = create_autospec(_get_engine)
    # The DI provider is invoked only after complete managed producer admission.
    engine = create_autospec(AsyncEngine, instance=True, spec_set=True)
    provider.return_value = engine
    value = dispatch.RestoreDrillService(settings, Limits(_env_file=None), redis, provider)
    with patch.object(dispatch, "datetime", Frozen):
        yield value, client, provider


async def test_default_off_is_no_file_snapshot_engine_redis_or_transport(tmp_path):
    settings = Settings(
        _env_file=None,
        bot_token="synthetic",
        webhook_base_url="https://own.invalid",
        webhook_secret="synthetic",
        backup_dir=str(tmp_path / "missing"),
    )
    redis = create_autospec(Redis, instance=True, spec_set=True)
    redis.get = AsyncMock(spec=Redis.get)
    redis.set = AsyncMock(spec=Redis.set)
    provider = create_autospec(_get_engine)
    value = dispatch.RestoreDrillService(settings, Limits(_env_file=None), redis, provider)
    with patch.object(dispatch, "load_client", autospec=True) as load:
        assert await value.enrichment() is None
        assert (await value.dispatch()).configured is False
        assert (await value.refresh()).configured is False
        assert await restore_drill({"settings": settings, "restore_drill_service": value}) == {
            "status": "disabled"
        }
    load.assert_not_called()
    provider.assert_not_called()
    redis.get.assert_not_awaited()
    redis.set.assert_not_awaited()
    assert not (tmp_path / "missing").exists()


async def test_dispatch_streams_exact_pin_and_preserves_no_attempt_on_transport_failure(service):
    value, client, provider = service
    store = BackupStore(Path(value.settings.backup_dir))
    manifest = archive(store)
    captured = []

    async def execute(program, args, **kwargs):
        assert program == "/usr/bin/ssh" and args == client.argv()
        assert set(kwargs["env"]) <= {"PATH", "LANG", "TZ", "RUNNER_TRACKING_ID"}
        chunks = [chunk async for chunk in kwargs["input_stream"]]
        stream = io.BytesIO(b"".join(chunks))
        req = DrillRequest.read(read_frame(stream))
        if req.operation == "drill-status":
            assert not stream.read(1) and req.run != "latest"
            return frame(
                AgentResponse(
                    1,
                    "restore_response_v1",
                    req.operation,
                    client.target,
                    client.remote_profile,
                    req.run,
                    client.agent_source,
                    client.agent_hash,
                    NOW.isoformat(),
                    None,
                    None,
                )
            )
        assert req.operation == "drill" and req.archive == manifest and req.ack == "automatic"
        assert struct.unpack("!I", stream.read(4))[0] == 32
        assert stream.read(32) == b"k" * 32
        assert struct.unpack("!Q", stream.read(8))[0] == manifest.size
        assert stream.read() == b"synthetic-private-dump"
        captured.append(req.run)
        raise TimeoutError("private provider diagnostic must not enter telemetry")

    with patch.object(dispatch, "execute", autospec=True, side_effect=execute):
        first = await value.dispatch()
        second = await value.dispatch()
    assert captured[0] == captured[1]
    assert first.error == second.error == "control_unavailable"
    assert first.agent_last_attempt is None and first.last_verified is None
    assert first.last_dispatch.error == "control_unavailable"
    payload = value.redis.set.await_args.args[1]
    assert "private provider" not in payload and "synthetic-private-dump" not in payload
    assert dispatch.RestoreTelemetry.read(json.loads(payload)) == second
    assert value.redis.set.await_args.kwargs == {"ex": 172800}
    provider.assert_not_called()


async def test_readonly_refresh_sends_only_one_status_frame_with_five_second_deadline(service):
    import time

    value, client, _ = service

    async def execute(program, args, **kwargs):
        assert 0 < kwargs["deadline"] - time.monotonic() <= 5
        chunks = [chunk async for chunk in kwargs["input_stream"]]
        assert len(chunks) == 1
        req = DrillRequest.read(read_frame(io.BytesIO(chunks[0])))
        assert req.operation == "drill-status" and req.run == "latest" and req.archive is None
        return frame(
            AgentResponse(
                1,
                "restore_response_v1",
                req.operation,
                client.target,
                client.remote_profile,
                req.run,
                client.agent_source,
                client.agent_hash,
                NOW.isoformat(),
                None,
                None,
            )
        )

    with patch.object(dispatch, "execute", autospec=True, side_effect=execute):
        observed = await value.refresh()
    assert observed.error is None and observed.agent_last_attempt is None
    assert observed.last_dispatch is None and observed.last_verified is None


async def test_cancel_during_pin_joins_and_closes_acquired_fds_without_ssh(service):
    value, client, _ = service
    archive(BackupStore(Path(value.settings.backup_dir)))
    entered, release = threading.Event(), threading.Event()
    original, captured = BackupStore.pin, []

    def pin(store, *args):
        result = original(store, *args)
        captured.append(result)
        entered.set()
        assert release.wait(2)
        return result

    with (
        patch.object(BackupStore, "pin", autospec=True, side_effect=pin),
        patch.object(dispatch, "execute", autospec=True) as execute,
        patch.object(
            value,
            "_rpc",
            autospec=True,
            return_value=AgentResponse(
                1,
                "restore_response_v1",
                "drill-status",
                client.target,
                client.remote_profile,
                "1" * 32,
                client.agent_source,
                client.agent_hash,
                NOW.isoformat(),
                None,
                None,
            ),
        ),
    ):
        task = asyncio.create_task(value.dispatch())
        try:
            assert await asyncio.wait_for(asyncio.to_thread(entered.wait, 2), 3)
            task.cancel()
            await asyncio.sleep(0)
            assert not task.done() and not captured[0].archive.closed
            release.set()
            with pytest.raises(asyncio.CancelledError):
                await task
        finally:
            release.set()
            if not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
    assert all(
        f.closed for f in (captured[0].archive, captured[0].key_file, captured[0].manifest_file)
    )
    execute.assert_not_awaited()
