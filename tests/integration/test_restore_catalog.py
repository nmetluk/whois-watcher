"""Execute the fixed catalog query on the existing disposable migrated CI PG.

This syntax/fidelity guard is not the exact PG16.16/C reference capture; that
reference still comes only from the dedicated approved native fixture.
"""

from sqlalchemy import text

from src.db.repositories.restore_inspection_sql import (
    CATALOG_OBJECT_QUERY,
    CATALOG_QUERY,
    PG16_EQUIVALENT_DEFINITIONS,
)
from src.services.restore_schema import catalog_digest


async def test_logical_catalog_preserves_empty_null_arrays_and_rejects_bad_shapes(real_db_session):
    import json

    import pytest
    from sqlalchemy.exc import DBAPIError

    from src.db.repositories import restore_inspection_sql as sql

    query = sql._LOGICAL_CATALOG_DETAIL.replace(
        sql._CATALOG_DETAIL, "SELECT CAST(:data AS jsonb) AS data"
    )
    async with real_db_session.begin():
        value = {"constraints": None, "indexes": None}
        assert (
            await real_db_session.execute(text(query), {"data": json.dumps(value)})
        ).scalar_one() == value
        for section, table, name, index, source, restored in PG16_EQUIVALENT_DEFINITIONS:
            row = (
                [table, name, "c", restored, True, False, False]
                if section == "constraints"
                else [table, name, restored, True, True]
            )
            data = {"constraints": None, "indexes": None, section: [row]}
            actual = (
                await real_db_session.execute(text(query), {"data": json.dumps(data)})
            ).scalar_one()
            expected = list(row)
            expected[index] = source
            assert actual[section] == [expected]
            for position, changed_value in (
                (0, "other_table"),
                (1, "other_object"),
                (index, "unrecognized expression"),
            ):
                changed_row = list(row)
                changed_row[position] = changed_value
                changed_data = {**data, section: [changed_row]}
                actual = (
                    await real_db_session.execute(text(query), {"data": json.dumps(changed_data)})
                ).scalar_one()
                assert actual == changed_data  # Exact identity AND exact form are required.
        async with real_db_session.begin_nested() as changed:
            with pytest.raises(DBAPIError):
                await real_db_session.execute(
                    text(query), {"data": json.dumps({"constraints": "bad", "indexes": None})}
                )
            await changed.rollback()
        await real_db_session.rollback()


async def test_exact_known_pg16_reparse_forms_preserve_full_catalog_and_reject_semantic_changes(
    real_db_session,
):
    from src.db.repositories.restore_inspection import RestoreInspectionRepository
    from src.services.restore_schema import SchemaReference
    from src.utils.restore_sql import HEAD

    reference = SchemaReference(
        1,
        HEAD,
        "sha256:" + "a" * 64,
        "sha256:" + "a" * 64,
        "a" * 40,
        "approved synthetic PG16.16: alembic upgrade head",
    )
    async with real_db_session.begin(), real_db_session.begin_nested() as savepoint:
        repo = RestoreInspectionRepository(await real_db_session.connection(), reference)
        await repo.configure()

        async def signature():
            return catalog_digest((await real_db_session.execute(text(CATALOG_QUERY))).scalar_one())

        before = await signature()
        raw_before = (await real_db_session.execute(text(CATALOG_OBJECT_QUERY))).scalar_one()
        constraint = PG16_EQUIVALENT_DEFINITIONS[0]
        index = PG16_EQUIVALENT_DEFINITIONS[1]
        # Exactly what pg_dump's emitted definitions do on reparse. All changes
        # stay in this own synthetic transaction and are rolled back.
        await real_db_session.execute(
            text("ALTER TABLE public.whois_check_intents DROP CONSTRAINT ck_intent_target")
        )
        await real_db_session.execute(
            text(
                "ALTER TABLE public.whois_check_intents ADD CONSTRAINT ck_intent_target "
                + constraint[4]
            )
        )
        await real_db_session.execute(text("DROP INDEX public.ix_system_events_severity_created"))
        await real_db_session.execute(text(index[4]))
        raw_after = (await real_db_session.execute(text(CATALOG_OBJECT_QUERY))).scalar_one()
        assert raw_before != raw_after  # Actual PG deparser difference, not a mocked catalog.
        assert await signature() == before
        # Weakening the upper bound remains detectable, even though all current
        # data still satisfy it; known-equivalent forms do not admit arbitrary SQL.
        async with real_db_session.begin_nested() as changed:
            await real_db_session.execute(
                text("ALTER TABLE public.whois_check_intents DROP CONSTRAINT ck_intent_target")
            )
            await real_db_session.execute(
                text(
                    "ALTER TABLE public.whois_check_intents ADD CONSTRAINT ck_intent_target "
                    + constraint[4].replace("<= 253", "<= 254")
                )
            )
            assert await signature() != before
            await changed.rollback()
        async with real_db_session.begin_nested() as changed:
            await real_db_session.execute(
                text("DROP INDEX public.ix_system_events_severity_created")
            )
            await real_db_session.execute(text(index[4].replace("'critical'", "'warning'")))
            assert await signature() != before
            await changed.rollback()
        assert await signature() == before
        await savepoint.rollback()


