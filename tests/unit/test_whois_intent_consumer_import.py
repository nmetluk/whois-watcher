"""Cold real consumer validates stale SQL claims before importing lookup code."""

import asyncio
import subprocess
import sys
from contextlib import asynccontextmanager
from unittest.mock import create_autospec
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.config.limits import Limits
from src.db.repositories.whois_intents import Receipt, WhoisIntentRepository


def test_fresh_consumer_import_and_nonnegative_stale_claim_do_not_load_lookup():
    code = r"""
import asyncio,importlib.abc,sys
from contextlib import asynccontextmanager
from unittest.mock import create_autospec
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from src.config.limits import Limits
from src.db.repositories.whois_intents import WhoisIntentRepository
assert 'src.tasks.whois_intents' not in sys.modules
assert 'src.tasks.check_domain' not in sys.modules
assert 'src.tasks.arq_config' not in sys.modules
assert not any(n.split('.')[0]=='aiogram' for n in sys.modules)
class Block(importlib.abc.MetaPathFinder):
    def find_spec(self,name,path=None,target=None):
        if name=='src.tasks.check_domain' or name=='src.whois.client' or name.split('.')[0]=='aiogram':
            raise AssertionError('UNUSED_LOOKUP_GRAPH:'+name)
sys.meta_path.insert(0,Block())
from src.tasks import whois_intents as consumer
session=create_autospec(AsyncSession,instance=True)
repo=create_autospec(WhoisIntentRepository,instance=True)
repo.claim_processing.return_value=None
@asynccontextmanager
async def tx():
    yield session
consumer.get_session=tx
factory=create_autospec(WhoisIntentRepository,return_value=repo)
consumer.WhoisIntentRepository=factory
limits=Limits()
identity=UUID('12345678-1234-5678-1234-567812345678')
async def run():
    for key,epoch in ((str(identity),-1),(str(identity),True),('invalid',6)):
        await consumer.check_domain_intent({'limits':limits},key,epoch)
    factory.assert_not_called()
    await consumer.check_domain_intent({'limits':limits},str(identity),6)
    factory.assert_called_once_with(session)
    repo.claim_processing.assert_awaited_once_with(identity,6,limits)
    repo.parent_busy.assert_not_awaited()
asyncio.run(run())
print('REAL_STALE_SQL_GUARD_OK')
"""
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=20
    )
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert result.stdout.strip() == "REAL_STALE_SQL_GUARD_OK"


@pytest.mark.parametrize("outcome", ["normal", "none", "error", "cancel"])
async def test_real_consumer_exact_receipt_callable_and_parent_busy(monkeypatch, outcome):
    from src.tasks import check_domain
    from src.tasks import whois_intents as consumer

    session = create_autospec(AsyncSession, instance=True)
    repository = create_autospec(WhoisIntentRepository, instance=True)
    receipt = Receipt(uuid4(), 7, uuid4(), "original.example.com")
    repository.claim_processing.return_value = None if outcome == "none" else receipt

    @asynccontextmanager
    async def transaction():
        yield session

    factory = create_autospec(WhoisIntentRepository, return_value=repository)
    lookup = create_autospec(check_domain.check_domain)
    failure = RuntimeError("controlled lookup") if outcome == "error" else asyncio.CancelledError()
    if outcome in ("error", "cancel"):
        lookup.side_effect = failure
    monkeypatch.setattr(consumer, "get_session", transaction)
    monkeypatch.setattr(consumer, "WhoisIntentRepository", factory)
    monkeypatch.setattr(check_domain, "check_domain", lookup)
    limits = Limits()
    ctx = {"limits": limits}
    if outcome in ("error", "cancel"):
        with pytest.raises(type(failure)) as caught:
            await consumer.check_domain_intent(ctx, str(receipt.id), 7)
        assert caught.value is failure
    else:
        await consumer.check_domain_intent(ctx, str(receipt.id), 7)
    repository.claim_processing.assert_awaited_once_with(receipt.id, 7, limits)
    if outcome == "none":
        lookup.assert_not_awaited()
    else:
        lookup.assert_awaited_once_with(ctx, receipt.domain, receipt=receipt)
        assert lookup.await_args.kwargs["receipt"] is receipt
        assert lookup.await_args.args[0] is ctx
    if outcome == "normal":
        repository.parent_busy.assert_awaited_once_with(receipt, limits)
        assert factory.call_count == 2
    else:
        repository.parent_busy.assert_not_awaited()
        assert factory.call_count == 1
