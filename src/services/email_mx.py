"""Explicit bot actions may refresh MX; read-only portfolio shaping never does."""

from datetime import UTC, datetime
from typing import Any

from src.db.models import EmailIntelCache
from src.db.repositories import EmailIntelCacheRepository
from src.db.session import get_session
from src.email_intel.mx_source import current_mx_source


async def ensure_fresh_mx(ctx: dict[str, Any], domain: str) -> EmailIntelCache | None:
    async with get_session() as session:
        cached = await EmailIntelCacheRepository(session).get(domain)
    if current_mx_source(cached, now=datetime.now(UTC)) is not None:
        return cached

    # Reuse the normal resolver/settings, cache acceptance and notice path.
    # Import locally to avoid a formatter/service/worker import cycle.
    from src.tasks.check_email_intel import check_email_intel

    await check_email_intel(ctx, domain)
    async with get_session() as session:
        refreshed = await EmailIntelCacheRepository(session).get(domain)
    return refreshed if current_mx_source(refreshed, now=datetime.now(UTC)) else None
