"""Private exec-only readiness probe; no HTTP route or Telegram/lookup initialization."""

from __future__ import annotations

import asyncio
import json
import sys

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
            if not marker.health_key:
                raise ValueError("health_key")
            ttl = await redis.pttl(marker.health_key)
            if ttl <= 0 or ttl > 6000:
                raise ValueError("heartbeat")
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


async def main() -> int:
    try:
        mode = sys.argv[1:] or ["inspect"]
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
