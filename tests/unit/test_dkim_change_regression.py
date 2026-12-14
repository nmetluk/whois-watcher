"""DKIM change notices compare selector sets across a real cache round-trip."""

from __future__ import annotations

from contextlib import asynccontextmanager
from unittest.mock import create_autospec, patch

import pytest
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import EmailIntelCache
from src.db.repositories.email_intel_cache import EmailIntelCacheRepository
from src.email_intel.diff import compute_email_diff
from src.email_intel.types import DKIMInfo, EmailIntelResult
from src.tasks.check_email_intel import _cache_to_result, _enqueue_change_notices, check_email_intel


@pytest.fixture(autouse=True)
def observation_boundary(monkeypatch):
    from src.tasks import check_email_intel as module
    from tests.observation_helpers import patch_observations

    patch_observations(monkeypatch, module, "EmailIntelCacheRepository")


@pytest.mark.parametrize(
    ("old_selectors", "new_selectors", "changed"),
    [
        (None, [], False),
        ([], None, False),
        ([], [], False),
        (None, None, False),
        (["google", "default"], ["default", "google", "google"], False),
        (None, ["google"], True),
        ([], ["google"], True),
        (["google"], [], True),
        (["google"], None, True),
        (["google"], ["default"], True),
    ],
)
def test_dkim_compares_selector_sets(
    old_selectors: list[str] | None, new_selectors: list[str] | None, changed: bool
) -> None:
    old = EmailIntelResult(
        domain="example.com",
        is_reachable=True,
        dkim=DKIMInfo(selectors=old_selectors) if old_selectors is not None else None,
    )
    new = EmailIntelResult(
        domain="example.com",
        is_reachable=True,
        dkim=DKIMInfo(selectors=new_selectors) if new_selectors is not None else None,
    )
    assert compute_email_diff(old, new).dkim_changed is changed


@pytest.mark.parametrize("cached_selectors", [None, []])
async def test_repeated_empty_fetch_does_not_enqueue_notices(
    cached_selectors: list[str] | None,
) -> None:
    """The actual ORM cache conversion must not generate a notice on every tick."""
    cache = EmailIntelCache(
        domain="example.com",
        is_reachable=True,
        mx_records=[],
        spf_record=None,
        spf_mode=None,
        dmarc_policy=None,
        dkim_selectors=cached_selectors,
    )
    old = _cache_to_result(cache)
    assert old is not None
    result = EmailIntelResult(domain="example.com", is_reachable=True, dkim=DKIMInfo(selectors=[]))
    assert not compute_email_diff(old, result).has_any_changes

    redis = create_autospec(Redis, instance=True)

    async def redis_ok(*_args: object, **_kwargs: object) -> bool:
        return True

    # Redis command methods are synchronous wrappers returning awaitables;
    # autospec preserves their signatures but needs an async side effect.
    redis.set.side_effect = redis_ok
    redis.delete.side_effect = redis_ok
    repo = create_autospec(EmailIntelCacheRepository, instance=True)
    repo.get.return_value = cache
    session = create_autospec(AsyncSession, instance=True)

    @asynccontextmanager
    async def fake_session():  # type: ignore[no-untyped-def]
        yield session

    def persist(_domain: str, **fields: object) -> EmailIntelCache:
        # Model the persisted JSON fields instead of returning a permissive mock.
        for name, value in fields.items():
            assert name in EmailIntelCache.__table__.columns
            setattr(cache, name, value)
        return cache

    repo.upsert.side_effect = persist
    with (
        patch("src.tasks.check_email_intel.get_session", autospec=True, side_effect=fake_session),
        patch(
            "src.tasks.check_email_intel.EmailIntelCacheRepository",
            autospec=True,
            return_value=repo,
        ),
        patch(
            "src.tasks.check_email_intel.fetch_email_intel", autospec=True, return_value=result
        ) as fetch,
        patch(
            "src.tasks.check_email_intel._enqueue_change_notices",
            autospec=_enqueue_change_notices,
        ) as enqueue,
    ):
        for _ in range(3):
            await check_email_intel({"sync_redis": redis}, "example.com")

    assert fetch.await_count == 3
    assert repo.upsert.await_count == 3
    assert cache.dkim_selectors == []
    enqueue.assert_not_awaited()
