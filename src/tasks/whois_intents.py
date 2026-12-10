"""Durable intent ARQ entrypoints; no new pool/process lifecycle."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from src.db.repositories.whois_intents import WhoisIntentRepository
from src.db.session import get_session
from src.services.whois_intent_publisher import publish_tick
from src.tasks.check_domain import check_domain


async def publish_whois_intents(ctx: dict[str, Any]) -> None:
    await publish_tick(ctx["redis"], ctx["limits"])


async def cleanup_whois_intents(ctx: dict[str, Any]) -> None:
    async with get_session() as session:
        await WhoisIntentRepository(session).cleanup(ctx["limits"])


async def check_domain_intent(ctx: dict[str, Any], intent_id: str, epoch: int) -> None:
    if not isinstance(epoch, int) or isinstance(epoch, bool) or epoch < 0:
        return
    try:
        identity = UUID(intent_id)
    except (ValueError, TypeError, AttributeError):
        return
    async with get_session() as session:
        receipt = await WhoisIntentRepository(session).claim_processing(
            identity, epoch, ctx["limits"]
        )
    if receipt is None:
        return
    await check_domain(ctx, receipt.domain, receipt=receipt)
    # Normal return without a SQL receipt means parent mutex busy / stale claim.
    async with get_session() as session:
        await WhoisIntentRepository(session).parent_busy(receipt, ctx["limits"])
