"""Bounded aggregate diagnostics on the existing ops path; never delivery state.

Shared Redis JSON is disposable telemetry (like ops:last_backup), not a new SQL
schema, intent history or recovery source. If Redis is down, a process-local
fallback still logs aggregated repeated failures. No domain/UUID/payload is stored.
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
from dataclasses import dataclass, replace
from datetime import UTC, datetime

from redis.asyncio import Redis

from src.config.limits import Limits
from src.db.repositories.whois_intents import IntentSnapshot, WhoisIntentRepository
from src.db.session import get_session
from src.services.whois_intent_publisher import TickProgress

logger = logging.getLogger(__name__)
HEALTH_KEY = "ops:whois_intents"


@dataclass(slots=True)
class HealthState:
    observed_at: float = 0
    last_successful_tick: float = 0
    error_streak: int = 0
    last_report_at: float = 0
    last_alert_at: float = 0
    unhealthy: bool = False

    def payload(self) -> dict[str, object]:
        return {
            "observed_at": self.observed_at,
            "last_successful_tick": self.last_successful_tick,
            "error_streak": self.error_streak,
            "last_report_at": self.last_report_at,
            "last_alert_at": self.last_alert_at,
            "unhealthy": self.unhealthy,
        }


def _previous(raw: str | bytes | None) -> HealthState:
    if raw is None:
        return HealthState()
    if len(raw) > 8192:
        raise ValueError("invalid_ops_state")
    value: object = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("invalid_ops_state")
    values: list[float] = []
    for key in ("observed_at", "last_successful_tick", "last_report_at", "last_alert_at"):
        number = value.get(key)
        if (
            isinstance(number, bool)
            or not isinstance(number, int | float)
            or not math.isfinite(number)
            or number < 0
        ):
            raise ValueError("invalid_ops_state")
        values.append(float(number))
    streak, unhealthy = value.get("error_streak"), value.get("unhealthy")
    if (
        (not isinstance(streak, int) or isinstance(streak, bool))
        or not 0 <= streak <= 2**31 - 1
        or not isinstance(unhealthy, bool)
    ):
        raise ValueError("invalid_ops_state")
    return HealthState(values[0], values[1], streak, values[2], values[3], unhealthy)


async def collect_snapshot() -> IntentSnapshot:
    async with get_session() as session:
        return await WhoisIntentRepository(session).snapshot()


class WhoisIntentHealth:
    def __init__(self, limits: Limits):
        self.limits = limits
        self.state = HealthState()
        self.snapshot: IntentSnapshot | None = None
        self.sampled_at = 0.0

    def _advance(
        self, previous: HealthState, progress: TickProgress, now: float
    ) -> tuple[HealthState, str | None]:
        state = replace(previous)
        state.observed_at = now
        if progress.confirmed and not progress.errors:
            state.last_successful_tick = max(state.last_successful_tick, now)
        if progress.errors:
            state.error_streak = min(state.error_streak + sum(progress.errors.values()), 2**31 - 1)
        elif progress.confirmed or (
            self.snapshot is not None and self.snapshot.active_count == 0 and self.sampled_at == now
        ):
            state.error_streak = 0
        # Empty backoff ticks neither increment nor reset a failed-work streak.
        aged_backlog = bool(
            self.snapshot
            and self.snapshot.active_count >= self.limits.whois_intent_health_backlog_count
            and self.snapshot.oldest_age_seconds
            >= self.limits.whois_intent_health_backlog_age_seconds
        )
        state.unhealthy = (
            state.error_streak >= self.limits.whois_intent_health_failure_threshold or aged_backlog
        )
        event = None
        if state.unhealthy and (
            not previous.unhealthy
            or now - previous.last_alert_at >= self.limits.whois_intent_health_repeat_seconds
        ):
            state.last_alert_at = now
            event = "whois_intent_health_degraded"
        elif previous.unhealthy and not state.unhealthy:
            event = "whois_intent_health_recovered"
        elif now - state.last_report_at >= self.limits.whois_intent_diagnostics_seconds:
            event = "whois_intent_health_snapshot"
        if event:
            state.last_report_at = now
        return state, event

    async def observe(self, redis: Redis[str], progress: TickProgress) -> None:
        now = datetime.now(UTC).timestamp()
        if (
            self.snapshot is None
            or progress.confirmed > 0
            or bool(progress.errors)
            or now - self.sampled_at >= self.limits.whois_intent_diagnostics_seconds
        ):
            try:
                async with asyncio.timeout(self.limits.whois_intent_operation_timeout_seconds):
                    self.snapshot = await collect_snapshot()
                self.sampled_at = now
            except Exception:
                progress.errors["snapshot_unavailable"] = 1
        state, event = self._advance(self.state, progress, now)
        try:
            # One bounded optimistic update, no retry loop. This is diagnostic data only.
            async with asyncio.timeout(self.limits.whois_intent_operation_timeout_seconds):
                async with redis.pipeline(transaction=True) as pipe:
                    await pipe.watch(HEALTH_KEY)
                    previous = _previous(await pipe.get(HEALTH_KEY))
                    if self.state.observed_at > previous.observed_at:
                        previous = self.state  # Preserve failures observed during Redis downtime.
                    state, event = self._advance(previous, progress, now)
                    payload = state.payload() | {
                        "sampled_at": self.sampled_at,
                        "snapshot": self.snapshot.payload() if self.snapshot is not None else None,
                        "confirmed": progress.confirmed,
                        "superseded": progress.superseded,
                        "tick_errors": progress.errors,
                    }
                    pipe.multi()
                    pipe.set(
                        HEALTH_KEY,
                        json.dumps(payload),
                        ex=self.limits.whois_intent_health_state_ttl_seconds,
                    )
                    await pipe.execute()
        except Exception:
            # Redis outages cannot hide recurring publisher failures or trigger per-row spam.
            state, event = self._advance(self.state, progress, now)
        self.state = state
        if event:
            details = state.payload() | {
                "sampled_at": self.sampled_at,
                "snapshot": self.snapshot.payload() if self.snapshot is not None else None,
                "confirmed": progress.confirmed,
                "superseded": progress.superseded,
                "tick_errors": progress.errors,
            }
            log = logger.warning if event == "whois_intent_health_degraded" else logger.info
            log(event, extra={"whois_intents": details})


def ops_summary(raw: str | bytes | None) -> str:
    """Only whitelisted aggregate scalars are rendered; malformed/stale data is explicit."""
    try:
        state = _previous(raw)
        value: object = json.loads(raw or "null")
        if not isinstance(value, dict) or not isinstance(value.get("snapshot"), dict):
            return "WHOIS intents: unavailable"
        snapshot = value["snapshot"]
        count, age = snapshot.get("active_count"), snapshot.get("oldest_age_seconds")
        if (
            (not isinstance(count, int) or isinstance(count, bool))
            or count < 0
            or (not isinstance(age, int) or isinstance(age, bool))
            or age < 0
        ):
            return "WHOIS intents: unavailable"
        success = (
            datetime.fromtimestamp(state.last_successful_tick, UTC).isoformat()
            if state.last_successful_tick
            else "never"
        )
        sample = value.get("sampled_at")
        if (
            (not isinstance(sample, int | float) or isinstance(sample, bool))
            or not math.isfinite(sample)
            or sample < 0
        ):
            return "WHOIS intents: unavailable"
        sampled = datetime.fromtimestamp(sample, UTC).isoformat()
        attempts, completed = snapshot.get("attempts"), snapshot.get("retained_completed")
        if any(
            isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in (attempts, completed)
        ):
            return "WHOIS intents: unavailable"
        allowed = {
            "redis_unavailable",
            "publication_unknown",
            "job_missing",
            "job_terminal_without_receipt",
            "invalid_job",
            "parent_busy",
            "worker_lease_expired",
            "invalid_identity",
        }
        errors = snapshot.get("errors")
        if not isinstance(errors, dict) or set(errors) - allowed:
            return "WHOIS intents: unavailable"
        if any(isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in errors.values()):
            return "WHOIS intents: unavailable"
        error_text = ",".join(f"{key}:{errors[key]}" for key in sorted(errors)) or "none"
        return f"WHOIS intents: active {count} · oldest {age}s · attempts {attempts} · completed retained {completed} · errors {error_text} · streak {state.error_streak} · last successful publish tick {success} · sampled {sampled} · {'degraded' if state.unhealthy else 'ok'}"
    except (ValueError, TypeError, OverflowError):
        return "WHOIS intents: unavailable"
