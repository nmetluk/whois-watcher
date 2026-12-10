"""Independent Wishlist HTTP contracts; repositories own all database access."""

from datetime import UTC, datetime
from typing import Any

from arq import ArqRedis

from src.bot.validators import is_valid_domain
from src.config.limits import Limits
from src.db.models import WhoisCache, Wishlist
from src.db.repositories import WhoisCacheRepository, WishlistRepository
from src.db.repositories.whois_intents import IntentSource, WhoisIntentRepository
from src.utils.domains import registrable_domain
from src.utils.idn import from_punycode, normalize_domain


class WishlistValidationError(ValueError):
    pass


class WishlistLimitError(Exception):
    pass


class WishlistQueueError(Exception):
    pass


def wishlist_domain(value: object) -> str:
    if not isinstance(value, str) or not is_valid_domain(value):
        raise WishlistValidationError("invalid_domain")
    normalized = normalize_domain(value)
    if not is_valid_domain(registrable_domain(normalized)):
        raise WishlistValidationError("invalid_domain")
    return normalized


def wishlist_page(limit: str = "50", offset: str = "0") -> tuple[int, int]:
    if (
        not limit.isascii()
        or not limit.isdecimal()
        or not offset.isascii()
        or not offset.isdecimal()
    ):
        raise WishlistValidationError("invalid_pagination")
    try:
        size, start = int(limit), int(offset)
    except ValueError:
        raise WishlistValidationError("invalid_pagination") from None
    if not 1 <= size <= 200 or not 0 <= start <= (1 << 63) - 1:
        raise WishlistValidationError("invalid_pagination")
    return size, start


def _date(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def wishlist_dto(
    row: Wishlist, cache: WhoisCache | None, *, now: datetime | None = None
) -> dict[str, Any]:
    known = bool(cache and (cache.last_successful_fetch_at or cache.expires_at or cache.registrar))
    registered = None
    # A successful query does not persist is_registered. Registries such as
    # DENIC can omit both expiry and registrar for a registered domain.
    if cache is not None and not cache.last_error and (cache.expires_at or cache.registrar):
        registered = True
    expiry = cache.expires_at if cache else None
    days = (
        (expiry.astimezone(UTC).date() - (now or datetime.now(UTC)).astimezone(UTC).date()).days
        if expiry
        else None
    )
    return {
        "id": -row.id,
        "name": row.domain,
        "unicode": from_punycode(row.domain),
        "registrableDomain": row.registrable_domain,
        "isSubdomain": row.is_subdomain,
        "isWishlist": True,
        "isRegistered": registered,
        "noData": not known,
        "registered": _date(cache.created_at_registrar if cache else None),
        "expires": _date(expiry),
        "updated": _date(cache.updated_at_registrar if cache else None),
        "daysLeft": days,
        "registrar": cache.registrar if cache else None,
        "flags": list(cache.status or []) if cache else [],
        "lastCheck": _date(cache.fetched_at if cache else None),
        "lookupError": bool(cache and cache.last_error),
        "addedAt": _date(row.added_at),
        "groups": [],
        "ssl": None,
        "dns": None,
        "email": None,
        "subCount": 0,
        "notify": {"expiry": False, "ns": False, "registrar": False, "status": False},
        "health": 0,
        "cost": 0,
    }


class WishlistMutationService:
    def __init__(
        self,
        wishlist: WishlistRepository,
        cache: WhoisCacheRepository,
        limits: Limits,
        queue: ArqRedis | None,
        *,
        intents: WhoisIntentRepository | None = None,
        source: IntentSource = "webapp_wishlist",
    ):
        self.wishlist = wishlist
        self.cache = cache
        self.limits = limits
        self.queue = queue
        self.intents = intents
        self.source = source

    async def list(
        self, uid: int, *, limit: int, offset: int, q: str = "", sort: str = "added"
    ) -> dict[str, Any]:
        rows, total = await self.wishlist.list_with_whois(
            uid, limit=limit, offset=offset, q=q, sort=sort
        )
        moment = datetime.now(UTC)
        return {
            "items": [wishlist_dto(w, c, now=moment) for w, c in rows],
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    async def add(self, uid: int, payload: object) -> dict[str, Any]:
        if not isinstance(payload, dict) or set(payload) != {"domain"}:
            raise WishlistValidationError("invalid_payload")
        domain = wishlist_domain(payload["domain"])
        result = {"ok": True, "domain": domain, "status": "already_wishlist"}
        if await self.wishlist.exists(uid, domain):
            return result
        if self.queue is None or self.intents is None:
            raise WishlistQueueError("queue_unavailable")
        await self.wishlist.lock_owner(uid)
        if await self.wishlist.exists(uid, domain):
            return result
        if await self.wishlist.count_by_user(uid) >= self.limits.max_domains_per_user:
            raise WishlistLimitError("limit_reached")
        if self.queue is None:
            raise WishlistQueueError("queue_unavailable")
        added = await self.wishlist.add(uid, domain)
        if added is None:
            return result
        parent = registrable_domain(domain)
        await self.cache.upsert(parent)
        await self.intents.stage_created(added, self.source)
        return result | {"status": "added"}

    async def remove(self, uid: int, raw_domain: object) -> dict[str, Any]:
        domain = wishlist_domain(raw_domain)
        return {"ok": True, "domain": domain, "removed": await self.wishlist.remove(uid, domain)}


class WebAppWishlistService(WishlistMutationService):
    """HTTP compatibility adapter over the shared Wishlist mutation contract."""
