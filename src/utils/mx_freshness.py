"""MX observation freshness: a schedule or a later failed attempt is not evidence."""

from datetime import UTC, datetime, timedelta

MX_MAX_AGE = timedelta(hours=24)


def mx_observation_is_fresh(observed_at: datetime | None, *, now: datetime) -> bool:
    """The upper boundary is exclusive. Unknown/future/naive observations refresh."""
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    if observed_at is None or observed_at.tzinfo is None or observed_at.utcoffset() is None:
        return False
    age = now.astimezone(UTC) - observed_at.astimezone(UTC)
    return timedelta(0) <= age < MX_MAX_AGE


# Shared with the on-demand report worker; independent from basic MX lifetime.
DEEP_REPORT_MAX_AGE = timedelta(minutes=10)
MX_SOURCE_KEY = "mx_source_v1"
