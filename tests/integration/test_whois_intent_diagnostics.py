"""Indexed PostgreSQL snapshot and bounded real Redis shared ops reporting."""

import json
import logging
from datetime import UTC, datetime, timedelta
from unittest.mock import create_autospec

import pytest
import structlog
from redis.asyncio import Redis
from sqlalchemy import text, update

from src.db.models import WhoisCheckIntent
from src.db.repositories.whois_intents import SNAPSHOT_SQL, IntentSnapshot, WhoisIntentRepository
from src.services import whois_intent_health as health
from src.services.whois_intent_publisher import TickProgress
from src.tasks.whois_intents import publish_whois_intents
from tests.integration import test_whois_intents as intent_tests

protocol = intent_tests.protocol
stage = intent_tests.stage
due = intent_tests.due

pytestmark = pytest.mark.arq


@pytest.fixture
async def diagnostics(protocol, monkeypatch):
    # Real structlog→stdlib sink keeps caplog records inspectable without
    # replacing global application logging or swallowing structured fields.
    sink = structlog.wrap_logger(
        logging.getLogger(health.__name__),
        processors=[structlog.stdlib.render_to_log_kwargs],
        wrapper_class=structlog.stdlib.BoundLogger,
    )
    monkeypatch.setattr(health, "logger", sink)
    tx, user, queue, cfg = protocol
    redis = Redis(connection_pool=queue.connection_pool, decode_responses=True)
    await redis.delete(health.HEALTH_KEY)
    try:
        yield tx, user, queue, redis, cfg
    finally:
        await redis.delete(health.HEALTH_KEY)


def snapshot(*, count=20, age=100, errors=None, attempts=20):
    return IntentSnapshot(
        count,
        age,
        attempts,
        3,
        {"ready": count} if count else {},
        errors or {},
        4,
        datetime(2026, 1, 1, tzinfo=UTC),
    )


async def test_real_snapshot_counts_initial_tail_errors_attempts_age_completion_and_indexes(
    diagnostics,
):
    tx, user, queue, redis, cfg = diagnostics
    ordinary = await stage(
        tx, user, queue, cfg, [f"a.snapshot-{user.id}.com", f"b.snapshot-{user.id}.com"]
    )
    await stage(
        tx,
        user,
        queue,
        cfg,
        [f"c.snapshot-{user.id}.com", f"d.snapshot-{user.id}.com"],
        download=True,
    )
    async with tx() as session:
        now = await WhoisIntentRepository(session).clock()
        await session.execute(
            update(WhoisCheckIntent)
            .where(WhoisCheckIntent.id.in_([r.id for r in ordinary]))
            .values(created_at=now - timedelta(seconds=4000))
        )
        await session.execute(
            update(WhoisCheckIntent)
            .where(WhoisCheckIntent.id == ordinary[0].id)
            .values(attempts=3, last_error_code="job_missing")
        )
        await session.execute(
            update(WhoisCheckIntent)
            .where(WhoisCheckIntent.id == ordinary[1].id)
            .values(attempts=5, last_error_code="publication_unknown")
        )
    async with tx() as session:
        before = await WhoisIntentRepository(session).snapshot()
        assert before.active_count == 4 and before.oldest_age_seconds >= 4000
        assert before.attempts == 8 and before.max_attempts == 5 and before.states == {"ready": 4}
        assert before.errors == {"job_missing": 1, "publication_unknown": 1}
        receipt = await WhoisIntentRepository(session).claim_processing(ordinary[0].id, 0, cfg)
        await WhoisIntentRepository(session).complete(
            await WhoisIntentRepository(session).lock_receipt(receipt), success=True
        )
    async with tx() as session:
        after = await WhoisIntentRepository(session).snapshot()
        assert after.active_count == 3 and after.errors == {"publication_unknown": 1}
        assert after.retained_completed >= 1 and after.last_completed_at is not None
        await session.execute(text("SET LOCAL enable_seqscan=off"))
        plan = (await session.execute(text("EXPLAIN (FORMAT JSON) " + SNAPSHOT_SQL))).scalar_one()
        rendered = json.dumps(plan)
        assert "ix_whois_intents_due" in rendered
        assert "ix_whois_download_batches_due" in rendered
        assert "Index" in rendered and "download_batch_id" in rendered
    assert await redis.get(health.HEALTH_KEY) is None


