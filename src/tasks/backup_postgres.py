"""Thin ordinary-backup ARQ entry; drill eligibility is a separate contract."""

from __future__ import annotations

import dataclasses
import json
from typing import Any, cast

import structlog
from redis.asyncio import Redis

from src.config.limits import Limits, get_limits
from src.config.settings import Settings, get_settings
from src.services.backup_producer import BackupProducer, SnapshotEnrichment
from src.services.restore_dispatch import RestoreDrillService

logger = structlog.get_logger(__name__)


async def backup_postgres(ctx: dict[str, Any]) -> dict[str, Any]:
    settings = ctx.get("settings")
    if not isinstance(settings, Settings):
        settings = get_settings()
    limits = ctx.get("limits")
    if not isinstance(limits, Limits):
        limits = get_limits()
    enrichment = ctx.get("restore_backup_enrichment")
    service = ctx.get("restore_drill_service")
    if settings.restore_drill_enabled and isinstance(service, RestoreDrillService):
        enrichment = await service.enrichment()
    producer = BackupProducer(
        settings, limits, enrichment if isinstance(enrichment, SnapshotEnrichment) else None
    )
    result = await producer.run()  # Cancellation is not converted into ordinary failure/success.
    value = dataclasses.asdict(result)
    redis = cast("Redis[str] | None", ctx.get("sync_redis") or ctx.get("redis"))
    if redis is not None:
        try:
            await redis.set("ops:last_backup", json.dumps(value, ensure_ascii=False), ex=7200)
        except Exception:
            logger.warning("backup_status_unavailable")
    return {"status": "success" if result.ok else "failed", **value}


__all__ = ["backup_postgres"]
