"""Mounted synthetic fixture, usable only in a newly allocated release sandbox.

No network lookup or production entry: the caller owns the complete empty PG/Redis
instance. Rows are future-due so ordinary live schedulers cannot race the fixture.
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import select

from src.db.models import (
    DNSCache,
    EmailIntelCache,
    SSLCache,
    UserDomain,
    WhoisCache,
    WhoisCheckDownloadBatch,
    WhoisCheckIntent,
)
from src.db.repositories import DomainRepository, UserRepository, WhoisCacheRepository
from src.db.repositories.whois_intents import WhoisIntentRepository
from src.db.session import dispose_engine, get_session

MODELS = (
    UserDomain,
    WhoisCheckIntent,
    WhoisCheckDownloadBatch,
    WhoisCache,
    DNSCache,
    SSLCache,
    EmailIntelCache,
)
_STARTED = time.monotonic()


def _stage(name: str) -> None:
    if __name__ == "__main__":
        # Fixed stage names and timing only, never SQL/env/row data. Wall timing
        # starts AFTER imports; CPU is process-total, not a wall/import estimate.
        elapsed = int((time.monotonic() - _STARTED) * 1000)
        cpu = int(time.process_time() * 1000)
        sys.stderr.write(
            f"OWNED_CONTINUITY_STAGE:{name}:wallAfterImports={elapsed}ms:cpu={cpu}ms\n"
        )
        sys.stderr.flush()


_stage("imports_ready")


async def snapshot() -> dict:
    _stage("snapshot")
    result = {}
    # A new transaction/session is essential: this observes committed rows, not
    # identity-map values retained by seed or the metadata reset process.
    async with get_session() as session:
        for model in MODELS:
            table = model.__table__
            rows = (await session.execute(select(table))).mappings().all()
            result[table.name] = sorted(
                [dict(row) for row in rows], key=lambda row: str(row.get("id", row.get("domain")))
            )
    return json.loads(json.dumps(result, default=str, sort_keys=True))


async def seed() -> dict:
    _stage("seed_transaction")
    async with get_session() as session:
        assert await session.scalar(select(UserDomain.id).limit(1)) is None
        user = await UserRepository(session).create(1122334455)
        names = ["release-" + str(i) + ".example.com" for i in range(6)]
        rows = await DomainRepository(session).bulk_add_created(user.id, names)
        assert len(rows) == 6
        for row in rows:
            row.track_ssl = row.track_dns = row.track_email = False
            row.is_muted = True
        now = datetime.now(UTC)
        future = now + timedelta(days=1)
        cache = WhoisCacheRepository(session)
        await cache.bulk_ensure(["example.com"])
        parent = await session.get(WhoisCache, "example.com")
        assert parent is not None
        parent.fetched_at = parent.last_successful_fetch_at = now - timedelta(hours=2)
        parent.last_result_code = "ok"
        parent.registrar = "Owned retained snapshot"
        parent.next_check_at = future
        repository = WhoisIntentRepository(session)
        for row in rows[:4]:
            await repository.stage_created(row, "webapp_import")
        await repository.stage_download(rows[4:])
        await session.flush()
        intents = list((await session.scalars(select(WhoisCheckIntent))).all())
        ordinary = sorted(
            [row for row in intents if row.source != "bot_download"], key=lambda r: r.id
        )
        for row, value in zip(
            ordinary, ("ready", "publishing", "awaiting_ack", "running"), strict=True
        ):
            row.state = value
            row.dispatch_epoch = 7
            row.attempts = 2
            row.next_attempt_at = future
            if value in ("publishing", "running"):
                row.lease_token, row.lease_until = uuid4(), future
        downloads = sorted(
            [r for r in intents if r.source == "bot_download"], key=lambda r: r.download_ordinal
        )
        batch = await session.get(WhoisCheckDownloadBatch, downloads[0].download_batch_id)
        assert batch is not None
        batch.next_ordinal = batch.accepted_count = 1
        batch.anchor_ordinal = batch.last_ordinal = 0
        batch.anchor_at = batch.last_eligible_at = future
        batch.next_attempt_at = future
        downloads[0].state = "awaiting_ack"
        downloads[0].initial_eligible_at = downloads[0].dispatch_eligible_at = future
        for row in downloads:
            row.next_attempt_at = future
        session.add_all(
            [
                DNSCache(
                    domain=names[0],
                    last_checked_at=now,
                    last_successful_check_at=now,
                    last_result_code="ok",
                    a_records=["192.0.2.1"],
                    next_check_at=future,
                ),
                SSLCache(
                    domain=names[0],
                    last_checked_at=now,
                    last_successful_check_at=now,
                    last_result_code="ok",
                    issuer_cn="Owned CA",
                    next_check_at=future,
                ),
                EmailIntelCache(
                    domain=names[0],
                    fetched_at=now,
                    last_attempt_at=now,
                    last_successful_check_at=now,
                    last_result_code="ok",
                    spf_record="v=spf1 -all",
                    next_check_at=future,
                ),
            ]
        )
    _stage("seed_committed")
    return await snapshot()


async def consume() -> dict:
    # Seed/snapshot run as bounded cold execs in an existing owned role. They
    # need only ORM/repositories, not this actual consumer/lookup/bot graph.
    # Keep real publication/consumption unchanged when consume is selected.
    _stage("consume_imports")
    from arq import create_pool
    from arq.connections import RedisSettings

    from src.config.limits import get_limits
    from src.config.settings import get_settings
    from src.services.whois_intent_publisher import publish_one
    from src.tasks.whois_intents import check_domain_intent

    _stage("consume_ready")
    limits = get_limits()
    async with get_session() as session:
        [row] = list(
            (
                await session.scalars(
                    select(WhoisCheckIntent).where(
                        WhoisCheckIntent.state == "ready",
                        WhoisCheckIntent.source == "webapp_import",
                    )
                )
            ).all()
        )
        identity, original_epoch = row.id, row.dispatch_epoch
        row.next_attempt_at = datetime.now(UTC) - timedelta(seconds=1)
    async with get_session() as session:
        [publication] = await WhoisIntentRepository(session).claim_general(1, limits)
    queue = await create_pool(RedisSettings.from_dsn(get_settings().redis_url))
    try:
        assert await publish_one(queue, publication, limits) in ("confirmed", "superseded")
        async with asyncio.timeout(20):
            while True:
                async with get_session() as session:
                    result = await session.get(WhoisCheckIntent, identity)
                    assert result is not None
                    if result.state == "completed":
                        assert result.outcome == "lookup_success"
                        assert result.dispatch_epoch == original_epoch
                        cache = await session.get(WhoisCache, result.target_domain)
                        assert cache is not None
                        assert cache.registrar == "Owned synthetic registrar"
                        assert cache.last_result_code == "ok"
                        break
                await asyncio.sleep(0.1)
        # A stale post-restart delivery must not change its valid SQL receipt/cache.
        before = await snapshot()
        await check_domain_intent({"limits": limits}, str(identity), original_epoch - 1)
        assert before == await snapshot()
        return {"completed": str(identity), "epoch": original_epoch, "stale_delivery_ignored": True}
    finally:
        await queue.aclose()


async def main() -> None:
    try:
        functions = {"seed": seed, "snapshot": snapshot, "consume": consume}
        _stage("dispatch")
        value = await functions[sys.argv[1]]()
        print("OWNED_CONTINUITY:" + json.dumps(value, sort_keys=True))
    finally:
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(main())