@pytest.mark.parametrize(
    "code", ["publication_unknown", "job_missing", "job_terminal_without_receipt", "invalid_job"]
)
async def test_shared_repeated_errors_backoff_recovery_and_no_row_alert_spam(
    diagnostics, monkeypatch, caplog, code
):
    _, _, _, redis, cfg = diagnostics
    collect = create_autospec(health.collect_snapshot, return_value=snapshot(errors={code: 20}))
    monkeypatch.setattr(health, "collect_snapshot", collect)
    caplog.set_level("INFO", logger=health.__name__)
    for _ in range(9):
        # Recreated worker/process-local state uses the shared Redis streak.
        monitor = health.WhoisIntentHealth(cfg)
        await monitor.observe(redis, TickProgress(errors={code: 1}))
    assert monitor.state.error_streak == 9 and monitor.state.last_successful_tick == 0
    await monitor.observe(
        redis, TickProgress()
    )  # Empty backoff tick does not reset or count claims as success.
    assert monitor.state.error_streak == 9
    await monitor.observe(redis, TickProgress(errors={code: 1}))
    assert monitor.state.error_streak == 10 and monitor.state.unhealthy
    for _ in range(4):
        await monitor.observe(redis, TickProgress(errors={code: 1}))
    degraded = [r for r in caplog.records if r.message == "whois_intent_health_degraded"]
    assert len(degraded) == 1  # 14 failure observations, one aggregate signal, cooldown retained.
    payload = json.loads(await redis.get(health.HEALTH_KEY))
    assert payload["confirmed"] == 0 and payload["tick_errors"] == {code: 1}
    assert code in health.ops_summary(await redis.get(health.HEALTH_KEY))
    assert "domain" not in json.dumps(degraded[0].whois_intents)
    collect.return_value = snapshot(count=18, errors={})
    await monitor.observe(redis, TickProgress(confirmed=2))
    assert monitor.state.error_streak == 0 and not monitor.state.unhealthy
    assert monitor.state.last_successful_tick > 0
    assert len([r for r in caplog.records if r.message == "whois_intent_health_recovered"]) == 1
    assert "last successful publish tick" in health.ops_summary(await redis.get(health.HEALTH_KEY))


async def test_backlog_age_and_count_both_required_and_recovery(diagnostics, monkeypatch, caplog):
    _, _, _, redis, cfg = diagnostics
    collect = create_autospec(health.collect_snapshot, return_value=snapshot(count=1001, age=10))
    monkeypatch.setattr(health, "collect_snapshot", collect)
    caplog.set_level("INFO", logger=health.__name__)
    monitor = health.WhoisIntentHealth(cfg)
    await monitor.observe(redis, TickProgress(confirmed=1))
    assert not monitor.state.unhealthy  # New healthy large batches are not overdue work.
    collect.return_value = snapshot(count=10, age=4000)
    await monitor.observe(redis, TickProgress(confirmed=1))
    assert not monitor.state.unhealthy
    collect.return_value = snapshot(count=1001, age=4000)
    await monitor.observe(redis, TickProgress(confirmed=1))
    assert monitor.state.unhealthy and monitor.state.error_streak == 0
    assert "active 1001" in health.ops_summary(await redis.get(health.HEALTH_KEY))
    collect.return_value = snapshot(count=0, age=0)
    await monitor.observe(redis, TickProgress(confirmed=1))
    assert not monitor.state.unhealthy
    assert [r.message for r in caplog.records].count("whois_intent_health_degraded") == 1
    assert [r.message for r in caplog.records].count("whois_intent_health_recovered") == 1


async def test_actual_cron_publication_and_missing_job_retirement_are_reported(
    diagnostics, monkeypatch
):
    tx, user, queue, redis, cfg = diagnostics
    [row] = await stage(tx, user, queue, cfg, [f"cron-diagnostics-{user.id}.com"])
    monkeypatch.setattr(health, "get_session", tx)
    context = {"redis": queue, "sync_redis": redis, "limits": cfg}
    await publish_whois_intents(context)
    first = json.loads(await redis.get(health.HEALTH_KEY))
    assert first["confirmed"] == 1 and first["last_successful_tick"] > 0
    assert first["snapshot"]["active_count"] == 1
    jid = f"ww-whois-intent:{row.id.hex}:0"
    await queue.delete("arq:job:" + jid)
    await queue.zrem(queue.default_queue_name, jid)
    await due(tx, row.id)
    await publish_whois_intents(context)
    second = json.loads(await redis.get(health.HEALTH_KEY))
    assert (
        second["confirmed"] == 0 and second["last_successful_tick"] == first["last_successful_tick"]
    )
    assert second["tick_errors"] == {"job_missing": 1} and second["error_streak"] == 1
    assert second["snapshot"]["errors"] == {"job_missing": 1}
    # Missing Redis RPC replies are aggregated too, not warning per publication.
    await due(tx, row.id)

    async def unavailable(*args, **kwargs):
        raise ConnectionError("PRIVATE DOMAIN/PAYLOAD MUST NOT LOG")

    monkeypatch.setattr(queue, "enqueue_job", unavailable)
    await publish_whois_intents(context)
    third = json.loads(await redis.get(health.HEALTH_KEY))
    assert third["tick_errors"] == {"publication_unknown": 1} and third["error_streak"] == 2
    assert third["last_successful_tick"] == first["last_successful_tick"]


