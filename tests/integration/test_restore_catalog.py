"""Execute the fixed catalog query on the existing disposable migrated CI PG.

This syntax/fidelity guard is not the exact PG16.16/C reference capture; that
reference still comes only from the dedicated approved native fixture.
"""

from sqlalchemy import text

from src.db.repositories.restore_inspection_sql import CATALOG_QUERY
from src.services.restore_schema import catalog_digest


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
