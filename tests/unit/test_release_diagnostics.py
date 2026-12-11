"""Managed identity is fail-closed; ordinary startup stays optional."""

from types import ModuleType
from unittest.mock import create_autospec

import pytest
from pydantic import ValidationError

from src.config.settings import Settings
from src.services import release_diagnostics as diag
from tests.release_helpers import bundle


def settings(**kwargs):
    return Settings(_env_file=None, **kwargs)


def test_ordinary_defaults_and_partial_managed_config():
    value = settings()
    assert value.ww_release_manifest is None
    assert diag.worker_health_key(value) is None
    with pytest.raises(ValidationError, match="managed_release_incomplete"):
        settings(ww_release_role="bot")


@pytest.mark.parametrize("role", ["bot", "worker", "scheduler"])
async def test_real_marker_identity_owned_shutdown_and_replacement(tmp_path, monkeypatch, role):
    artifact = bundle(tmp_path)
    directory = tmp_path / "runtime"
    directory.mkdir()
    value = settings(
        ww_release_manifest=artifact.root / "manifest.json",
        ww_release_dir=directory,
        ww_release_role=role,
        ww_release_id=artifact.manifest.release,
    )
    build = ModuleType("src._build_info")
    build.GIT_COMMIT = artifact.manifest.payload.source
    build.RELEASE_PAYLOAD = artifact.manifest.payload.identity
    build.RELEASE_RUNTIME_ADAPTER = artifact.manifest.runtime_identity.adapter
    original_import = diag.importlib.import_module
    importer = create_autospec(original_import, return_value=build)
    monkeypatch.setattr(diag.importlib, "import_module", importer)
    monkeypatch.setattr(
        diag, "start_identity", create_autospec(diag.start_identity, return_value="boot:7")
    )
    marker = await diag.start(value, role)
    assert marker.role == role
    assert marker.source == build.GIT_COMMIT
    assert marker.health_key is None if role == "bot" else role in marker.health_key
    assert diag.Marker.model_validate_json((directory / "ready.json").read_bytes()) == marker
    # An old shutdown cannot remove a marker belonging to a replacement process.
    replacement = marker.model_copy(update={"nonce": "e" * 32})
    (directory / "ready.json").write_text(replacement.model_dump_json())
    await diag.stop(value)
    assert (directory / "ready.json").exists()
    await diag.start(value, role)
    await diag.stop(value)
    await diag.stop(value)
    assert not (directory / "ready.json").exists()
    build.RELEASE_PAYLOAD = "sha256:" + "0" * 64
    with pytest.raises(ValueError, match="managed_identity"):
        await diag.start(value, role)
    assert not (directory / "ready.json").exists()


async def test_unmanaged_start_does_not_read_manifest_or_proc(monkeypatch):
    identity = create_autospec(diag.start_identity, side_effect=AssertionError("unexpected"))
    monkeypatch.setattr(diag, "start_identity", identity)
    assert await diag.start(settings(), "bot") is None
    await diag.stop(settings())
    identity.assert_not_called()


@pytest.mark.parametrize("outcome", ["ok", "source_changed", "dump_failed", "cancelled"])
async def test_manual_dump_binds_its_actual_dsn_and_propagates_cancellation(
    monkeypatch, capsys, outcome
):
    import asyncio
    from contextlib import asynccontextmanager

    from sqlalchemy.ext.asyncio import AsyncSession

    from src.db.repositories.release_status import ReleaseStatusRepository
    from src.services import release_probe as probe

    session = create_autospec(AsyncSession, instance=True)

    @asynccontextmanager
    async def transaction():
        yield session

    monkeypatch.setattr(
        probe, "get_session", create_autospec(probe.get_session, side_effect=transaction)
    )
    repository = create_autospec(ReleaseStatusRepository, instance=True)
    before = {"cluster": "123", "name": "owned", "head": "20261211_freshness"}
    after = before if outcome != "source_changed" else {**before, "cluster": "456"}
    repository.database_identity.side_effect = [before, after]
    monkeypatch.setattr(
        probe,
        "ReleaseStatusRepository",
        create_autospec(ReleaseStatusRepository, return_value=repository),
    )
    version = create_autospec(asyncio.subprocess.Process, instance=True)
    version.returncode = 0
    version.communicate.return_value = (b"pg_dump (PostgreSQL) 16.11\n", b"")
    process = create_autospec(asyncio.subprocess.Process, instance=True)
    process.returncode = 0 if outcome != "cancelled" else None
    process.wait.return_value = 1 if outcome == "dump_failed" else 0
    if outcome == "cancelled":
        process.wait.side_effect = [asyncio.CancelledError(), -15]
        process.terminate.side_effect = lambda: setattr(process, "returncode", -15)
    spawn = create_autospec(probe.asyncio.create_subprocess_exec, side_effect=[version, process])
    monkeypatch.setattr(probe.asyncio, "create_subprocess_exec", spawn)
    dispose = create_autospec(probe.dispose_engine)
    monkeypatch.setattr(probe, "dispose_engine", dispose)
    if outcome == "source_changed":
        with pytest.raises(ValueError, match="dump_database_changed"):
            await probe.dump()
    elif outcome == "cancelled":
        with pytest.raises(asyncio.CancelledError):
            await probe.dump()
        process.terminate.assert_called_once()
    else:
        assert await probe.dump() == (1 if outcome == "dump_failed" else 0)
    diagnostic = capsys.readouterr().err
    assert ("WW_PG_DUMP_DATABASE=" in diagnostic) == (outcome == "ok")
    assert repository.database_identity.await_count == (
        2 if outcome in ("ok", "source_changed") else 1
    )
    dispose.assert_awaited_once()
    assert spawn.call_args_list[1].args[:2] == ("pg_dump", "-Fc")