async def test_known_reparse_expression_pairs_have_identical_boundary_and_null_truth_tables(
    real_db_session,
):
    constraint = PG16_EQUIVALENT_DEFINITIONS[0]
    index = PG16_EQUIVALENT_DEFINITIONS[1]
    async with real_db_session.begin():
        for value in (
            None,
            "",
            "a",
            "a" * 253,
            "a" * 254,
            "UPPER",
            "xn--p1ai",
            "пример",
            "a b",
            "a_",
        ):
            source, restored = constraint[4][6:], constraint[5][6:]
            query = (
                "SELECT "
                + source
                + ","
                + restored
                + " FROM (SELECT CAST(:value AS text) AS target_domain) AS sample"
            )
            row = (await real_db_session.execute(text(query), {"value": value})).one()
            assert row[0] == row[1]
        for value in (None, "", "info", "warning", "error", "critical", "ERROR", "ошибка"):
            source, restored = index[4].split(" WHERE ", 1)[1], index[5].split(" WHERE ", 1)[1]
            query = (
                "SELECT "
                + source
                + ","
                + restored
                + " FROM (SELECT CAST(:value AS varchar(16)) AS severity) AS sample"
            )
            row = (await real_db_session.execute(text(query), {"value": value})).one()
            assert row[0] == row[1]
        await real_db_session.rollback()


async def test_fixed_object_hash_diagnostics_are_readonly_bounded_and_do_not_return_definitions(
    real_db_session,
):
    import re

    from scripts.release_lib.contracts import canonical

    async with real_db_session.begin():
        value = (await real_db_session.execute(text(CATALOG_OBJECT_QUERY))).scalar_one()
        assert set(value) == {"constraints", "indexes"}
        assert len(canonical(value)) <= 65536
        for rows in value.values():
            assert rows
            for row in rows:
                assert len(row) == 5 and all(isinstance(s, str) for s in row[:4])
                assert all(re.fullmatch("[0-9a-f]{64}", s) for s in row[2:4])
                assert isinstance(row[4], int) and row[4] > 0
        await real_db_session.rollback()


async def test_logical_catalog_preserves_visible_order_without_dropped_attribute_holes(
    real_db_session,
):
    # A query-only mutant isolates the old physical-ordinal identity. It must
    # observe the mismatch that the logical identity deliberately removes.
    physical_query = CATALOG_QUERY.replace("a.visible_ordinal,a.attname", "a.attnum,a.attname")
    async with real_db_session.begin(), real_db_session.begin_nested() as savepoint:
        # A logical dump recreates visible columns; physical attnum holes from
        # historical DROP COLUMN are not portable logical schema identity.
        await real_db_session.execute(
            text(
                "CREATE TABLE public.restore_column_hole (id integer PRIMARY KEY, discarded text, value text)"
            )
        )
        await real_db_session.execute(
            text("ALTER TABLE public.restore_column_hole DROP COLUMN discarded")
        )
        with_hole = catalog_digest(
            (await real_db_session.execute(text(CATALOG_QUERY))).scalar_one()
        )
        physical_hole = catalog_digest(
            (await real_db_session.execute(text(physical_query))).scalar_one()
        )
        await real_db_session.execute(text("DROP TABLE public.restore_column_hole"))
        await real_db_session.execute(
            text("CREATE TABLE public.restore_column_hole (id integer PRIMARY KEY, value text)")
        )
        compact = catalog_digest((await real_db_session.execute(text(CATALOG_QUERY))).scalar_one())
        assert compact == with_hole
        physical_compact = catalog_digest(
            (await real_db_session.execute(text(physical_query))).scalar_one()
        )
        assert physical_compact != physical_hole
        await real_db_session.execute(
            text("ALTER TABLE public.restore_column_hole ALTER COLUMN value TYPE varchar(10)")
        )
        changed_type = catalog_digest(
            (await real_db_session.execute(text(CATALOG_QUERY))).scalar_one()
        )
        assert changed_type != compact
        await real_db_session.execute(text("DROP TABLE public.restore_column_hole"))
        await real_db_session.execute(
            text("CREATE TABLE public.restore_column_hole (value text, id integer PRIMARY KEY)")
        )
        reordered = catalog_digest(
            (await real_db_session.execute(text(CATALOG_QUERY))).scalar_one()
        )
        assert reordered != compact  # Column order remains an enforced invariant.
        await savepoint.rollback()


async def test_native_synthetic_corpus_is_legal_orm_state_in_every_relation(real_db_session):
    from sqlalchemy import func, select

    from src.db.models import Base
    from src.utils.restore_sql import RELATIONS
    from tests.restore.native_data import seed

    async with real_db_session.begin():
        await seed(real_db_session)
        for name, _, _ in RELATIONS:
            table = Base.metadata.tables.get(name)
            if table is not None:
                assert (
                    await real_db_session.execute(select(func.count()).select_from(table))
                ).scalar_one() > 0
        await real_db_session.rollback()


