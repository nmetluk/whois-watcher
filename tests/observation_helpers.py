"""Typed ordering boundary for existing worker unit fixtures; real SQL is tested separately."""

from unittest.mock import create_autospec
from uuid import uuid4

from src.db.models import DNSCache
from src.db.repositories.observations import CACHE_CLASSES, ObservationRepository
from src.domain_history.order import ObservationToken


def patch_observations(monkeypatch, module, repository_name):
    """Keep the unit's real old cache and existing cache-repository spy as its authority."""
    token = None

    async def reserve(subsystem, domain):
        nonlocal token
        token = ObservationToken(subsystem, domain, uuid4(), 1, uuid4())
        return token

    def factory(session):
        repo = create_autospec(ObservationRepository, instance=True)
        repo.reserve.side_effect = reserve

        async def locked(current):
            assert current == token
            cache = await getattr(module, repository_name)(session).get(current.domain)
            if cache is None:
                cache = CACHE_CLASSES[current.subsystem](domain=current.domain, fail_count=0)
                if isinstance(cache, DNSCache):
                    cache.ns_mismatch_active = False
            cache.observation_generation = current.generation
            cache.observation_issued = current.order
            cache.observation_accepted = 0
            return cache

        repo.lock_current.side_effect = locked
        repo.mark_accepted.side_effect = ObservationRepository.mark_accepted
        return repo

    monkeypatch.setattr(module, "ObservationRepository", factory)
