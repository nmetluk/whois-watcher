"""Owned keysets, real read-only snapshots, CSV bytes and equal-time explicit parts."""

import csv
import io
from uuid import uuid4

import pytest
from sqlalchemy import event, insert, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.config.limits import Limits
from src.db.models import DomainChangeEvent, DomainChangeRecipient
from src.domain_history.reads import HistoryQuery, PartCursor, decode
from src.domain_history.snapshots import Context, Values, project
from src.services import webapp_history
from tests.integration.test_history_repository import history_fixture as history_database
from tests.integration.test_history_repository import stage

history_fixture = history_database
pytestmark = pytest.mark.arq


async def seed(engine, name, subscriptions, count, *, large=False):
    await stage(engine, name)
    payload = project(
        "dns",
        "a_changed",
        Values(a_records=["192.0.2.1"]),
        Values(a_records=["192.0.2.2"]),
        Context(
            whois_ns=(
                ["ns" + "a" * 990 + ".example" for _ in range(20)]
                if large
                else ["memo\u2028unexpected.example.com", "кириллица\u0085text"]
            )
        ),
        Limits(),
    )
    raw = payload.model_dump(mode="json", by_alias=True, exclude_unset=True)
    async with AsyncSession(engine) as session:
        initial = await session.scalar(
            select(DomainChangeEvent).where(DomainChangeEvent.target_domain == name)
        )
        events = []
        recipients = []
        for order in range(2, count + 1):
            identity = uuid4()
            events.append(
                {
                    "id": identity,
                    "observation_id": uuid4(),
                    "schema_version": 1,
                    "subsystem": "dns",
                    "kind": "a_changed",
                    "target_domain": name,
                    "scope": "original",
                    "cache_generation": initial.cache_generation,
                    "observation_order": order,
                    "detected_at": initial.detected_at,
                    "previous_observed_at": None,
                    "recorded_at": initial.recorded_at,
                    "producer": "check_dns",
                    "source_code": "dns",
                    "payload": raw,
                }
            )
            for sub in subscriptions:
                recipients.append(
                    {
                        "id": uuid4(),
                        "event_id": identity,
                        "user_domain_id": sub.id,
                        "user_id": sub.user_id,
                        "recorded_at": initial.recorded_at,
                        "subsystem": "dns",
                        "queue_state": "pending",
                        "delivery_state": "awaiting",
                    }
                )
        if events:
            await session.execute(insert(DomainChangeEvent), events)
            await session.execute(insert(DomainChangeRecipient), recipients)
        await session.commit()


def rows(exported):
    assert exported.content.startswith(b"\xef\xbb\xbf")
    return list(csv.reader(io.StringIO(exported.content.decode("utf-8-sig"), newline="")))


async def test_exact_equal_time_parts_and_page_filter_owner_and_repeatable_snapshot(
    history_fixture,
):
    engine, name, users, subscriptions = history_fixture
    await seed(engine, name, subscriptions, 7)
    seen = []
    cursor = None
    while True:
        query = {"kind": "history", "domainId": str(subscriptions[0].id), "partLimit": "2"}
        if cursor:
            query["partCursor"] = cursor
        async with AsyncSession(engine) as session:
            exported = await webapp_history.export(session, users[0].id, query, Limits())
            assert (
                await session.execute(text("SHOW transaction_isolation"))
            ).scalar_one() == "repeatable read"
            assert (await session.execute(text("SHOW transaction_read_only"))).scalar_one() == "on"
        parsed = rows(exported)
        assert len(parsed[0]) == 20 and all(len(row) == 20 for row in parsed)
        assert len(parsed) - 1 <= 2 and len(parsed) > 1
        seen.extend(row[2] for row in parsed[1:])
        if not exported.has_more:
            assert exported.next_cursor is None
            break
        cursor = exported.next_cursor
        decoded = PartCursor.model_validate(decode(cursor))
        assert decoded.last.recipient_id == parsed[-1][2]
    assert len(seen) == len(set(seen)) == 7
    # Equal timestamps really exercise the UUID tie-breaker, not seven different times.
    async with AsyncSession(engine) as session:
        result = await webapp_history.page(
            session,
            users[0].id,
            subscriptions[0].id,
            HistoryQuery({"limit": "100"}, Limits()),
            Limits(),
        )
        assert len(result.items) == 7 and len({item.recorded_at for item in result.items}) == 1
        assert [item.id for item in result.items] == seen
        assert not (
            await webapp_history.page(
                session,
                users[0].id,
                subscriptions[0].id,
                HistoryQuery({"subsystem": "ssl"}, Limits()),
                Limits(),
            )
        ).items
        with pytest.raises(webapp_history.HistoryNotFoundError):
            await webapp_history.page(
                session, users[1].id, subscriptions[0].id, HistoryQuery({}, Limits()), Limits()
            )
    async with AsyncSession(engine) as session:
        with pytest.raises(webapp_history.HistoryNotFoundError):
            await webapp_history.export(
                session,
                users[1].id,
                {"kind": "history", "domainId": str(subscriptions[0].id)},
                Limits(),
            )