@pytest.mark.parametrize("broken", [None, "schema", "pg_down", "redis_down", "stale", "shared_key"])
async def test_private_worker_probe_requires_its_own_live_heartbeat_and_dependencies(
    tmp_path, monkeypatch, broken
):
    from contextlib import asynccontextmanager
    from unittest.mock import AsyncMock

    from redis.asyncio import ConnectionPool, Redis
    from redis.exceptions import ConnectionError
    from sqlalchemy.ext.asyncio import AsyncSession

    from src.db.repositories.release_status import ReleaseStatusRepository
    from src.services import release_probe as probe

    artifact = bundle(tmp_path)
    directory = tmp_path / "runtime"
    directory.mkdir()
    value = settings(
        ww_release_manifest=artifact.root / "manifest.json",
        ww_release_dir=directory,
        ww_release_role="worker",
        ww_release_id=artifact.manifest.release,
    )
    nonce = "a" * 32
    expected_key = f"ww:release:{artifact.manifest.release}:worker:{nonce}"
    marker = diag.Marker(
        role="worker",
        pid=12345,
        start="owned:1",
        nonce=nonce,
        source=artifact.manifest.payload.source,
        payload=artifact.manifest.payload.identity,
        release=artifact.manifest.release,
        health_key="arq:queue:health-check" if broken == "shared_key" else expected_key,
    )
    (directory / "ready.json").write_text(marker.model_dump_json())
    monkeypatch.setattr(
        probe, "get_settings", create_autospec(probe.get_settings, return_value=value)
    )
    monkeypatch.setattr(
        probe, "start_identity", create_autospec(probe.start_identity, return_value="owned:1")
    )
    session = create_autospec(AsyncSession, instance=True)

    @asynccontextmanager
    async def transaction():
        yield session

    monkeypatch.setattr(
        probe, "get_session", create_autospec(probe.get_session, side_effect=transaction)
    )
    repository = create_autospec(ReleaseStatusRepository, instance=True)
    repository.verify.return_value = broken != "schema"
    if broken == "pg_down":
        repository.verify.side_effect = OSError("controlled own PostgreSQL unavailable")
    monkeypatch.setattr(
        probe,
        "ReleaseStatusRepository",
        create_autospec(ReleaseStatusRepository, return_value=repository),
    )
    pool = create_autospec(ConnectionPool, instance=True)
    client = create_autospec(Redis, instance=True)
    client.connection_pool = pool
    client.ping = AsyncMock(spec=Redis.ping.__get__(client, Redis), return_value=True)
    if broken == "redis_down":
        client.ping.side_effect = ConnectionError("controlled offline Redis")
    client.pttl = AsyncMock(
        spec=Redis.pttl.__get__(client, Redis), return_value=-2 if broken == "stale" else 5000
    )
    redis_type = create_autospec(Redis)
    redis_type.from_url.return_value = client
    monkeypatch.setattr(probe, "Redis", redis_type)
    dispose = create_autospec(probe.dispose_engine)
    monkeypatch.setattr(probe, "dispose_engine", dispose)
    if broken is None:
        result = await probe.inspect()
        assert result["ready"] is True and result["health_key"] == expected_key
        client.pttl.assert_awaited_once_with(expected_key)
    else:
        expected = (
            ConnectionError
            if broken == "redis_down"
            else (OSError if broken == "pg_down" else ValueError)
        )
        with pytest.raises(expected):
            await probe.inspect()
    if broken not in ("schema", "pg_down"):
        pool.disconnect.assert_awaited_once()
    dispose.assert_awaited_once()
    repository.verify.assert_awaited_once_with(artifact.manifest.payload.schema_head)
