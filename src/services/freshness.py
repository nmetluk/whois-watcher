"""Truthful read-only retained-observation DTOs (ADR048). No I/O or error-text parsing."""

from datetime import UTC, datetime
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from src.db.models import DNSCache, EmailIntelCache, SSLCache, UserDomain, WhoisCache
from src.utils.freshness_codes import RESULT_CODES

State = Literal["never", "available", "stale", "failed", "partial", "negative", "unknown"]
Schedule = Literal["scheduled", "due", "not_scheduled", "disabled", "unknown"]
ErrorCode = Literal[
    "timeout",
    "rate_limited",
    "unavailable",
    "invalid_response",
    "partial",
    "disabled",
    "invalid_domain",
    "not_found",
    "unknown_error",
]
Cache = WhoisCache | DNSCache | SSLCache | EmailIntelCache


class DTO(BaseModel):
    model_config = ConfigDict(strict=True, alias_generator=to_camel, populate_by_name=True)


class RefreshError(DTO):
    code: ErrorCode


class Observation(DTO):
    target: str = Field(min_length=1, max_length=253, pattern=r"^[a-z0-9.-]+$")
    scope: Literal["registrable", "original"]
    last_success_at: datetime | None
    last_attempt_at: datetime | None
    next_check_at: datetime | None
    state: State
    schedule: Schedule
    work: Literal["pending", "unknown"] = "unknown"
    error: RefreshError | None = None


class FreshnessDTO(DTO):
    version: Literal[1] = 1
    as_of: AwareDatetime
    display_timezone: str
    whois: Observation
    dns: Observation
    ssl: Observation
    email: Observation


def display_timezone(value: str | None) -> str:
    try:
        if isinstance(value, str) and value:
            ZoneInfo(value)
            return value
    except (ZoneInfoNotFoundError, ValueError):
        pass
    return "UTC"


def _time(value: datetime | None) -> datetime | None:
    return (
        value.astimezone(UTC)
        if isinstance(value, datetime)
        and value.tzinfo is not None
        and value.utcoffset() is not None
        else None
    )


def _error(code: str) -> ErrorCode:
    if code in ("timeout", "connection_timeout"):
        return "timeout"
    if code in ("rate_limited", "partial", "disabled", "invalid_domain"):
        return code  # type: ignore[return-value]
    if code in ("nxdomain", "not_found", "no_records"):
        return "not_found"
    if code in ("parse_error", "parser_error", "invalid_certificate"):
        return "invalid_response"
    if code in (
        "network_error",
        "unavailable",
        "unsupported_tld",
        "dns_unreachable",
        "dns_error",
        "servfail",
        "resolver_unreachable",
        "connection_refused",
        "tls_handshake_failed",
    ):
        return "unavailable"
    return "unknown_error"


def _snapshot_evidence(cache: Cache) -> bool:
    """Explicit columns: sparse legacy data is ambiguous, not a never-checked row."""
    if isinstance(cache, WhoisCache):
        return any(
            v is not None
            for v in (
                cache.expires_at,
                cache.created_at_registrar,
                cache.updated_at_registrar,
                cache.registrar,
                cache.status,
                cache.name_servers,
                cache.raw_data,
                cache.registrant_name,
                cache.registrant_org,
                cache.registrant_country,
                cache.registrant_email,
                cache.contacts_data,
            )
        ) or bool(cache.registrant_is_redacted)
    if isinstance(cache, DNSCache):
        return (
            any(
                v is not None
                for v in (
                    cache.a_records,
                    cache.aaaa_records,
                    cache.ns_records,
                    cache.asn_set,
                    cache.is_reachable,
                    cache.resolver_used,
                    cache.last_changed_at,
                )
            )
            or cache.resolution_state not in (None, "unknown")
            or bool(cache.ns_mismatch_active)
        )
    if isinstance(cache, SSLCache):
        return any(
            v is not None
            for v in (
                cache.is_reachable,
                cache.has_certificate,
                cache.not_before,
                cache.not_after,
                cache.issuer_cn,
                cache.issuer_o,
                cache.subject_cn,
                cache.subject_alt_names,
                cache.serial_number,
                cache.fingerprint_sha256,
                cache.signature_algorithm,
            )
        )
    return any(
        v is not None
        for v in (
            cache.is_reachable,
            cache.mx_records,
            cache.spf_record,
            cache.spf_mode,
            cache.dmarc_policy,
            cache.dmarc_subpolicy,
            cache.dmarc_pct,
            cache.dkim_selectors,
        )
    )


