"""Validated WebApp settings contracts; no HTTP or direct SQL."""

from __future__ import annotations

from dataclasses import dataclass
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from src.config.limits import Limits
from src.db.models import User, UserDomain
from src.db.repositories import DomainRepository, UserRepository, WishlistRepository

MAX_NOTIFY_DAYS_COUNT = 10
MAX_NOTIFY_DAY = 365
MAX_NOTIFY_HOUR = 23

USER_FIELDS = {
    "language": "language",
    "timezone": "timezone",
    "notifyHour": "notify_at_hour",
    "notifyDays": "notify_days",
    "notifySslDays": "notify_ssl_days_before",
    "subdomainIntervalDays": "subdomain_check_interval_days",
}
USER_ALIASES = {"notify_days": "notify_days", "notify_at_hour": "notify_at_hour"}
DOMAIN_BOOLEAN_FIELDS = frozenset(
    {
        "notify_expiry",
        "notify_ns_change",
        "notify_registrar_change",
        "notify_status_change",
        "notify_registrant_change",
        "notify_problem",
        "is_muted",
        "track_ssl",
        "notify_ssl_expiry",
        "notify_ssl_change_issuer",
        "track_dns",
        "notify_dns_a_change",
        "notify_dns_aaaa_change",
        "notify_dns_ns_change",
        "notify_dns_unreachable",
        "mute_ip_same_ns",
        "track_email",
        "notify_email_change",
        "track_subdomains",
        "notify_subdomain_new",
        "notify_subdomain_removed",
    }
)
DOMAIN_OVERRIDE_FIELDS = frozenset(
    {
        "notify_days",
        "notify_ssl_days_override",
        "subdomain_check_interval_override",
    }
)
SettingsValue = str | int | bool | list[int] | None


class SettingsValidationError(ValueError):
    """Invalid patch, before any write."""


class SettingsNotFoundError(LookupError):
    """Absent row or a different owner; deliberately indistinguishable."""


@dataclass(frozen=True, slots=True)
class ProfileIdentity:
    first_name: str | None = None
    last_name: str | None = None
    username: str | None = None


def _object_patch(data: object) -> dict[str, object]:
    if not isinstance(data, dict) or not data or not all(isinstance(k, str) for k in data):
        raise SettingsValidationError("patch must be a nonempty object")
    return data


