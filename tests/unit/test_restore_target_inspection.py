from __future__ import annotations

import dataclasses
import json
import struct
from unittest.mock import create_autospec

import pytest

from src.db.repositories.restore_target_inspection import (
    InspectionTransport,
    TargetInspectionRepository,
)
from src.services.backup_store import BackupStore
from src.services.restore_contracts import PhysicalIdentity
from src.services.restore_oracle import COPY_HEADER, OracleBudget
from src.services.restore_schema import SchemaReference
from src.utils.restore_sql import (
    CATALOG_OBJECT_QUERY,
    CATALOG_QUERY,
    CLUSTER_QUERY,
    IDENTITY_QUERY,
    INVARIANTS_QUERY,
    RELATIONS,
    SEQUENCE_TABLES,
    SESSION_SETTINGS,
    copy_query,
    inspection_script,
    sequence_query,
)
from tests.unit.test_backup_store import HASH, archive


def test_fixed_scripts_set_and_verify_every_setting_and_reject_arbitrary_sql() -> None:
    for query in (
        CATALOG_QUERY,
        CATALOG_OBJECT_QUERY,
        CLUSTER_QUERY,
        IDENTITY_QUERY,
        INVARIANTS_QUERY,
    ):
        script = inspection_script(query).decode()
        assert script.startswith("BEGIN READ ONLY;") and script.endswith("COMMIT;")
        for name, value in SESSION_SETTINGS:
            assert 'SET LOCAL "' + name + "\" = '" + value + "';" in script
            assert "current_setting('" + name + "') <> '" + value + "'" in script
    for name in SEQUENCE_TABLES:
        query = sequence_query(name)
        assert "nextval" not in query and "setval" not in query
        assert " IS NULL OR " in query and " BETWEEN s.seqmin AND s.seqmax" in query
        inspection_script(query)
    for table, _, _ in RELATIONS:
        script = inspection_script(copy_query(table), binary=True)
        assert b"COPY (SELECT pg_catalog.row_to_json(r, false)::text" in script
        assert b"TO STDOUT WITH (FORMAT binary);" in script
    with pytest.raises(ValueError, match="inspection_query_not_allowed"):
        inspection_script("SELECT 1; DELETE FROM public.users;")
    with pytest.raises(ValueError, match="inspection_query_not_allowed"):
        inspection_script(CATALOG_QUERY, binary=True)


@pytest.mark.parametrize(
    "fault", [None, "same_cluster", "changed_cluster", "wrong_bytes", "sequence"]
)
async def test_full_fixed_target_oracle_has_sensitive_identity_and_content_controls(
    tmp_path, fault
):
    source = archive(BackupStore(tmp_path / "backups"))
    before = PhysicalIdentity("654321", "new_target", 160016, "UTF8", "C", "C", "c", None)
    identity = {**before.data(), "head": source.database.head, "size": 8192}
    if fault == "same_cluster":
        # Stable pre/post identity, but it belongs to SOURCE: this isolates
        # independence rather than accidentally failing the changed-ID guard.
        before = dataclasses.replace(before, cluster=source.database.cluster)
        identity["cluster"] = source.database.cluster
    if fault == "changed_cluster":
        identity["cluster"] = "654322"
    expected = SchemaReference(
        1,
        source.database.head,
        HASH,
        HASH,
        "b" * 40,
        "approved synthetic PG16.16: alembic upgrade head",
    )
    transport = create_autospec(InspectionTransport, instance=True)
    copied = []

    async def sql(script, sink=None, cap=65536):
        if script == inspection_script(IDENTITY_QUERY):
            return json.dumps(identity).encode()
        if sink is not None:
            copied.append(script)
            wire = COPY_HEADER + b"\xff\xff"
            if fault == "wrong_bytes":
                # Valid binary COPY, different row set; not a framing error.
                wire = COPY_HEADER + b"\x00\x01\x00\x00\x00\x02{}\xff\xff"
            await sink(wire)
            return b""
        if fault == "sequence" and script == inspection_script(sequence_query(SEQUENCE_TABLES[0])):
            return b"f\n"
        return b"t\n"

    transport.sql.side_effect = sql
    repo = TargetInspectionRepository(transport, expected)
    # Catalog digests have separate real-PG coverage. Preserve its boundary here.
    repo.catalog = create_autospec(repo.catalog, return_value=HASH)
    codes = {
        "same_cluster": "independent_cluster",
        "changed_cluster": "independent_cluster",
        "wrong_bytes": "data_oracle_mismatch",
        "sequence": "sequence_high_water",
    }
    if fault:
        with pytest.raises(ValueError, match=codes[fault]):
            await repo.verify(source, b"k" * 32, before, OracleBudget())
    else:
        result = await repo.verify(source, b"k" * 32, before, OracleBudget())
        assert dataclasses.asdict(before) == {
            k: v for k, v in result.data().items() if k not in {"head", "size"}
        }
        assert copied == [
            inspection_script(copy_query(name), binary=True) for name, _, _ in RELATIONS
        ]
        assert repo.catalog.await_count == 2


async def test_data_copy_stream_uses_shared_data_budget_instead_of_metadata_cap():
    expected = SchemaReference(
        1,
        "20261211_freshness",
        HASH,
        HASH,
        "b" * 40,
        "approved synthetic PG16.16: alembic upgrade head",
    )
    transport = create_autospec(InspectionTransport, instance=True)
    row = b'{"payload":"' + b"x" * 70000 + b'"}'
    large = COPY_HEADER + struct.pack("!hi", 1, len(row)) + row + b"\xff\xff"
    calls = []

    async def sql(script, sink=None, cap=65536):
        wire = (
            large
            if script == inspection_script(copy_query("users"), binary=True)
            else COPY_HEADER + b"\xff\xff"
        )
        assert sink is not None
        calls.append(cap)
        if len(wire) > cap:
            raise ValueError("test_stream_hit_metadata_cap")
        for offset in range(0, len(wire), 65536):
            await sink(wire[offset : offset + 65536])
        return b""

    transport.sql.side_effect = sql
    budget = OracleBudget(max_bytes=1024**2)
    result = await TargetInspectionRepository(transport, expected).oracle(b"k" * 32, budget)
    assert next(t for t in result if t.table == "public.users").copy_bytes == len(large)
    assert sum(t.rows for t in result) == 1
    assert calls == sorted(calls, reverse=True) and calls[0] == 1024**2
    assert budget.used_bytes == len(large) + 21 * (len(RELATIONS) - 1)