async def test_full_export_never_silently_truncates_and_csv_round_trip(history_fixture):
    engine, name, users, subscriptions = history_fixture
    await seed(engine, name, subscriptions, 3)
    query = {"kind": "history", "domainId": str(subscriptions[0].id)}
    async with AsyncSession(engine) as session:
        with pytest.raises(webapp_history.HistoryExportTooLargeError):
            await webapp_history.export(
                session, users[0].id, query, Limits(history_export_records=2)
            )
    async with AsyncSession(engine) as session:
        exported = await webapp_history.export(session, users[0].id, query, Limits())
    parsed = rows(exported)
    assert len(parsed) == 4 and all(len(row) == 20 for row in parsed)
    assert any("\u2028unexpected.example.com" in row[15] for row in parsed[1:])
    assert any("кириллица\u0085text" in row[15] for row in parsed[1:])
    assert all(row[4] == name for row in parsed[1:])
    assert not exported.has_more and exported.next_cursor is None


async def test_byte_bounded_part_cursor_is_last_delivered_not_prefetched(history_fixture):
    engine, name, users, subscriptions = history_fixture
    await seed(engine, name, subscriptions, 20, large=True)
    cursor = None
    collected = []
    lengths = []
    for _ in range(10):
        query = {"kind": "history", "domainId": str(subscriptions[0].id), "partLimit": "20"}
        if cursor:
            query["partCursor"] = cursor
        async with AsyncSession(engine) as session:
            exported = await webapp_history.export(
                session, users[0].id, query, Limits(history_export_bytes=262144)
            )
        assert len(exported.content) <= 262144
        parsed = rows(exported)[1:]
        collected.extend(row[2] for row in parsed)
        lengths.append(len(parsed))
        if not exported.has_more:
            break
        cursor = exported.next_cursor
        assert PartCursor.model_validate(decode(cursor)).last.recipient_id == parsed[-1][2]
    else:
        raise AssertionError("part_failed_to_progress")
    assert len(lengths) > 1 and sum(lengths) == 20
    assert len(collected) == len(set(collected)) == 20


async def test_export_after_first_page_reads_bounded_chunks_not_one_sql_per_item(history_fixture):
    engine, name, users, subscriptions = history_fixture
    await seed(engine, name, subscriptions, 205)
    statements = []

    def record(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(engine.sync_engine, "before_cursor_execute", record)
    try:
        async with AsyncSession(engine) as session:
            exported = await webapp_history.export(
                session,
                users[0].id,
                {"kind": "history", "domainId": str(subscriptions[0].id)},
                Limits(),
            )
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", record)
    assert len(rows(exported)) == 206
    history_selects = [
        statement for statement in statements if "JOIN domain_change_events" in statement
    ]
    assert len(history_selects) == 2 and len(statements) <= 6
    assert all("LIMIT" in statement and "ORDER BY" in statement for statement in history_selects)
