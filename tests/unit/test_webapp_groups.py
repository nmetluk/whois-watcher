"""HTTP group contracts against real ORM values and autospec repositories."""

from contextlib import asynccontextmanager
from unittest.mock import create_autospec

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.webapp import api
from src.bot.webapp.dependencies import WEBAPP_USER
from src.db.models import DomainGroup, User, UserDomain
from src.db.repositories import DomainRepository, GroupRepository
from src.db.repositories.webapp_portfolio import WebAppPortfolioRepository
from src.services import webapp_portfolio
from src.utils.group_fields import MAX_ID


@pytest.fixture
def store(monkeypatch):
    groups = create_autospec(GroupRepository, instance=True)
    domains = create_autospec(DomainRepository, instance=True)
    rows = {
        10: DomainGroup(id=10, user_id=17, name="First", kind="client", color="a1", icon="label")
    }
    rows[99] = DomainGroup(id=99, user_id=18, name="Foreign", kind="client", color=None, icon=None)
    membership = set()
    domains.get_by_id.side_effect = lambda uid, did: (
        UserDomain(id=23, user_id=17, domain="example.com") if (uid, did) == (17, 23) else None
    )
    groups.get.side_effect = lambda uid, gid: (
        rows.get(gid) if gid in rows and rows[gid].user_id == uid else None
    )
    groups.list_with_counts.side_effect = lambda uid: [
        (g, sum(gid == g.id for gid, did in membership)) for g in rows.values() if g.user_id == uid
    ]

    async def create(uid, **fields):
        g = DomainGroup(id=11, user_id=uid, **({"color": None, "icon": None} | fields))
        rows[g.id] = g
        return g

    async def update(uid, gid, **fields):
        for k, v in fields.items():
            setattr(rows[gid], k, v)
        return rows[gid]

    async def delete(uid, gid):
        return rows.pop(gid, None) is not None

    async def attach(uid, gid, did):
        if (gid, did) in membership:
            return False
        membership.add((gid, did))
        return True

    async def detach(uid, gid, did):
        if (gid, did) not in membership:
            return False
        membership.remove((gid, did))
        return True

    groups.create.side_effect = create
    groups.update.side_effect = update
    groups.delete.side_effect = delete
    groups.attach.side_effect = attach
    groups.detach.side_effect = detach

    @asynccontextmanager
    async def session():
        yield create_autospec(AsyncSession, instance=True)

    monkeypatch.setattr(api, "get_session", session)
    monkeypatch.setattr(
        webapp_portfolio, "GroupRepository", create_autospec(GroupRepository, return_value=groups)
    )
    monkeypatch.setattr(
        api, "GroupRepository", create_autospec(GroupRepository, return_value=groups)
    )
    monkeypatch.setattr(
        api, "DomainRepository", create_autospec(DomainRepository, return_value=domains)
    )
    monkeypatch.setattr(api, "audit", create_autospec(api.audit))
    return groups, domains, rows


@asynccontextmanager
async def client_for():
    @web.middleware
    async def identity(request, handler):
        request[WEBAPP_USER] = User(id=17, telegram_id=1700)
        return await handler(request)

    app = web.Application(middlewares=[identity])
    app.add_routes(api.routes)
    async with TestClient(TestServer(app)) as client:
        yield client


async def test_crud_roundtrip_and_nullable_reset(store):
    async with client_for() as c:
        created = await c.post("/groups", json={"name": " New "})
        assert created.status == 200
        g = (await created.json())["group"]
        assert g == {
            "id": 11,
            "name": "New",
            "kind": "client",
            "color": None,
            "icon": None,
            "count": 0,
        }
        renamed = await c.patch("/groups/10", json={"name": "Renamed", "color": None})
        assert renamed.status == 200
        groups = (await (await c.get("/groups")).json())["groups"]
        assert groups[0] == {
            "id": 10,
            "name": "Renamed",
            "kind": "client",
            "color": None,
            "icon": "label",
            "count": 0,
        }
        assert (await c.patch("/groups/10", json={"icon": None})).status == 200
        assert store[2][10].icon is None
        assert (await c.delete("/groups/10")).status == 200
        assert (await c.delete("/groups/10")).status == 404


BAD_GROUPS = [
    None,
    [],
    "x",
    True,
    1,
    {},
    {"color": "a1"},
    {"name": None},
    {"name": 1},
    {"name": True},
    {"name": " "},
    {"name": "x" * 101},
    {"name": "x", "kind": "CLIENT"},
    {"name": "x", "kind": None},
    {"name": "x", "kind": []},
    {"name": "x", "color": "a8"},
    {"name": "x", "color": False},
    {"name": "x", "icon": 4},
    {"name": "x", "icon": "x" * 33},
    {"name": "x", "id": 8},
    {"name": "x", "count": 0},
    {"name": "x", "user_id": 9},
]


@pytest.mark.parametrize("payload", BAD_GROUPS)
async def test_create_rejects_without_write(store, payload):
    async with client_for() as c:
        assert (await c.post("/groups", json=payload)).status == 400
    store[0].create.assert_not_awaited()


@pytest.mark.parametrize(
    "payload",
    [
        None,
        [],
        {},
        {"kind": "client"},
        {"count": 0},
        {"name": "Changed", "color": "bad"},
        {"name": "Changed", "icon": False},
        {"name": None},
    ],
)
async def test_patch_atomic_rejection(store, payload):
    async with client_for() as c:
        assert (await c.patch("/groups/10", json=payload)).status == 400
    store[0].update.assert_not_awaited()
    assert store[2][10].name == "First"