def _integer(value: object, minimum: int, maximum: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or not minimum <= value <= maximum:
        raise SettingsValidationError("integer out of range")
    return value


def _days(value: object) -> list[int]:
    if not isinstance(value, list) or not 1 <= len(value) <= MAX_NOTIFY_DAYS_COUNT:
        raise SettingsValidationError("invalid days")
    return sorted({_integer(day, 1, MAX_NOTIFY_DAY) for day in value}, reverse=True)


def validate_user_patch(data: object, limits: Limits) -> dict[str, SettingsValue]:
    fields = USER_FIELDS | USER_ALIASES
    validated: dict[str, SettingsValue] = {}
    for key, value in _object_patch(data).items():
        if key not in fields or fields[key] in validated:
            raise SettingsValidationError("unknown or duplicate field")
        field = fields[key]
        if field == "language":
            if not isinstance(value, str) or value not in {"ru", "en"}:
                raise SettingsValidationError("invalid language")
            validated[field] = value
        elif field == "timezone":
            if not isinstance(value, str):
                raise SettingsValidationError("invalid timezone")
            try:
                ZoneInfo(value)
            except (ValueError, ZoneInfoNotFoundError) as exc:
                raise SettingsValidationError("invalid timezone") from exc
            validated[field] = value
        elif field == "notify_at_hour":
            validated[field] = _integer(value, 0, MAX_NOTIFY_HOUR)
        elif field == "subdomain_check_interval_days":
            validated[field] = _integer(value, 1, limits.max_subdomain_check_interval_days)
        else:
            validated[field] = _days(value)
    return validated


def validate_domain_patch(data: object, limits: Limits) -> dict[str, SettingsValue]:
    validated: dict[str, SettingsValue] = {}
    for key, value in _object_patch(data).items():
        if key in DOMAIN_BOOLEAN_FIELDS:
            if not isinstance(value, bool):
                raise SettingsValidationError("boolean required")
            validated[key] = value
        elif key in DOMAIN_OVERRIDE_FIELDS:
            validated[key] = (
                None
                if value is None
                else (
                    _integer(value, 1, limits.max_subdomain_check_interval_days)
                    if key == "subdomain_check_interval_override"
                    else _days(value)
                )
            )
        else:
            raise SettingsValidationError("unknown field")
    return validated


def user_settings_dto(user: User, limits: Limits) -> dict[str, object]:
    return {
        "language": user.language,
        "timezone": user.timezone,
        "notifyHour": user.notify_at_hour,
        "notifyDays": user.notify_days,
        "notifySslDays": user.notify_ssl_days_before,
        "subdomainIntervalDays": user.subdomain_check_interval_days,
        "limits": {"maxSubdomainIntervalDays": limits.max_subdomain_check_interval_days},
    }


def domain_settings_dto(domain: UserDomain, user: User, limits: Limits) -> dict[str, object]:
    # Explicit ORM access: schema drift fails loudly, never a getattr fallback.
    raw = {
        "notify_expiry": domain.notify_expiry,
        "notify_ns_change": domain.notify_ns_change,
        "notify_registrar_change": domain.notify_registrar_change,
        "notify_status_change": domain.notify_status_change,
        "notify_registrant_change": domain.notify_registrant_change,
        "notify_problem": domain.notify_problem,
        "is_muted": domain.is_muted,
        "track_ssl": domain.track_ssl,
        "notify_ssl_expiry": domain.notify_ssl_expiry,
        "notify_ssl_change_issuer": domain.notify_ssl_change_issuer,
        "track_dns": domain.track_dns,
        "notify_dns_a_change": domain.notify_dns_a_change,
        "notify_dns_aaaa_change": domain.notify_dns_aaaa_change,
        "notify_dns_ns_change": domain.notify_dns_ns_change,
        "notify_dns_unreachable": domain.notify_dns_unreachable,
        "mute_ip_same_ns": domain.mute_ip_same_ns,
        "track_email": domain.track_email,
        "notify_email_change": domain.notify_email_change,
        "track_subdomains": domain.track_subdomains,
        "notify_subdomain_new": domain.notify_subdomain_new,
        "notify_subdomain_removed": domain.notify_subdomain_removed,
        "notify_days": domain.notify_days,
        "notify_ssl_days_override": domain.notify_ssl_days_override,
        "subdomain_check_interval_override": domain.subdomain_check_interval_override,
    }
    return {
        "domainId": domain.id,
        "settings": raw,
        "effective": {
            "notify_days": (
                domain.notify_days if domain.notify_days is not None else user.notify_days
            ),
            "notify_ssl_days": (
                domain.notify_ssl_days_override
                if domain.notify_ssl_days_override is not None
                else user.notify_ssl_days_before
            ),
            "subdomain_check_interval_days": (
                domain.subdomain_check_interval_override
                if domain.subdomain_check_interval_override is not None
                else user.subdomain_check_interval_days
            ),
        },
        "limits": {"maxSubdomainIntervalDays": limits.max_subdomain_check_interval_days},
    }


class WebAppSettingsService:
    def __init__(
        self,
        users: UserRepository,
        domains: DomainRepository,
        wishlist: WishlistRepository,
        limits: Limits,
    ) -> None:
        self.users = users
        self.domains = domains
        self.wishlist = wishlist
        self.limits = limits

    async def get_user(self, user_id: int, identity: ProfileIdentity) -> dict[str, object]:
        user = await self.users.get_by_id(user_id)
        if user is None:
            raise SettingsNotFoundError
        return {
            **user_settings_dto(user, self.limits),
            "profile": {
                "firstName": identity.first_name,
                "lastName": identity.last_name,
                "username": user.username if user.username is not None else identity.username,
                "domainsCount": await self.domains.count_by_user(user_id),
                "wishlistCount": await self.wishlist.count_by_user(user_id),
            },
        }

    async def patch_user(
        self, user_id: int, data: object, identity: ProfileIdentity
    ) -> dict[str, object]:
        fields = validate_user_patch(data, self.limits)
        await self.users.update_settings(user_id, **fields)
        return await self.get_user(user_id, identity)

    async def get_domain(self, user_id: int, domain_id: int) -> dict[str, object]:
        domain = await self.domains.get_by_id(user_id, domain_id)
        user = await self.users.get_by_id(user_id)
        if domain is None or user is None:
            raise SettingsNotFoundError
        return domain_settings_dto(domain, user, self.limits)

    async def patch_domain(self, user_id: int, domain_id: int, data: object) -> dict[str, object]:
        fields = validate_domain_patch(data, self.limits)
        if not await self.domains.update_owned_settings(user_id, domain_id, fields):
            raise SettingsNotFoundError
        return await self.get_domain(user_id, domain_id)

    async def legacy_toggle(self, user_id: int, domain_id: int, data: object) -> dict[str, object]:
        patch = _object_patch(data)
        if set(patch) - {"key", "enabled"} or not isinstance(patch.get("enabled"), bool):
            raise SettingsValidationError("enabled must be boolean")
        mapping = {
            "expiry": "notify_expiry",
            "ns": "notify_ns_change",
            "registrar": "notify_registrar_change",
            "status": "notify_status_change",
        }
        key = patch.get("key")
        if key is not None and (not isinstance(key, str) or key not in mapping):
            raise SettingsValidationError("invalid key")
        domain = await self.domains.get_by_id(user_id, domain_id)
        if domain is None:
            raise SettingsNotFoundError
        enabled = patch["enabled"] is True
        if isinstance(key, str):
            if not await self.domains.update_owned_settings(
                user_id, domain_id, {mapping[key]: enabled}
            ):
                raise SettingsNotFoundError
        elif not await self.domains.toggle_notifications(user_id, domain.domain, enabled=enabled):
            raise SettingsNotFoundError
        return {
            "ok": True,
            "domain_id": domain_id,
            "domain": domain.domain,
            "enabled": enabled,
            "key": key,
        }