async def test_redis_down_fallback_is_aggregate_and_does_not_spam(diagnostics, monkeypatch, caplog):
    _, _, _, _, cfg = diagnostics
    collect = create_autospec(
        health.collect_snapshot, return_value=snapshot(errors={"publication_unknown": 20})
    )
    monkeypatch.setattr(health, "collect_snapshot", collect)
    redis = create_autospec(Redis, instance=True)
    redis.pipeline.side_effect = ConnectionError("private unavailable")
    caplog.set_level("WARNING", logger=health.__name__)
    monitor = health.WhoisIntentHealth(cfg)
    for _ in range(15):
        await monitor.observe(redis, TickProgress(errors={"publication_unknown": 20}))
    assert monitor.state.error_streak == 300 and monitor.state.last_successful_tick == 0
    assert len(caplog.records) == 1 and caplog.records[0].message == "whois_intent_health_degraded"


@pytest.mark.parametrize("raw", [None, "{}", "[]", "bad", '{"error_streak":true}', "x" * 9000])
async def test_malformed_ops_state_has_explicit_unavailable(raw):
    assert health.ops_summary(raw) == "WHOIS intents: unavailable"


async def test_many_failed_rows_one_tick_one_health_signal_not_success(
    diagnostics, monkeypatch, caplog
):
    _, _, _, redis, cfg = diagnostics
    monkeypatch.setattr(
        health,
        "collect_snapshot",
        create_autospec(health.collect_snapshot, return_value=snapshot(errors={"job_missing": 20})),
    )
    caplog.set_level("WARNING", logger=health.__name__)
    monitor = health.WhoisIntentHealth(cfg)
    await monitor.observe(redis, TickProgress(confirmed=1, errors={"job_missing": 20}))
    assert monitor.state.error_streak == 20 and monitor.state.unhealthy
    assert (
        monitor.state.last_successful_tick == 0
    )  # Partly failed tick is not clean publisher success.
    assert len(caplog.records) == 1
    assert caplog.records[0].whois_intents["confirmed"] == 1
    for _ in range(3):
        await monitor.observe(redis, TickProgress(errors={"job_missing": 20}))
    assert len(caplog.records) == 1


async def test_health_warning_cooldown_and_periodic_info_snapshot(diagnostics, monkeypatch, caplog):
    _, _, _, redis, cfg = diagnostics

    class Clock(datetime):
        instant = datetime(2026, 1, 1, tzinfo=UTC)

        @classmethod
        def now(cls, tz=None):
            return cls.instant

    monkeypatch.setattr(health, "datetime", Clock)
    collect = create_autospec(
        health.collect_snapshot, return_value=snapshot(errors={"job_missing": 20})
    )
    monkeypatch.setattr(health, "collect_snapshot", collect)
    caplog.set_level("INFO", logger=health.__name__)
    monitor = health.WhoisIntentHealth(cfg)
    await monitor.observe(redis, TickProgress(errors={"job_missing": 10}))
    assert len([r for r in caplog.records if r.levelname == "WARNING"]) == 1
    Clock.instant += timedelta(seconds=61)
    await monitor.observe(redis, TickProgress(errors={"job_missing": 1}))
    assert len([r for r in caplog.records if r.levelname == "WARNING"]) == 1
    assert (
        caplog.records[-1].message == "whois_intent_health_snapshot"
        and caplog.records[-1].levelname == "INFO"
    )
    Clock.instant += timedelta(seconds=240)
    await monitor.observe(redis, TickProgress(errors={"job_missing": 1}))
    assert len([r for r in caplog.records if r.levelname == "WARNING"]) == 2
