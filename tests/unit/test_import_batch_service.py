"""Typed batch boundaries: shared validation, RETURNING order, preflight and cap."""

from unittest.mock import create_autospec

import pytest
from pydantic import ValidationError

from src.config.limits import Limits
from src.db.models import UserDomain
from src.db.repositories import DomainRepository, WhoisCacheRepository
from src.db.repositories.whois_intents import WhoisIntentRepository
from src.services.domains import DomainService, WhoisIntentConfigurationError
from src.services.whois_facade import WhoisFacade


def dependencies():
    domains = create_autospec(DomainRepository, instance=True)
    cache = create_autospec(WhoisCacheRepository, instance=True)
    intents = create_autospec(WhoisIntentRepository, instance=True)
    facade = create_autospec(WhoisFacade, instance=True)
    facade.queue_configured = True
    domains.count_by_user.return_value = 0
    domains.bulk_existing_for_user.return_value = set()
    return domains, cache, intents, facade


async def test_returning_order_not_used_for_input_status_or_intent_identity():
    domains, cache, intents, facade = dependencies()
    cold = UserDomain(id=11, user_id=7, domain="cold.com", registrable_domain="cold.com")
    warm = UserDomain(id=12, user_id=7, domain="warm.com", registrable_domain="warm.com")
    domains.bulk_add_created.return_value = [
        warm,
        cold,
    ]  # PostgreSQL RETURNING has no order contract.
    cache.warm_targets.return_value = {"warm.com"}
    service = DomainService(
        domain_repo=domains,
        cache_repo=cache,
        facade=facade,
        limits=Limits(),
        intents=intents,
        source="webapp_import",
    )
    result = await service.add_many_for_user(
        user_id=7, domain_inputs=["COLD.COM", "warm.com", "cold.com", "invalid domain"]
    )
    assert [r.status for r in result] == [
        "added_pending",
        "added",
        "already_tracked",
        "invalid_domain",
    ]
    assert [r.normalized_domain for r in result[:3]] == ["cold.com", "warm.com", "cold.com"]
    intents.stage_tracked_many.assert_awaited_once_with([cold], "webapp_import")
    cache.bulk_ensure.assert_awaited_once_with(["cold.com"])
    domains.count_by_user.assert_awaited_once_with(7)
    domains.add_created.assert_not_awaited()
    facade.enqueue_check.assert_not_awaited()


@pytest.mark.parametrize("missing", ["queue", "intent"])
async def test_batch_required_di_preflight_before_any_business_sql(missing):
    domains, cache, intents, facade = dependencies()
    if missing == "queue":
        facade.queue_configured = False
    service = DomainService(
        domain_repo=domains,
        cache_repo=cache,
        facade=facade,
        limits=Limits(),
        intents=None if missing == "intent" else intents,
    )
    with pytest.raises(WhoisIntentConfigurationError):
        await service.add_many_for_user(user_id=7, domain_inputs=["valid.com"])
    domains.lock_owner.assert_not_awaited()
    domains.bulk_add_created.assert_not_awaited()
    cache.bulk_ensure.assert_not_awaited()
    intents.stage_tracked_many.assert_not_awaited()


@pytest.mark.parametrize("cap", [0, -1, 1001])
def test_chunk_bind_budget_cap_is_positive_and_bounded(cap):
    with pytest.raises(ValidationError):
        Limits(webapp_import_chunk_size=cap)
