"""Private exec-only readiness probe; no HTTP route or Telegram/lookup initialization."""

from __future__ import annotations

import asyncio
import json
import os
import sys

from aiohttp import ClientSession, ClientTimeout
from redis.asyncio import Redis

from scripts.release_lib.contracts import Manifest, load_json
from src.config.settings import get_settings
from src.db.repositories.release_status import ReleaseStatusRepository
from src.db.session import dispose_engine, get_session
from src.services.release_diagnostics import Marker, start_identity


async def _inspect() -> dict[str, object]:
    settings = get_settings()
    manifest_path, marker_dir = settings.ww_release_manifest, settings.ww_release_dir
    if manifest_path is None or marker_dir is None:
        raise ValueError("unmanaged")
    manifest = await asyncio.to_thread(lambda: Manifest.read(load_json(manifest_path)))
    marker = await asyncio.to_thread(
        lambda: Marker.model_validate_json((marker_dir / "ready.json").read_bytes())
    )
    if (
        marker.release != manifest.release
        or marker.source != manifest.payload.source
        or marker.payload != manifest.payload.identity
        or marker.role != settings.ww_release_role
        or marker.release != settings.ww_release_id
        or await asyncio.to_thread(start_identity, marker.pid) != marker.start
    ):
        raise ValueError("identity")
    async with get_session() as session:
        valid = await ReleaseStatusRepository(session).verify(manifest.payload.schema_head)
    if not valid:
        raise ValueError("schema")
    redis: Redis[str] = Redis.from_url(settings.redis_url, decode_responses=True)
    try:
        if not await redis.ping():
            raise ValueError("redis")
        ttl = None
        if marker.role != "bot":
            if marker.health_key != (f"ww:release:{manifest.release}:{marker.role}:{marker.nonce}"):
                raise ValueError("health_key")
            assert marker.health_key is not None
            ttl = await redis.pttl(marker.health_key)
            if ttl <= 0 or ttl > 6000:
                raise ValueError("heartbeat")
        if marker.role == "bot":
            if marker.health_key is not None:
                raise ValueError("health_key")
            async with ClientSession(timeout=ClientTimeout(total=2), trust_env=False) as http:
                url = f"http://127.0.0.1:{settings.webhook_port}/health"
                async with http.get(url, allow_redirects=False) as response:
                    body = b""
                    async for chunk in response.content.iter_chunked(65):
                        if len(body) + len(chunk) > 64:
                            raise ValueError("bot_health_size")
                        body += chunk
                    if (
                        response.status != 200
                        or len(body) > 64
                        or json.loads(body) != {"status": "ok"}
                    ):
                        raise ValueError("bot_health")
        return {
            "ready": True,
            **marker.model_dump(),
            "schema": manifest.payload.schema_head,
            "profile": manifest.payload.profile,
            "ttl": ttl,
        }
    finally:
        await redis.connection_pool.disconnect()


async def inspect() -> dict[str, object]:
    try:
        return await _inspect()
    finally:
        await dispose_engine()


async def metadata(invalidate: bool = False) -> dict[str, object]:
    try:
        async with get_session() as session:
            repo = ReleaseStatusRepository(session)
            if invalidate:
                await repo.invalidate_freshness()
            return {
                "database": await repo.database_identity(),
                "fingerprint": await repo.fingerprint(),
                "cleared": await repo.freshness_cleared(),
            }
    finally:
        await dispose_engine()


async def dump() -> int:
    """Explicit private manual-backup child; never called by ordinary startup."""
    try:
        return await _dump()
    finally:
        await dispose_engine()


async def _dump() -> int:
    settings = get_settings()
    async with get_session() as session:
        before = await ReleaseStatusRepository(session).database_identity()
    version = await asyncio.create_subprocess_exec(
        "pg_dump", "--version", stdout=asyncio.subprocess.PIPE
    )
    raw, _ = await version.communicate()
    if version.returncode != 0:
        raise ValueError("dump_tool")
    sys.stderr.write("WW_PG_DUMP_VERSION=" + raw.decode().strip() + "\n")
    sys.stderr.flush()
    env = os.environ.copy()
    env["PGPASSWORD"] = settings.postgres_password.get_secret_value()
    process = await asyncio.create_subprocess_exec(
        "pg_dump",
        "-Fc",
        "-h",
        settings.postgres_host,
        "-p",
        str(settings.postgres_port),
        "-U",
        settings.postgres_user,
        "-d",
        settings.postgres_db,
        stdout=sys.stdout.buffer,
        stderr=asyncio.subprocess.DEVNULL,
        env=env,
    )
    try:
        result = await asyncio.wait_for(process.wait(), 600)
    finally:
        if process.returncode is None:
            process.terminate()
            try:
                await asyncio.wait_for(process.wait(), 2)
            except TimeoutError:
                process.kill()
                await process.wait()
    if result != 0:
        return result
    async with get_session() as session:
        after = await ReleaseStatusRepository(session).database_identity()
    if before != after:
        raise ValueError("dump_database_changed")
    sys.stderr.write("WW_PG_DUMP_DATABASE=" + json.dumps(after, sort_keys=True) + "\n")
    sys.stderr.flush()
    return 0


async def main() -> int:
    try:
        mode = sys.argv[1:] or ["inspect"]
        if mode == ["dump"]:
            return await dump()
        if mode not in (["inspect"], ["schema"], ["invalidate-freshness"]):
            raise ValueError("probe_operation")
        operation = inspect() if mode == ["inspect"] else metadata(mode == ["invalidate-freshness"])
        result = await asyncio.wait_for(operation, timeout=10)
    except Exception:
        sys.stdout.write(json.dumps({"ready": False, "stage": "managed_probe"}) + "\n")
        return 1
    sys.stdout.write(json.dumps(result) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
