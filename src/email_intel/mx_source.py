"""Typed origin of MX used by a short-lived deep report, in existing JSONB."""

import json
from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError, field_validator

from src.db.models import EmailDeepCache, EmailIntelCache
from src.email_intel.freshness import DEEP_REPORT_MAX_AGE, MX_SOURCE_KEY, mx_observation_is_fresh


class MXRecordSource(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    host: str
    priority: int = Field(ge=0, le=65535)


class MXSource(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    version: Literal[1]
    domain: str
    observed_at: AwareDatetime
    records: tuple[MXRecordSource, ...]

    @field_validator("version", mode="before")
    @classmethod
    def version_is_integer(cls, value: object) -> int:
        if not isinstance(value, int) or isinstance(value, bool) or value != 1:
            raise ValueError("mx_source_version")
        return value

    def canonical_records(self) -> tuple[tuple[int, str], ...]:
        return tuple(sorted({(r.priority, r.host.lower().rstrip(".")) for r in self.records}))


def current_mx_source(cache: EmailIntelCache | None, *, now: datetime) -> MXSource | None:
    if cache is None or not isinstance(cache.mx_records, list):
        return None
    if (
        cache.is_reachable is False
        or cache.fail_count
        or cache.last_error
        or cache.last_result_code not in (None, "ok")
    ):
        return None
    success = cache.last_successful_check_at
    if not mx_observation_is_fresh(success, now=now) or cache.fetched_at != success:
        return None
    if cache.last_result_code == "ok" and cache.last_attempt_at != success:
        return None
    assert success is not None
    try:
        return MXSource(
            version=1,
            domain=cache.domain,
            observed_at=success,
            records=tuple(MXRecordSource.model_validate(record) for record in cache.mx_records),
        )
    except ValidationError:
        return None


def report_mx_source(cache: EmailDeepCache) -> MXSource | None:
    raw: object = cache.dane.get(MX_SOURCE_KEY) if isinstance(cache.dane, dict) else None
    try:
        # JSON-mode accepts the serialized aware timestamp/array while keeping
        # scalar types strict. No timestamp is synthesized for old reports.
        return MXSource.model_validate_json(json.dumps(raw, allow_nan=False))
    except (ValidationError, TypeError, ValueError):
        return None


def deep_report_is_fresh(
    cache: EmailDeepCache | None, intel: EmailIntelCache | None, *, now: datetime
) -> bool:
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    if cache is None or cache.fetched_at is None or cache.next_check_at is None:
        return False
    if cache.fetched_at.tzinfo is None or cache.next_check_at.tzinfo is None:
        return False
    age = now - cache.fetched_at
    if (
        not 0 <= age.total_seconds() < DEEP_REPORT_MAX_AGE.total_seconds()
        or cache.next_check_at <= now
    ):
        return False
    if cache.is_reachable is not True or cache.fail_count != 0 or cache.last_error is not None:
        return False
    origin, current = report_mx_source(cache), current_mx_source(intel, now=now)
    return (
        origin is not None
        and current is not None
        and origin.domain == current.domain == cache.domain
        and mx_observation_is_fresh(origin.observed_at, now=now)
        and origin.observed_at <= cache.fetched_at
        and origin.canonical_records() == current.canonical_records()
    )
