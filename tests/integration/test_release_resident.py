"""Linux shipping producer→listener→fresh CLI with actual PG/Redis observations."""

import asyncio
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import ModuleType
from unittest.mock import create_autospec
from urllib.parse import urlsplit

import pytest
from aiohttp import web
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import async_sessionmaker
from sqlalchemy.orm import Session

from src.config.settings import Settings
from src.db import session as database
from src.services import release_diagnostics as diagnostics
from src.services import release_probe as probe
from tests.release_helpers import bundle

pytestmark = [
    pytest.mark.arq,
    pytest.mark.skipif(sys.platform != "linux", reason="managed Linux peer/proc/rename lifecycle"),
]


@pytest.mark.parametrize("role", ["worker", "scheduler", "bot"])
async def test_real_resident_observations_are_fresh_and_borrow_the_role_pool(
    tmp_path, monkeypatch, real_db_session, real_redis, integration_redis_url, unused_tcp_port, role
):
    from src.bot.webhook import _health

    artifact = bundle(tmp_path)
    build = ModuleType("src._build_info")
    build.GIT_COMMIT = artifact.manifest.payload.source
    build.RELEASE_PAYLOAD = artifact.manifest.payload.identity
    build.RELEASE_RUNTIME_ADAPTER = artifact.manifest.runtime_identity.adapter
    monkeypatch.setitem(sys.modules, "src._build_info", build)
    engine = real_db_session.bind
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    monkeypatch.setattr(
        database,
        "_get_sessionmaker",
        create_autospec(database._get_sessionmaker, return_value=factory),
    )
    sessions = []

    def began(session, transaction, connection):
        if connection.engine is engine.sync_engine:
            sessions.append(session)  # Strong references: IDs cannot be recycled.

    event.listen(Session, "after_begin", began)
    dispose = create_autospec(probe.dispose_engine, side_effect=AssertionError("borrowed pool"))
    monkeypatch.setattr(probe, "dispose_engine", dispose)
    redis = urlsplit(integration_redis_url)
    app = web.Application()
    app.router.add_get("/health", _health)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", unused_tcp_port).start()
    with tempfile.TemporaryDirectory(prefix="wwpgipc-", dir="/tmp") as name:
        root = Path(name)
        root.chmod(0o700)
        settings = Settings(
            _env_file=None,
            ww_release_manifest=artifact.root / "manifest.json",
            ww_release_dir=root,
            ww_release_role=role,
            ww_release_id=artifact.manifest.release,
            redis_host=redis.hostname,
            redis_port=redis.port,
            webhook_port=unused_tcp_port,
        )
        handle = diagnostics.create(settings, role)
        assert handle is not None
        key = diagnostics.worker_health_key(settings)

        async def heartbeat(milliseconds=5000):
            if key is not None:
                await real_redis.set(key, "owned", px=milliseconds)

        async def command(expected):
            env = {
                k: v
                for k, v in os.environ.items()
                if k in ("PATH", "HOME", "LANG", "LC_ALL", "RUNNER_TRACKING_ID")
            }
            env.update(
                WW_RELEASE_MANIFEST=str(settings.ww_release_manifest),
                WW_RELEASE_DIR=str(root),
                WW_RELEASE_ROLE=role,
                WW_RELEASE_ID=settings.ww_release_id,
            )
            before = len(sessions)
            result = await asyncio.to_thread(
                subprocess.run,
                [sys.executable, "-m", "src.release_probe"],
                env=env,
                capture_output=True,
                text=True,
                timeout=12,
            )
            assert result.returncode == expected, (result.stdout, result.stderr)
            # The real get_session context manager obtained a NEW session per FULL.
            assert len(sessions) == before + 1
            assert len({id(s) for s in sessions}) == len(sessions)
            body = json.loads(result.stdout)
            if expected == 0:
                assert body == {
                    "ready": True,
                    **handle.marker.model_dump(),
                    "schema": artifact.manifest.payload.schema_head,
                    "profile": artifact.manifest.payload.profile,
                    "ttl": body["ttl"],
                }
                if key is None:
                    assert body["ttl"] is None
                else:
                    assert 0 < body["ttl"] <= 6000
            else:
                assert body == {"ready": False, "stage": "managed_probe"}
            return body

        original_head = artifact.manifest.payload.schema_head
        index_sql = (
            await real_db_session.execute(
                text("SELECT pg_get_indexdef('ix_whois_intents_due'::regclass)")
            )
        ).scalar_one()
        await real_db_session.rollback()
        try:
            await handle.start()  # Actual validate/build/rename/listener, not a test server.
            await heartbeat()
            first = await command(0)
            if key is not None:
                await real_redis.delete(key)
                await command(1)
                await heartbeat(12000)
                await command(2)
                await heartbeat(2500)
                second = await command(0)
                assert second["ttl"] < first["ttl"]  # No cached heartbeat observation.
            async with factory.begin() as session:
                await session.execute(text("UPDATE alembic_version SET version_num='unexpected'"))
            await heartbeat()
            await command(2)  # A committed head change is visible in the next session.
            async with factory.begin() as session:
                await session.execute(
                    text("UPDATE alembic_version SET version_num=:head"), {"head": original_head}
                )
            await heartbeat()
            await command(0)
            async with factory.begin() as session:
                await session.execute(text("DROP INDEX ix_whois_intents_due"))
            await heartbeat()
            await command(2)  # Fresh catalog fingerprint, not just revision equality.
            async with factory.begin() as session:
                await session.execute(text(index_sql))
            await heartbeat()
            await command(0)
            await handle.stop()
            assert not (root / "ready.json").exists()
            assert not (root / "inspect.sock").exists()
            # Shutdown joined probes without disposing/replacing the borrowed engine.
            async with factory() as business:
                assert await business.scalar(text("SELECT 1")) == 1
            dispose.assert_not_awaited()
        finally:
            await handle.stop()
            if key is not None:
                await real_redis.delete(key)
            async with factory.begin() as session:
                await session.execute(
                    text("UPDATE alembic_version SET version_num=:head"), {"head": original_head}
                )
                exists = await session.scalar(text("SELECT to_regclass('ix_whois_intents_due')"))
                if exists is None:
                    await session.execute(text(index_sql))
            await runner.cleanup()
            event.remove(Session, "after_begin", began)
