"""Bulk validation and HTTP transaction boundaries with autospec collaborators."""

import asyncio
from contextlib import asynccontextmanager
from unittest.mock import create_autospec

import pytest
from aiohttp import web
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.webapp import api
from src.config.limits import Limits
from src.services.audit import audit as audit_helper
from src.services.webapp_bulk import BulkRequest, BulkValidationError
from src.utils.database_ids import MAX_ID
from tests.unit import test_webapp_domain_ids as id_contracts
from tests.unit.test_webapp_settings import make_user

boundary = id_contracts.boundary


def test_raw_cap_dedup_empty_max_and_env(monkeypatch):
    assert Limits().webapp_bulk_max_ids == 200
    monkeypatch.setenv("WEBAPP_BULK_MAX_IDS", "2")
    limits = Limits()
    assert limits.webapp_bulk_max_ids == 2
    request = BulkRequest.parse({"action": " delete ", "ids": [MAX_ID, MAX_ID]}, limits)
    assert request.action == "delete" and request.ids == (MAX_ID,) and request.requested == 2
    with pytest.raises(BulkValidationError, match="batch_too_large") as caught:
        BulkRequest.parse({"action": "delete", "ids": [1, 1, 1]}, limits)
    assert caught.value.status == 413
    assert BulkRequest.parse({"action": "delete", "ids": []}, limits).ids == ()
    monkeypatch.setenv("WEBAPP_BULK_MAX_IDS", "0")
    with pytest.raises(ValidationError):
        Limits()


BAD_REQUESTS = [
    (None, "invalid_payload"),
    ([], "invalid_payload"),
    ("bad", "invalid_payload"),
    ({}, "invalid_action"),
    ({"unknown": True}, "invalid_payload"),
    *[
        ({"action": action, "ids": []}, "invalid_action")
        for action in [None, False, 1, {}, [], "", "bad"]
    ],
    ({"action": "delete", "ids": [], "group_id": 1}, "invalid_payload"),
    ({"action": "delete", "ids": [], "user_id": 1}, "invalid_payload"),
    ({"action": "delete", "processed": 1, "ids": []}, "invalid_payload"),
    *[
        ({"action": "delete", "ids": ids}, "invalid_ids")
        for ids in [
            None,
            "1",
            {},
            [True],
            [False],
            [1.0],
            ["1"],
            [0],
            [-1],
            [MAX_ID + 1],
            [1, None],
        ]
    ],
    ({"action": "delete"}, "invalid_ids"),
    *[
        ({"action": "add_to_group", "ids": [], "group_id": gid}, "invalid_group_id")
        for gid in [None, True, 1.0, "1", 0, MAX_ID + 1]
    ],
]


@pytest.mark.parametrize("boundary", [False, True], indirect=True)
async def test_invalid_requests_stop_before_business_session(boundary, monkeypatch):
    client, prefix, tx, _, _, _ = boundary
    monkeypatch.setattr(api, "get_limits", lambda: Limits(webapp_bulk_max_ids=2))
    for payload, code in BAD_REQUESTS:
        response = await client.post(prefix + "/bulk", json=payload)
        assert response.status == 400 and await response.json() == {"error": code}
    response = await client.post(
        prefix + "/bulk", data=b'{"action":', headers={"Content-Type": "application/json"}
    )
    assert response.status == 400 and await response.json() == {"error": "invalid_payload"}
    response = await client.post(prefix + "/bulk", json={"action": "delete", "ids": [1, 1, 1]})
    assert response.status == 413 and await response.json() == {"error": "batch_too_large"}
    tx.assert_not_called()


@pytest.mark.parametrize("boundary", [False, True], indirect=True)
async def test_actual_zero_and_audit_after_commit(boundary, monkeypatch):
    client, prefix, tx, domains, groups, _ = boundary
    events = []

    @asynccontextmanager
    async def transaction():
        yield create_autospec(AsyncSession, instance=True)
        events.append("commit")

    async def audited(**kwargs):
        assert events[-1] == "commit"
        events.append(kwargs["context"])

    tx.side_effect = transaction
    monkeypatch.setattr(api, "audit", create_autospec(audit_helper, side_effect=audited))
    for processed in [0, 1, 2]:
        domains.bulk_remove_by_ids.return_value = processed
        response = await client.post(
            prefix + "/bulk", json={"action": " delete ", "ids": [1, 1, 2]}
        )
        assert response.status == 200 and await response.json() == {
            "ok": True,
            "action": "delete",
            "processed": processed,
            "errors": [],
        }
        domains.bulk_remove_by_ids.assert_awaited_with(17, (1, 2))
        assert events[-1] == {"action": "delete", "processed": processed, "requested": 3}
    groups.get.return_value = None
    response = await client.post(
        prefix + "/bulk", json={"action": "add_to_group", "ids": [], "group_id": 7}
    )
    assert response.status == 404 and await response.json() == {"error": "not_found"}
    groups.bulk_attach.assert_not_awaited()