async def test_real_copy_oracle_and_scoped_ownership_are_sensitive_with_legal_corpus(
    real_db_session,
):
    import pytest
    from sqlalchemy import select, update

    from src.db.models import DomainGroup, User, UserDomain, WhoisCheckIntent
    from src.db.repositories.restore_inspection import RestoreInspectionRepository
    from src.services.restore_oracle import OracleBudget
    from src.services.restore_schema import SchemaReference
    from src.utils.restore_sql import HEAD
    from tests.restore.native_data import seed

    expected = SchemaReference(
        1,
        HEAD,
        "sha256:" + "a" * 64,
        "sha256:" + "a" * 64,
        "a" * 40,
        "approved synthetic PG16.16: alembic upgrade head",
    )
    async with real_db_session.begin():
        await seed(real_db_session)
        # configure() deliberately narrows search_path to pg_catalog. Keep the
        # subsequent ORM fault injections explicitly scoped to public as well.
        connection = await real_db_session.connection()
        await connection.execution_options(schema_translate_map={None: "public"})
        repo = RestoreInspectionRepository(connection, expected)
        await repo.configure()
        await repo.invariants()
        baseline = await repo.oracle(b"k" * 32, OracleBudget())
        assert baseline == await repo.oracle(b"k" * 32, OracleBudget())
        assert baseline != await repo.oracle(b"w" * 32, OracleBudget())
        async with real_db_session.begin_nested() as savepoint:
            await real_db_session.execute(update(UserDomain).values(note="changed synthetic cell"))
            altered = await repo.oracle(b"k" * 32, OracleBudget())
            assert [v for v in baseline if v.table != "public.user_domains"] == [
                v for v in altered if v.table != "public.user_domains"
            ]
            assert baseline != altered
            await savepoint.rollback()
        assert baseline == await repo.oracle(b"k" * 32, OracleBudget())
        async with real_db_session.begin_nested() as savepoint:
            foreign = (
                await real_db_session.execute(select(User.id).where(User.telegram_id == 127002))
            ).scalar_one()
            await real_db_session.execute(update(DomainGroup).values(user_id=foreign))
            with pytest.raises(ValueError, match="data_invariants"):
                await repo.invariants()
            await savepoint.rollback()
        async with real_db_session.begin_nested() as savepoint:
            # Existing cache/FK, but the wrong registrable identity for owner.
            await real_db_session.execute(
                update(WhoisCheckIntent).values(target_domain="example.de")
            )
            with pytest.raises(ValueError, match="data_invariants"):
                await repo.invariants()
            await savepoint.rollback()
        await repo.invariants()
        await real_db_session.rollback()


async def test_existing_operational_profile_uses_its_context_then_restores_serializer(
    real_db_session,
):
    from scripts.release_lib.schema import PROFILE_DIGEST
    from src.db.repositories.restore_inspection import RestoreInspectionRepository
    from src.services.restore_schema import SchemaReference
    from src.utils.restore_sql import HEAD

    expected = SchemaReference(
        1,
        HEAD,
        "sha256:" + "a" * 64,
        "sha256:" + "a" * 64,
        "a" * 40,
        "approved synthetic PG16.16: alembic upgrade head",
    )
    connection = await real_db_session.connection()
    repo = RestoreInspectionRepository(connection, expected)
    await repo.configure()
    assert await repo.operational_digest() == PROFILE_DIGEST
    assert (await connection.execute(text("SHOW search_path"))).scalar_one() == "pg_catalog"
    assert (await connection.execute(text("SHOW IntervalStyle"))).scalar_one() == "iso_8601"


async def test_real_catalog_query_has_stable_language_handlers_and_detects_extra_type(
    real_db_session,
):
    async with real_db_session.begin():
        first = (await real_db_session.execute(text(CATALOG_QUERY))).scalar_one()
        assert first["languages"]["count"] >= 3
        assert first["functions"]["count"] == 1
        assert first["extensions"]["count"] >= 1
        assert first["nonrow_types"]["count"] == 0
        baseline = catalog_digest(first)
        assert (
            catalog_digest((await real_db_session.execute(text(CATALOG_QUERY))).scalar_one())
            == baseline
        )
        async with real_db_session.begin_nested() as savepoint:
            await real_db_session.execute(
                text("CREATE TYPE public.restore_catalog_control AS ENUM ('synthetic')")
            )
            changed = (await real_db_session.execute(text(CATALOG_QUERY))).scalar_one()
            assert changed["nonrow_types"]["count"] == 1
            assert catalog_digest(changed) != baseline
            await savepoint.rollback()
        restored = (await real_db_session.execute(text(CATALOG_QUERY))).scalar_one()
        assert catalog_digest(restored) == baseline
