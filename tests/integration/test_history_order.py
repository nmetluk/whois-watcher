"""Real PostgreSQL reservation order, first-row arbitration and ABA fences."""

import asyncio
from uuid import uuid4

import pytest
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import DNSCache, EmailIntelCache, SSLCache, WhoisCache
from src.db.repositories.observations import CACHE_CLASSES, ObservationRepository
from src.domain_history.vocabulary import SUBSYSTEMS

pytestmark = pytest.mark.arq


def set_value(row, value):
    if isinstance(row, WhoisCache):
        row.registrar = value
    elif isinstance(row, DNSCache):
        row.a_records = [value]
    elif isinstance(row, SSLCache):
        row.issuer_cn = value
    elif isinstance(row, EmailIntelCache):
        row.spf_record = value
    else:
        raise AssertionError(type(row))


def get_value(row):
    if isinstance(row, WhoisCache):
        return row.registrar
    if isinstance(row, DNSCache):
        return (row.a_records or [None])[0]
    if isinstance(row, SSLCache):
        return row.issuer_cn
    if isinstance(row, EmailIntelCache):
        return row.spf_record
    raise AssertionError(type(row))


async def reserve(engine, subsystem, name):
    async with AsyncSession(engine, expire_on_commit=False) as fresh:
        token = await ObservationRepository(fresh).reserve(subsystem, name)
        await fresh.commit()
        return token


async def accept(engine, token, value):
    async with AsyncSession(engine, expire_on_commit=False) as fresh:
        repo = ObservationRepository(fresh)
        row = await repo.lock_current(token)
        if row is None:
            return False
        set_value(row, value)
        repo.mark_accepted(row, token)
        await fresh.commit()
        return True


@pytest.mark.parametrize("subsystem", SUBSYSTEMS)
async def test_late_no_diff_observation_cannot_revert_newer_and_real_reverse_is_accepted(
    real_db_session, subsystem
):
    engine = real_db_session.bind
    name = uuid4().hex + ".example.com"
    model = CACHE_CLASSES[subsystem]
    try:
        initial = await reserve(engine, subsystem, name)
        assert await accept(engine, initial, "A")
        old = await reserve(engine, subsystem, name)
        new = await reserve(engine, subsystem, name)
        assert old.generation == new.generation and old.order < new.order
        assert await accept(engine, new, "B")
        assert not await accept(engine, old, "A")
        async with AsyncSession(engine) as fresh:
            row = await fresh.get(model, name)
            assert get_value(row) == "B" and row.observation_accepted == new.order
        reverse = await reserve(engine, subsystem, name)
        assert await accept(engine, reverse, "A")
        assert not await accept(engine, old, "A")
        # A newer no-diff acceptance also fences an older changing result.
        late = await reserve(engine, subsystem, name)
        no_diff = await reserve(engine, subsystem, name)
        assert await accept(engine, no_diff, "A")
        assert not await accept(engine, late, "B")
        async with AsyncSession(engine) as fresh:
            row = await fresh.get(model, name)
            assert get_value(row) == "A" and row.observation_accepted == no_diff.order
    finally:
        await real_db_session.execute(delete(model).where(model.domain == name))
        await real_db_session.commit()


@pytest.mark.parametrize("subsystem", SUBSYSTEMS)
@pytest.mark.parametrize("newer_first", [False, True])
async def test_two_first_reservations_share_generation_and_have_one_acceptance_order(
    real_db_session, subsystem, newer_first
):
    engine = real_db_session.bind
    name = uuid4().hex + ".example.com"
    model = CACHE_CLASSES[subsystem]
    try:
        tokens = await asyncio.gather(
            reserve(engine, subsystem, name), reserve(engine, subsystem, name)
        )
        low, high = sorted(tokens, key=lambda token: token.order)
        assert (low.order, high.order) == (1, 2)
        assert low.generation == high.generation
        if newer_first:
            assert await accept(engine, high, "B")
            assert not await accept(engine, low, "A")
        else:
            assert await accept(engine, low, "A")
            assert await accept(engine, high, "B")
        async with AsyncSession(engine) as fresh:
            row = await fresh.get(model, name)
            assert row.observation_issued == row.observation_accepted == 2
            assert row.observation_generation == high.generation and get_value(row) == "B"
    finally:
        await real_db_session.execute(delete(model).where(model.domain == name))
        await real_db_session.commit()


@pytest.mark.parametrize("subsystem", SUBSYSTEMS)
async def test_missing_and_recreated_cache_are_not_adopted_by_old_completion(
    real_db_session, subsystem
):
    engine = real_db_session.bind
    name = uuid4().hex + ".example.com"
    model = CACHE_CLASSES[subsystem]
    try:
        old = await reserve(engine, subsystem, name)
        await real_db_session.execute(delete(model).where(model.domain == name))
        await real_db_session.commit()
        assert not await accept(engine, old, "old")
        async with AsyncSession(engine) as fresh:
            assert await fresh.get(model, name) is None
        new = await reserve(engine, subsystem, name)
        assert new.order == old.order == 1 and new.generation != old.generation
        assert not await accept(engine, old, "old")
        assert await accept(engine, new, "new")
        async with AsyncSession(engine) as fresh:
            row = await fresh.get(model, name)
            assert get_value(row) == "new" and row.observation_generation == new.generation
    finally:
        await real_db_session.execute(delete(model).where(model.domain == name))
        await real_db_session.commit()