@pytest.mark.parametrize("boundary", [False, True], indirect=True)
@pytest.mark.parametrize("phase", ["operation", "commit"])
async def test_failed_business_rolls_back_without_success_audit(boundary, monkeypatch, phase):
    client, prefix, tx, domains, _, _ = boundary
    events = []

    async def mutate(*args):
        events.append("changed")
        if phase == "operation":
            raise RuntimeError("SQL synthetic params secret")
        return 2

    @asynccontextmanager
    async def transaction():
        try:
            yield create_autospec(AsyncSession, instance=True)
            if phase == "commit":
                raise RuntimeError("SQL synthetic commit params secret")
        except Exception:
            events.append("rollback")
            raise

    domains.bulk_remove_by_ids.side_effect = mutate
    tx.side_effect = transaction
    audit = create_autospec(audit_helper)
    monkeypatch.setattr(api, "audit", audit)
    response = await client.post(prefix + "/bulk", json={"action": "delete", "ids": [1, 2]})
    assert response.status == 503 and await response.json() == {"error": "bulk_failed"}
    assert events == ["changed", "rollback"]
    audit.assert_not_awaited()


@pytest.mark.parametrize("boundary", [False, True], indirect=True)
async def test_audit_error_does_not_invent_business_failure(boundary, monkeypatch):
    client, prefix, _, domains, _, _ = boundary
    domains.bulk_remove_by_ids.return_value = 1
    monkeypatch.setattr(
        api, "audit", create_autospec(audit_helper, side_effect=RuntimeError("synthetic audit"))
    )
    response = await client.post(prefix + "/bulk", json={"action": "delete", "ids": [1]})
    assert response.status == 200 and (await response.json())["processed"] == 1


async def test_cancellation_is_not_converted_to_503(monkeypatch):
    from src.db.repositories import DomainRepository, GroupRepository

    request = create_autospec(web.Request, instance=True)
    request.__getitem__.return_value = make_user()
    request.json.return_value = {"action": "delete", "ids": [1]}
    domains = create_autospec(DomainRepository, instance=True)
    domains.bulk_remove_by_ids.side_effect = asyncio.CancelledError
    monkeypatch.setattr(
        api, "DomainRepository", create_autospec(DomainRepository, return_value=domains)
    )
    monkeypatch.setattr(
        api,
        "GroupRepository",
        create_autospec(
            GroupRepository, return_value=create_autospec(GroupRepository, instance=True)
        ),
    )

    @asynccontextmanager
    async def transaction():
        yield create_autospec(AsyncSession, instance=True)

    monkeypatch.setattr(api, "get_session", transaction)
    audit = create_autospec(audit_helper)
    monkeypatch.setattr(api, "audit", audit)
    with pytest.raises(asyncio.CancelledError):
        await api.bulk_actions(request)
    audit.assert_not_awaited()


async def test_batch_repository_invalid_guards_and_empty_without_sql():
    from src.db.repositories import DomainRepository, GroupRepository
    from tests.unit.test_webapp_domain_ids import BAD_JSON

    session = create_autospec(AsyncSession, instance=True)
    domains, groups = DomainRepository(session), GroupRepository(session)
    for value in BAD_JSON:
        with pytest.raises(ValueError):
            await domains.bulk_remove_by_ids(17, [1, value])
        with pytest.raises(ValueError):
            await groups.bulk_attach(17, 7, [1, value])
        with pytest.raises(ValueError):
            await groups.bulk_attach(17, value, [1])
    assert await domains.bulk_remove_by_ids(17, []) == 0
    assert await groups.bulk_attach(17, 7, []) == 0
    session.execute.assert_not_awaited()
    session.flush.assert_not_awaited()