def observation(
    cache: Cache | None,
    kind: str,
    target: str,
    *,
    now: datetime,
    enabled: bool = True,
    pending: bool = False,
) -> Observation:
    scope: Literal["registrable", "original"] = "registrable" if kind == "whois" else "original"
    if cache is None:
        return Observation(
            target=target,
            scope=scope,
            last_success_at=None,
            last_attempt_at=None,
            next_check_at=None,
            state="never",
            schedule="unknown" if enabled else "disabled",
            work="pending" if pending else "unknown",
        )
    payload = _snapshot_evidence(cache)
    code = cache.last_result_code
    failure = bool(cache.last_error or cache.fail_count)
    if isinstance(cache, WhoisCache):
        success_raw, attempt_raw = cache.last_successful_fetch_at, cache.fetched_at
    elif isinstance(cache, EmailIntelCache):
        success_raw, attempt_raw = cache.last_successful_check_at, cache.last_attempt_at
        if (
            code is None
            and cache.last_attempt_at is None
            and not failure
            and cache.fetched_at == success_raw
        ):
            attempt_raw = cache.fetched_at
    else:
        success_raw, attempt_raw = cache.last_successful_check_at, cache.last_checked_at
    success, attempt, next_at = _time(success_raw), _time(attempt_raw), _time(cache.next_check_at)
    invalid = any(
        raw is not None and converted is None
        for raw, converted in (
            (success_raw, success),
            (attempt_raw, attempt),
            (cache.next_check_at, next_at),
        )
    )
    invalid = (
        invalid
        or bool(
            isinstance(cache, EmailIntelCache)
            and ((code is None) != (cache.last_attempt_at is None))
        )
        or bool(success and success > now)
        or bool(attempt and attempt > now)
        or bool(success and attempt and success > attempt)
    )
    state: State = "unknown"
    error: RefreshError | None = RefreshError(code="unknown_error") if failure else None
    clean = bool(success and attempt == success and not failure)
    if code is None:
        if not invalid and clean:
            state = "stale" if next_at and next_at <= now else "available"
        elif not invalid and not any((success_raw, attempt_raw, failure, payload)):
            state = "never"
    elif not invalid and code in RESULT_CODES[kind] and attempt is not None:
        if code == "ok":
            if clean:
                state = "stale" if next_at and next_at <= now else "available"
        elif kind == "ssl" and code == "no_https":
            state, error = "negative", None
        else:
            state = "partial" if code == "partial" else "stale" if success else "failed"
            error = RefreshError(code=_error(code))
    if isinstance(cache, EmailIntelCache) and state == "available":
        from src.email_intel.freshness import mx_observation_is_fresh

        if cache.fetched_at != success_raw:
            state = "unknown"
        elif not mx_observation_is_fresh(success, now=now):
            state = "stale"
        elif cache.mx_records is None:
            state = "unknown"
    schedule: Schedule
    if not enabled:
        schedule = "disabled"
    elif cache.next_check_at is not None and next_at is None:
        schedule = "unknown"
    elif next_at is None:
        schedule = "not_scheduled"
    elif next_at <= now:
        schedule = "due"
    else:
        schedule = "scheduled"
    return Observation(
        target=target,
        scope=scope,
        last_success_at=success,
        last_attempt_at=attempt,
        next_check_at=next_at,
        state=state,
        schedule=schedule,
        work="pending" if pending else "unknown",
        error=error,
    )


def freshness(
    ud: UserDomain,
    whois: WhoisCache | None,
    dns: DNSCache | None,
    ssl: SSLCache | None,
    email: EmailIntelCache | None,
    *,
    now: datetime,
    timezone: str = "UTC",
    pending: bool = False,
    dns_enabled: bool = True,
) -> FreshnessDTO:
    return FreshnessDTO(
        as_of=now.astimezone(UTC),
        display_timezone=display_timezone(timezone),
        whois=observation(whois, "whois", ud.registrable_domain, now=now, pending=pending),
        dns=observation(
            dns,
            "dns",
            ud.domain,
            now=now,
            enabled=bool(dns_enabled and ud.track_dns and not ud.is_muted),
        ),
        ssl=observation(
            ssl, "ssl", ud.domain, now=now, enabled=bool(ud.track_ssl and not ud.is_muted)
        ),
        email=observation(
            email,
            "email_intel",
            ud.domain,
            now=now,
            enabled=bool(ud.track_email and not ud.is_muted),
        ),
    )