@pytest.mark.parametrize(
    "path,method", [("/groups", "post"), ("/groups/10", "patch"), ("/domain/23/groups", "post")]
)
async def test_malformed(store, path, method):
    async with client_for() as c:
        assert (
            await getattr(c, method)(
                path, data="{broken", headers={"Content-Type": "application/json"}
            )
        ).status == 400
    store[0].create.assert_not_awaited()
    store[0].update.assert_not_awaited()
    store[0].attach.assert_not_awaited()


@pytest.mark.parametrize("gid", [True, False, "10", 10.0, None, 0, -1, MAX_ID + 1])
async def test_attach_payload_ids(store, gid):
    async with client_for() as c:
        assert (await c.post("/domain/23/groups", json={"group_id": gid})).status == 400
    store[0].attach.assert_not_awaited()


@pytest.mark.parametrize(
    "path,method,payload",
    [
        ("/groups/99", "patch", {"name": "bad"}),
        ("/groups/99", "delete", None),
        ("/domain/99/groups", "post", {"group_id": 10}),
        ("/domain/23/groups", "post", {"group_id": 99}),
        ("/domain/99/groups/10", "delete", None),
        ("/domain/23/groups/99", "delete", None),
        ("/groups/0", "patch", {"name": "bad"}),
        (f"/groups/{MAX_ID+1}", "delete", None),
        (f"/domain/{MAX_ID+1}/groups", "post", {"group_id": 10}),
        ("/portfolio?group=99", "get", None),
        ("/portfolio?group=0", "get", None),
        (f"/portfolio?group={MAX_ID+1}", "get", None),
        ("/portfolio?group=bad", "get", None),
    ],
)
async def test_missing_foreign_invalid_url_ids_no_write(store, path, method, payload):
    async with client_for() as c:
        assert (
            await getattr(c, method)(path, **({"json": payload} if payload else {}))
        ).status == 404
    for name in ("create", "update", "delete", "attach", "detach"):
        getattr(store[0], name).assert_not_awaited()


async def test_membership_idempotent(store):
    async with client_for() as c:
        for expected in [True, False]:
            response = await c.post("/domain/23/groups", json={"group_id": 10})
            assert response.status == 200
            assert (await response.json())["attached"] is expected
        assert (await (await c.get("/groups")).json())["groups"][0]["count"] == 1
        for expected in [True, False]:
            response = await c.delete("/domain/23/groups/10")
            assert response.status == 200
            assert (await response.json())["detached"] is expected


async def test_group_portfolio_passes_filter_before_page_and_preserves_total(store, monkeypatch):
    repo = create_autospec(WebAppPortfolioRepository, instance=True)
    repo.page.return_value = ([], 123)
    repo.caches.return_value = ({}, {}, {}, {})
    monkeypatch.setattr(
        webapp_portfolio,
        "WebAppPortfolioRepository",
        create_autospec(WebAppPortfolioRepository, return_value=repo),
    )
    async with client_for() as c:
        response = await c.get("/portfolio?group=10&limit=5&offset=10&filter=crit&q=abc")
        assert response.status == 200
        result = await response.json()
        assert result["total"] == 123 and result["offset"] == 10
    uid, query, now = repo.page.call_args.args
    assert uid == 17 and query.group == 10 and query.filter == "crit"
    assert query.limit == 5 and query.offset == 10 and query.q == "abc"
    store[0].list_user_domain_ids_in_group.assert_not_awaited()


async def test_real_repository_atomic_patch_and_omit(monkeypatch):
    session = create_autospec(AsyncSession, instance=True)
    repo = GroupRepository(session)
    group = DomainGroup(id=10, user_id=17, name="Before", kind="client", color="a1", icon="label")
    monkeypatch.setattr(repo, "get", create_autospec(repo.get, return_value=group))
    with pytest.raises(ValueError):
        await repo.update(17, 10, name="Changed", icon=42)
    assert group.name == "Before" and group.icon == "label"
    session.flush.assert_not_awaited()
    await repo.update(17, 10, color=None)
    assert group.color is None and group.name == "Before" and group.icon == "label"


@pytest.mark.parametrize("kind", ["client", "personal"])
async def test_valid_boundaries(store, kind):
    async with client_for() as c:
        response = await c.post(
            "/groups", json={"name": "x" * 100, "kind": kind, "color": "a7", "icon": "x" * 32}
        )
        assert response.status == 200
        assert (await response.json())["group"]["kind"] == kind


@pytest.mark.parametrize(
    "payload", [None, [], {}, {"group_id": 10, "unknown": 1}, {"group_id": 10, "user_id": 17}]
)
async def test_attach_payload_whitelist(store, payload):
    async with client_for() as c:
        assert (await c.post("/domain/23/groups", json=payload)).status == 400
    store[0].attach.assert_not_awaited()


@pytest.mark.parametrize("filter_type,webapp_filter", [("all", "problem"), ("critical", None)])
async def test_real_array_comparator_constructs_postgres_filter(filter_type, webapp_filter):
    from unittest.mock import MagicMock

    from sqlalchemy.dialects import postgresql

    session = create_autospec(AsyncSession, instance=True)
    count = MagicMock(spec=["scalar_one"])
    count.scalar_one.return_value = 0
    rows = MagicMock(spec=["all"])
    rows.all.return_value = []
    session.execute.side_effect = [count, rows]
    result = await DomainRepository(session).list_with_whois_filtered(
        17,
        group_id=10,
        filter_type=filter_type,
        webapp_filter=webapp_filter,
    )
    assert result == ([], 0)
    for call in session.execute.call_args_list:
        sql = str(call.args[0].compile(dialect=postgresql.dialect()))
        assert " && " in sql
