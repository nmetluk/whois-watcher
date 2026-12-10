"""HTTP settings contracts with real ORM values and autospec repositories."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from unittest.mock import call, create_autospec

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.webapp import api
from src.bot.webapp.auth import WebAppAuthResult
from src.bot.webapp.dependencies import WEBAPP_AUTH, WEBAPP_LIMITS, WEBAPP_USER
from src.config.limits import Limits
from src.db.models import User, UserDomain
from src.db.repositories import DomainRepository, UserRepository, WishlistRepository
from src.services.webapp_settings import (
    DOMAIN_BOOLEAN_FIELDS,
    DOMAIN_OVERRIDE_FIELDS,
    USER_ALIASES,
    USER_FIELDS,
    domain_settings_dto,
    user_settings_dto,
)
from tests.webapp_helpers import admitted_limiter
from tests.webapp_rate_helpers import signed_client


def make_user() -> User:
    return User(
        id=17,
        telegram_id=1700,
        username="owner",
        language="ru",
        timezone="UTC",
        notify_at_hour=9,
        notify_days=[30, 7, 1],
        notify_ssl_days_before=[14, 7, 3, 1],
        subdomain_check_interval_days=7,
    )


def make_domain() -> UserDomain:
    return UserDomain(
        id=23,
        user_id=17,
        domain="example.com",
        registrable_domain="example.com",
        **dict.fromkeys(DOMAIN_BOOLEAN_FIELDS, True),
        notify_days=None,
        notify_ssl_days_override=None,
        subdomain_check_interval_override=None,
    )


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch):
    user, domain = make_user(), make_domain()
    users = create_autospec(UserRepository, instance=True)
    domains = create_autospec(DomainRepository, instance=True)
    wishlist = create_autospec(WishlistRepository, instance=True)
    users.get_by_id.return_value = user
    domains.get_by_id.side_effect = lambda uid, did: domain if (uid, did) == (17, 23) else None
    domains.count_by_user.return_value = 1200
    wishlist.count_by_user.return_value = 700

    async def patch_user(uid, **fields):
        assert uid == 17
        for key, value in fields.items():
            setattr(user, key, value)

    async def patch_domain(uid, did, fields):
        if (uid, did) != (17, 23):
            return False
        for key, value in fields.items():
            setattr(domain, key, value)
        return True

    async def toggle(uid, name, *, enabled):
        assert (uid, name) == (17, "example.com")
        from src.db.repositories.domains import DEFAULT_NOTIFICATION_FLAGS

        for field, default in DEFAULT_NOTIFICATION_FLAGS.items():
            setattr(domain, field, default if enabled else False)
        return True

    users.update_settings.side_effect = patch_user
    domains.update_owned_settings.side_effect = patch_domain
    domains.toggle_notifications.side_effect = toggle

    @asynccontextmanager
    async def session() -> AsyncIterator[AsyncSession]:
        yield create_autospec(AsyncSession, instance=True)

    monkeypatch.setattr(api, "get_session", session)
    for name, cls, result in [
        ("UserRepository", UserRepository, users),
        ("DomainRepository", DomainRepository, domains),
        ("WishlistRepository", WishlistRepository, wishlist),
    ]:
        monkeypatch.setattr(api, name, create_autospec(cls, return_value=result))
    monkeypatch.setattr(api, "audit", create_autospec(api.audit))
    return user, domain, users, domains, wishlist


@asynccontextmanager
async def client_for(
    identity: WebAppAuthResult | None = WebAppAuthResult(
        telegram_id=1700, first_name="Actual", last_name="Owner"
    ),
    *,
    with_limits: bool = True,
) -> AsyncIterator[TestClient]:
    @web.middleware
    async def user_middleware(request, handler):
        request[WEBAPP_USER] = make_user()  # stale auth snapshot, not the repository's updated row
        request[WEBAPP_AUTH] = identity
        return await handler(request)

    root = web.Application(middlewares=[user_middleware])
    if with_limits:
        root[WEBAPP_LIMITS] = Limits(max_subdomain_check_interval_days=100)
    root.add_routes(api.routes)
    async with TestClient(TestServer(root)) as client:
        yield client


def test_contract_whitelist_matches_real_schema():
    assert set(USER_FIELDS.values()) | set(USER_ALIASES.values()) <= set(
        User.__table__.columns.keys()
    )
    assert (
        set(UserDomain.__table__.columns.keys()) >= DOMAIN_BOOLEAN_FIELDS | DOMAIN_OVERRIDE_FIELDS
    )
    raw = domain_settings_dto(make_domain(), make_user(), Limits())["settings"]
    assert set(raw) == DOMAIN_BOOLEAN_FIELDS | DOMAIN_OVERRIDE_FIELDS
    assert "default_language" not in USER_FIELDS.values()


USER_CASES = [
    ("language", "en", "en"),
    ("timezone", "Europe/Moscow", "Europe/Moscow"),
    ("notifyHour", 0, 0),
    ("notifyHour", 23, 23),
    ("notifyDays", [1, 365, 1], [365, 1]),
    ("notifySslDays", [3, 14, 7], [14, 7, 3]),
    ("subdomainIntervalDays", 1, 1),
    ("subdomainIntervalDays", 100, 100),
    ("notify_days", [1, 7, 1], [7, 1]),
    ("notify_at_hour", 12, 12),
]


@pytest.mark.parametrize("key,value,expected", USER_CASES)
async def test_user_partial_patch_get_roundtrip(store, key, value, expected):
    user, _, users, domains, wishlist = store
    async with client_for() as client:
        before = await (await client.get("/settings")).json()
        response = await client.post("/settings", json={key: value})
        assert response.status == 200
        saved = await response.json()
        canonical = {"notify_days": "notifyDays", "notify_at_hour": "notifyHour"}.get(key, key)
        assert saved[canonical] == expected
        assert (await (await client.get("/settings")).json()) == saved
        for other in USER_FIELDS:
            if other != canonical:
                assert saved[other] == before[other]
        assert saved["profile"] == {
            "firstName": "Actual",
            "lastName": "Owner",
            "username": "owner",
            "domainsCount": 1200,
            "wishlistCount": 700,
        }
    users.update_settings.assert_awaited_once_with(
        17, **{(USER_FIELDS | USER_ALIASES)[key]: expected}
    )
    domains.count_by_user.assert_awaited_with(17)
    wishlist.count_by_user.assert_awaited_with(17)
    assert user.language == saved["language"]


BAD_USER_PATCHES = [
    None,
    [],
    {},
    "text",
    {"default_language": "en"},
    {"profile": {}},
    {"language": "de"},
    {"language": None},
    {"timezone": ""},
    {"timezone": "/etc/passwd"},
    {"timezone": "../UTC"},
    {"timezone": "Etc/../UTC"},
    {"timezone": "Not/AZone"},
    {"timezone": False},
    {"notifyDays": []},
    {"notifyDays": [0]},
    {"notifyDays": [366]},
    {"notifyDays": [True]},
    {"notifyDays": [1] * 11},
    {"notifyDays": ["7"]},
    {"notifyDays": [7.0]},
    {"notifyDays": None},
    {"notifyHour": -1},
    {"notifyHour": 24},
    {"notifyHour": True},
    {"notifyHour": "9"},
    {"notifyHour": 9.0},
    {"subdomainIntervalDays": 0},
    {"subdomainIntervalDays": 101},
    {"subdomainIntervalDays": False},
    {"notifyHour": 9, "notify_at_hour": 9},
    {"notifyDays": [7], "notify_days": [7]},
    {"language": "en", "notifyHour": 24},
    {"language": "en", "unknown": 1},
]


@pytest.mark.parametrize("patch", BAD_USER_PATCHES)
async def test_invalid_user_patch_has_no_partial_writes(store, patch):
    user, _, users, domains, _ = store
    before = user_settings_dto(user, Limits())
    async with client_for() as client:
        response = await client.post("/settings", json=patch)
        assert response.status == 400
    users.update_settings.assert_not_awaited()
    domains.update_owned_settings.assert_not_awaited()
    assert user_settings_dto(user, Limits()) == before


@pytest.mark.parametrize("field", sorted(DOMAIN_BOOLEAN_FIELDS))
async def test_every_boolean_preserves_false_and_partial_patch(store, field):
    _, domain, _, _, _ = store
    async with client_for() as client:
        before = (await (await client.get("/domain/23/settings")).json())["settings"]
        response = await client.patch("/domain/23/settings", json={field: False})
        assert response.status == 200
        result = await response.json()
        assert result["settings"] == {**before, field: False}
        assert await (await client.get("/domain/23/settings")).json() == result
    assert domain_settings_dto(domain, store[0], Limits())["settings"][field] is False


@pytest.mark.parametrize(
    "field,value,effective",
    [
        ("notify_days", [1, 30, 1], "notify_days"),
        ("notify_ssl_days_override", [3, 14, 3], "notify_ssl_days"),
        ("subdomain_check_interval_override", 12, "subdomain_check_interval_days"),
    ],
)
async def test_override_and_null_reset_to_user_default(store, field, value, effective):
    async with client_for() as client:
        inherited = await (await client.get("/domain/23/settings")).json()
        response = await client.patch("/domain/23/settings", json={field: value})
        assert response.status == 200
        saved = await response.json()
        expected = sorted(set(value), reverse=True) if isinstance(value, list) else value
        assert saved["settings"][field] == expected
        assert saved["effective"][effective] == expected
        response = await client.patch("/domain/23/settings", json={field: None})
        assert response.status == 200
        reset = await response.json()
        assert reset["settings"][field] is None
        assert reset["effective"][effective] == inherited["effective"][effective]
        assert await (await client.get("/domain/23/settings")).json() == reset


BAD_DOMAIN_PATCHES = [
    None,
    [],
    {},
    {"user_id": 18},
    {"note": "private"},
    {"is_muted": False, "notify_expiry": "false"},
    {"notify_days": []},
    {"notify_days": [True]},
    {"notify_ssl_days_override": [366]},
    {"subdomain_check_interval_override": True},
    {"subdomain_check_interval_override": 101},
    {"notify_expiry": None},
    {"track_dns": 0},
    {"track_ssl": 1.0},
]


@pytest.mark.parametrize("patch", BAD_DOMAIN_PATCHES)
async def test_invalid_domain_patch_never_updates_anything(store, patch):
    before = domain_settings_dto(store[1], store[0], Limits())
    async with client_for() as client:
        response = await client.patch("/domain/23/settings", json=patch)
        assert response.status == 400
    store[3].update_owned_settings.assert_not_awaited()
    assert domain_settings_dto(store[1], store[0], Limits()) == before


@pytest.mark.parametrize(
    "method,path",
    [
        ("get", "/domain/24/settings"),
        ("patch", "/domain/24/settings"),
        ("post", "/domain/24/toggle"),
    ],
)
async def test_foreign_or_missing_domain_is_404(store, method, path):
    async with client_for() as client:
        response = await client.request(
            method, path, json={"is_muted": False} if method == "patch" else {"enabled": False}
        )
        assert response.status == 404
        assert await response.json() == {"error": "not_found"}
    assert store[1].is_muted is True


@pytest.mark.parametrize("value", ["false", 0, 1, None, [], {}, 1.0])
async def test_legacy_enabled_is_strict(store, value):
    async with client_for() as client:
        response = await client.post("/domain/23/toggle", json={"enabled": value})
        assert response.status == 400
    store[3].update_owned_settings.assert_not_awaited()
    store[3].toggle_notifications.assert_not_awaited()


@pytest.mark.parametrize("key", [None, "expiry", "ns", "registrar", "status"])
@pytest.mark.parametrize("enabled", [False, True])
async def test_legacy_toggle_semantics_and_unmute_preserve_flags(store, key, enabled):
    async with client_for() as client:
        response = await client.post("/domain/23/toggle", json={"enabled": enabled, "key": key})
        assert response.status == 200
        raw = (await (await client.get("/domain/23/settings")).json())["settings"]
        assert raw["is_muted"] is True
        fields = {
            "expiry": "notify_expiry",
            "ns": "notify_ns_change",
            "registrar": "notify_registrar_change",
            "status": "notify_status_change",
        }
        if key is None:
            for field in fields.values():
                assert raw[field] is (field != "notify_ns_change" if enabled else False)
        else:
            assert raw[fields[key]] is enabled
        response = await client.patch("/domain/23/settings", json={"is_muted": False})
        assert response.status == 200
        assert (await response.json())["settings"] == {**raw, "is_muted": False}


@pytest.mark.parametrize(
    "method,path",
    [("post", "/settings"), ("patch", "/domain/23/settings"), ("post", "/domain/23/toggle")],
)
async def test_malformed_json_is_400_before_writes(store, method, path):
    async with client_for() as client:
        response = await client.request(
            method, path, data="{broken", headers={"Content-Type": "application/json"}
        )
        assert response.status == 400
    store[2].update_settings.assert_not_awaited()
    store[3].update_owned_settings.assert_not_awaited()


async def test_auth_and_cors_still_required():
    from src.config.settings import Settings

    app = api.create_webapp_app(
        rate_limiter=admitted_limiter(), settings=Settings(webapp_origin="https://app.example")
    )
    async with TestClient(TestServer(app)) as client:
        for path in ("/settings", "/domain/23/settings"):
            response = await client.get(path, headers={"Origin": "https://app.example"})
            assert response.status == 401
            assert response.headers["Access-Control-Allow-Origin"] == "https://app.example"
        response = await client.options(
            "/domain/23/settings",
            headers={"Origin": "https://app.example", "Access-Control-Request-Method": "PATCH"},
        )
        assert response.status == 204
        assert "PATCH" in response.headers["Access-Control-Allow-Methods"]
        response = await client.options(
            "/domain/23/settings", headers={"Origin": "https://evil.example"}
        )
        assert "Access-Control-Allow-Origin" not in response.headers


async def test_profile_missing_names_is_explicit_null_and_no_private_fields(store):
    store[0].username = None
    async with client_for(None) as client:
        response = await client.get("/settings")
        data = await response.json()
        assert data["profile"] == {
            "firstName": None,
            "lastName": None,
            "username": None,
            "domainsCount": 1200,
            "wishlistCount": 700,
        }
        assert not {"id", "telegram_id", "note", "is_blocked"} & set(data)


@pytest.mark.parametrize(
    "field",
    ["id", "telegram_id", "domainsCount", "wishlistCount", "limits", "notify_ssl_days_before"],
)
async def test_readonly_and_non_alias_user_fields_are_rejected(store, field):
    async with client_for() as client:
        response = await client.post("/settings", json={"language": "en", field: 1})
        assert response.status == 400
    store[2].update_settings.assert_not_awaited()


@pytest.mark.parametrize("field", sorted(DOMAIN_BOOLEAN_FIELDS))
async def test_each_boolean_rejects_numeric_coercion(store, field):
    async with client_for() as client:
        response = await client.patch("/domain/23/settings", json={field: 1})
        assert response.status == 400
    store[3].update_owned_settings.assert_not_awaited()


def test_domain_whitelist_covers_existing_notification_schema():
    expected = {
        column.name
        for column in UserDomain.__table__.columns
        if column.name.startswith(("notify_", "track_"))
        or column.name in {"is_muted", "mute_ip_same_ns", "subdomain_check_interval_override"}
    }
    assert expected == DOMAIN_BOOLEAN_FIELDS | DOMAIN_OVERRIDE_FIELDS


SETTINGS_WRITES = [
    ("PATCH", "/settings", "subdomainIntervalDays"),
    ("POST", "/settings", "subdomainIntervalDays"),
    ("PATCH", "/domain/23/settings", "subdomain_check_interval_override"),
]


@pytest.mark.parametrize("mounted", [False, True])
@pytest.mark.parametrize("method,path,key", SETTINGS_WRITES)
async def test_public_settings_reject_active_cap_before_update_and_audit(
    store, monkeypatch, mounted, method, path, key
):
    user, domain, users, domains, _ = store
    session_factory = api.get_session
    limiter = admitted_limiter()
    active = Limits(max_subdomain_check_interval_days=3)
    async with signed_client(monkeypatch, mounted, limits=active, limiter=limiter, user_id=17) as (
        client,
        prefix,
        headers,
        auth_users,
        _,
        _,
        audit,
    ):
        store[0].telegram_id = 1017
        auth_users.get_by_telegram_id.return_value = store[0]
        monkeypatch.setattr(api, "get_session", session_factory)
        global_getter = create_autospec(
            api.get_limits, return_value=Limits(max_subdomain_check_interval_days=100)
        )
        monkeypatch.setattr(api, "get_limits", global_getter)
        response = await client.request(method, prefix + path, headers=headers, json={key: 4})
        body = await response.json()
        assert response.status == 400, body
        assert body == {"error": "invalid_settings"}
        users.update_settings.assert_not_awaited()
        domains.update_owned_settings.assert_not_awaited()
        domains.toggle_notifications.assert_not_awaited()
        audit.assert_not_awaited()
        assert user.subdomain_check_interval_days == 7
        assert domain.subdomain_check_interval_override is None
        # Reads report active policy without silently clamping already saved values.
        for read in ("/settings", "/domain/23/settings"):
            dto = await (await client.get(prefix + read, headers=headers)).json()
            assert dto["limits"]["maxSubdomainIntervalDays"] == 3
            if read == "/settings":
                assert dto["subdomainIntervalDays"] == 7
            else:
                assert dto["settings"]["subdomain_check_interval_override"] is None
                assert dto["effective"]["subdomain_check_interval_days"] == 7
        assert user.subdomain_check_interval_days == 7
        assert domain.subdomain_check_interval_override is None
        for value in (1, 3):
            response = await client.request(
                method, prefix + path, headers=headers, json={key: value}
            )
            assert response.status == 200
            assert (await response.json())["limits"]["maxSubdomainIntervalDays"] == 3
        global_getter.assert_not_called()
        assert limiter.admit.await_count == 5


@pytest.mark.parametrize("mounted", [False, True])
@pytest.mark.parametrize("method,path,key", SETTINGS_WRITES)
async def test_public_settings_accept_active_cap_above_global_and_return_boundary(
    store, monkeypatch, mounted, method, path, key
):
    session_factory = api.get_session
    active = Limits(max_subdomain_check_interval_days=100)
    async with signed_client(
        monkeypatch, mounted, limits=active, limiter=admitted_limiter(), user_id=17
    ) as (client, prefix, headers, auth_users, _, _, audit):
        store[0].telegram_id = 1017
        auth_users.get_by_telegram_id.return_value = store[0]
        monkeypatch.setattr(api, "get_session", session_factory)
        global_getter = create_autospec(
            api.get_limits, return_value=Limits(max_subdomain_check_interval_days=3)
        )
        monkeypatch.setattr(api, "get_limits", global_getter)
        for value in (4, 100):
            response = await client.request(
                method, prefix + path, headers=headers, json={key: value}
            )
            assert response.status == 200, await response.text()
            dto = await response.json()
            assert dto["limits"]["maxSubdomainIntervalDays"] == 100
            if path == "/settings":
                assert dto["subdomainIntervalDays"] == value
            else:
                assert dto["settings"][key] == value
                assert dto["effective"]["subdomain_check_interval_days"] == value
            read = await (await client.get(prefix + path, headers=headers)).json()
            assert read == dto
        assert audit.await_count == 2
        global_getter.assert_not_called()


@pytest.mark.parametrize("mounted", [False, True])
async def test_public_settings_never_eagerly_read_global_for_alias_null_false_toggle(
    store, monkeypatch, mounted
):
    user, domain, users, domains, _ = store
    session_factory = api.get_session
    async with signed_client(
        monkeypatch,
        mounted,
        limits=Limits(max_subdomain_check_interval_days=3),
        limiter=admitted_limiter(),
        user_id=17,
    ) as (client, prefix, headers, auth_users, _, _, audit):
        store[0].telegram_id = 1017
        auth_users.get_by_telegram_id.return_value = store[0]
        monkeypatch.setattr(api, "get_session", session_factory)
        global_getter = create_autospec(
            api.get_limits, side_effect=AssertionError("active config must not evaluate global")
        )
        monkeypatch.setattr(api, "get_limits", global_getter)
        domain.subdomain_check_interval_override = 8
        response = await client.get(prefix + "/domain/23/settings", headers=headers)
        assert response.status == 200
        dto = await response.json()
        assert dto["limits"]["maxSubdomainIntervalDays"] == 3
        assert dto["settings"]["subdomain_check_interval_override"] == 8
        assert dto["effective"]["subdomain_check_interval_days"] == 8
        assert domain.subdomain_check_interval_override == 8
        response = await client.post(
            prefix + "/settings",
            headers=headers,
            json={
                "language": "en",
                "notify_days": [1, 7],
                "notify_at_hour": 0,
                "subdomainIntervalDays": 3,
            },
        )
        assert response.status == 200
        dto = await response.json()
        assert (dto["language"], dto["notifyDays"], dto["notifyHour"]) == ("en", [7, 1], 0)
        assert dto["limits"]["maxSubdomainIntervalDays"] == 3
        for override in (2, None):
            response = await client.patch(
                prefix + "/domain/23/settings",
                headers=headers,
                json={"track_dns": False, "subdomain_check_interval_override": override},
            )
            assert response.status == 200
            dto = await response.json()
            assert dto["settings"]["track_dns"] is False
            assert dto["settings"]["notify_expiry"] is True
            assert dto["settings"]["subdomain_check_interval_override"] == override
            assert dto["effective"]["subdomain_check_interval_days"] == (override or 3)
            assert dto["effective"]["notify_days"] == [7, 1]
            assert dto["limits"]["maxSubdomainIntervalDays"] == 3
        response = await client.post(
            prefix + "/domain/23/toggle", headers=headers, json={"key": "expiry", "enabled": False}
        )
        assert response.status == 200
        assert (await response.json())["enabled"] is False
        assert domain.notify_expiry is False
        updates, audits = users.update_settings.await_count, audit.await_count
        response = await client.patch(
            prefix + "/settings",
            headers=headers,
            json={"language": "ru", "subdomainIntervalDays": 4},
        )
        assert response.status == 400
        assert user.language == "en"  # Invalid partial patch cannot write the other field.
        assert users.update_settings.await_count == updates
        assert audit.await_count == audits
        for path in ("/domain/24/settings", "/domain/999/settings"):
            response = await client.get(prefix + path, headers=headers)
            assert response.status == 404
        assert domains.update_owned_settings.await_args_list == [
            call(17, 23, {"track_dns": False, "subdomain_check_interval_override": 2}),
            call(17, 23, {"track_dns": False, "subdomain_check_interval_override": None}),
            call(17, 23, {"notify_expiry": False}),
        ]
        assert domain.is_muted is True
        domains.get_by_id.assert_any_await(17, 24)
        domains.get_by_id.assert_any_await(17, 999)
        global_getter.assert_not_called()


async def test_settings_global_fallback_only_for_app_without_active_config(store, monkeypatch):
    global_getter = create_autospec(
        api.get_limits, return_value=Limits(max_subdomain_check_interval_days=3)
    )
    monkeypatch.setattr(api, "get_limits", global_getter)
    async with client_for(with_limits=False) as client:
        global_getter.assert_not_called()
        for path in ("/settings", "/domain/23/settings"):
            response = await client.get(path)
            assert response.status == 200
            assert (await response.json())["limits"]["maxSubdomainIntervalDays"] == 3
        response = await client.patch("/settings", json={"subdomainIntervalDays": 4})
        assert response.status == 400
        store[2].update_settings.assert_not_awaited()
        api.audit.assert_not_awaited()
    assert global_getter.call_count == 3


@pytest.mark.parametrize("mounted", [False, True])
async def test_public_settings_auth_admission_before_business_or_limits(
    store, monkeypatch, mounted
):
    from src.services.webapp_rate_limits import Admission, RateLimitUnavailableError

    limiter = admitted_limiter()
    limiter.admit.side_effect = [Admission(retry_after=2), RateLimitUnavailableError()]
    async with signed_client(
        monkeypatch,
        mounted,
        limits=Limits(max_subdomain_check_interval_days=3),
        limiter=limiter,
        user_id=17,
    ) as (client, prefix, headers, _, business, _, audit):
        global_getter = create_autospec(
            api.get_limits, side_effect=AssertionError("handler not admitted")
        )
        monkeypatch.setattr(api, "get_limits", global_getter)
        response = await client.patch(prefix + "/settings", json={"subdomainIntervalDays": 1})
        assert response.status == 401
        limiter.admit.assert_not_awaited()
        for path, status in (("/settings", 429), ("/domain/23/settings", 503)):
            response = await client.patch(
                prefix + path, headers=headers, json={"subdomainIntervalDays": 1}
            )
            assert response.status == status
            assert int(response.headers["Retry-After"]) > 0
        business.assert_not_called()
        store[2].get_by_id.assert_not_awaited()
        store[2].update_settings.assert_not_awaited()
        store[3].update_owned_settings.assert_not_awaited()
        audit.assert_not_awaited()
        global_getter.assert_not_called()
