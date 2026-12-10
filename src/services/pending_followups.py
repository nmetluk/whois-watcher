"""Best-effort WHOIS hints: preserve each original identity, no delivery guarantee."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from redis.asyncio import Redis

from src.utils.database_ids import valid_id
from src.utils.domains import registrable_domain
from src.utils.idn import normalize_domain

logger = logging.getLogger(__name__)
FOLLOWUP_TTL_SECONDS = 600


@dataclass(frozen=True, slots=True)
class FollowupHint:
    user_id: int
    original: str


def followup_key(domain: str) -> str:
    return f"pending_add_followup:{domain}"


async def register_pending_followup(redis: Redis[str], domain: str, user_id: int) -> None:
    """Versioned set member, canonical key; duplicate hint for same pair is harmless."""
    try:
        original = normalize_domain(domain)
        key = followup_key(registrable_domain(original))
        await redis.sadd(key, f"v1:{user_id}:{original}")
        await redis.expire(key, FOLLOWUP_TTL_SECONDS)
    except Exception:
        # The subscription/intent has already committed. Hint failure is not save failure.
        logger.warning("optional_followup_unavailable_after_commit")


def parse_hint(raw: object, key_domain: str) -> FollowupHint | None:
    """Read versioned originals and legacy user-id-only parent/original-key hints."""
    if isinstance(raw, bytes):
        try:
            raw = raw.decode("ascii")
        except UnicodeError:
            return None
    if not isinstance(raw, str) or len(raw) > 320:
        return None
    parts = raw.split(":")
    if len(parts) == 1:
        uid, original = parts[0], key_domain
    elif len(parts) == 3 and parts[0] == "v1":
        uid, original = parts[1:]
    else:
        return None
    if not uid.isascii() or not uid.isdecimal() or len(uid) > 19:
        return None
    identity = int(uid)
    if not valid_id(identity):
        return None
    try:
        normalized = normalize_domain(original)
        if normalized != original or registrable_domain(original) != registrable_domain(key_domain):
            return None
    except (ValueError, UnicodeError):
        return None
    return FollowupHint(identity, original)
