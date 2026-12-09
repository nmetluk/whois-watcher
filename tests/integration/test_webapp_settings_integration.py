"""Settings round-trip against real PostgreSQL, including null and ownership."""

from __future__ import annotations

import os

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.config.limits import Limits
from src.db.repositories import DomainRepository, UserRepository, WishlistRepository
from src.services.webapp_settings import (
    DOMAIN_BOOLEAN_FIELDS,
    ProfileIdentity,
    SettingsNotFoundError,
    SettingsValidationError,
    WebAppSettingsService,
)

pytestmark = pytest.mark.arq


def service(session: AsyncSession) -> WebAppSettingsService:
    return WebAppSettingsService(
        UserRepository(session), DomainRepository(session), WishlistRepository(session), Limits()
    )


async def test_user_domain_settings_postgres_roundtrip_and_ownership(
    real_db_session: AsyncSession,
) -> None:
    if os.getenv("CI") != "1":
        pytest.skip("real PostgreSQL services required")
    session = real_db_session
    users = UserRepository(session)
    owner = await users.create(9_805_001, username="settings-owner")
    other = await users.create(9_805_002)
    owner_id, other_id = owner.id, other.id
    domain = await DomainRepository(session).add(owner_id, "settings.example")
    domain_id = domain.id
    await DomainRepository(session).add(other_id, "foreign-settings.example")
    await WishlistRepository(session).add(owner_id, "wish-settings.example")
    await WishlistRepository(session).add(other_id, "foreign-wish-settings.example")
    await session.commit()
    try:
        prefs = {
            "language": "en",
            "timezone": "Europe/Moscow",
            "notifyHour": 0,
            "notifyDays": [1, 90, 1],
            "notifySslDays": [3, 14, 3],
            "subdomainIntervalDays": 19,
        }
        await service(session).patch_user(owner_id, prefs, ProfileIdentity())
        raw = dict.fromkeys(DOMAIN_BOOLEAN_FIELDS, False) | {
            "notify_days": [7, 45, 7],
            "notify_ssl_days_override": [1, 12],
            "subdomain_check_interval_override": 4,
        }
        await service(session).patch_domain(owner_id, domain_id, raw)
        await session.commit()
        async with AsyncSession(session.bind, expire_on_commit=False) as read:
            dto = await service(read).get_user(owner_id, ProfileIdentity())
            assert dto["language"] == "en"
            assert dto["notifyDays"] == [90, 1]
            assert dto["notifyHour"] == 0
            assert dto["notifySslDays"] == [14, 3]
            assert dto["timezone"] == "Europe/Moscow"
            assert dto["subdomainIntervalDays"] == 19
            assert dto["profile"]["domainsCount"] == dto["profile"]["wishlistCount"] == 1
            other_dto = await service(read).get_user(other_id, ProfileIdentity())
            assert other_dto["language"] == "ru"
            saved = await service(read).get_domain(owner_id, domain_id)
            assert all(saved["settings"][key] is False for key in DOMAIN_BOOLEAN_FIELDS)
            assert saved["effective"] == {
                "notify_days": [45, 7],
                "notify_ssl_days": [12, 1],
                "subdomain_check_interval_days": 4,
            }
            with pytest.raises(SettingsNotFoundError):
                await service(read).get_domain(owner_id, 1 << 63)
            with pytest.raises(SettingsNotFoundError):
                await service(read).get_domain(other_id, domain_id)
            with pytest.raises(SettingsNotFoundError):
                await service(read).patch_domain(other_id, domain_id, {"notify_expiry": True})
            with pytest.raises(SettingsValidationError):
                await service(read).patch_user(
                    owner_id, {"language": "ru", "notifyHour": True}, ProfileIdentity()
                )
            assert (await service(read).get_user(owner_id, ProfileIdentity()))["language"] == "en"
            with pytest.raises(SettingsValidationError):
                await service(read).patch_domain(
                    owner_id, domain_id, {"is_muted": True, "notify_days": []}
                )
            assert (await service(read).get_domain(owner_id, domain_id))["settings"][
                "is_muted"
            ] is False
        await service(session).patch_domain(
            owner_id,
            domain_id,
            {
                "notify_days": None,
                "notify_ssl_days_override": None,
                "subdomain_check_interval_override": None,
            },
        )
        await session.commit()
        async with AsyncSession(session.bind, expire_on_commit=False) as read:
            reset = await service(read).get_domain(owner_id, domain_id)
            assert reset["settings"]["notify_days"] is None
            assert reset["settings"]["notify_ssl_days_override"] is None
            assert reset["settings"]["subdomain_check_interval_override"] is None
            assert reset["effective"] == {
                "notify_days": [90, 1],
                "notify_ssl_days": [14, 3],
                "subdomain_check_interval_days": 19,
            }
    finally:
        await users.delete(owner_id)
        await users.delete(other_id)
        await session.commit()
