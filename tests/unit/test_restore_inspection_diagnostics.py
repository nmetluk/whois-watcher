"""Private CI diagnostics preserve real repository execution and privacy."""

import json
from types import MethodType
from unittest.mock import create_autospec

import pytest

from scripts.release_lib import drill_execution
from scripts.release_lib.contracts import ReleaseError
from src.db.repositories.restore_target_inspection import InspectionTransport
from src.services.backup_store import BackupStore
from src.services.restore_contracts import PhysicalIdentity
from src.services.restore_oracle import OracleBudget
from src.services.restore_schema import SchemaReference, catalog_digest
from src.utils.restore_sql import (
    CATALOG_OBJECT_QUERY,
    CATALOG_QUERY,
    IDENTITY_QUERY,
    inspection_script,
)
from tests.restore.native_roundtrip import (
    catalog_diagnostics,
    catalog_object_diagnostics,
    inspection_diagnostics,
)
from tests.unit.test_backup_store import HASH, archive


@pytest.mark.parametrize(
    "fault", [None, "unlisted", "unlisted_struct", "provider", "diagnostic_failure"]
)
async def test_real_inspection_error_identity_query_count_and_closed_output(
    tmp_path, capsys, fault
):
    source = archive(BackupStore(tmp_path / "backups"))
    before = PhysicalIdentity("654321", "new_target", 160016, "UTF8", "C", "C", "c", None)
    identity = {**before.data(), "head": source.database.head, "size": 8192}
    expected = SchemaReference(
        1,
        source.database.head,
        HASH,
        HASH,
        "b" * 40,
        "approved synthetic PG16.16: alembic upgrade head",
    )
    original = (
        ReleaseError("private arbitrary message")
        if fault == "unlisted"
        else (
            ReleaseError({"private": "unhashable diagnostic"})
            if fault == "unlisted_struct"
            else RuntimeError("private provider message")
        )
    )
    transport = create_autospec(InspectionTransport, instance=True)

    async def sql(script, sink=None, cap=65536):
        if script == inspection_script(IDENTITY_QUERY):
            return json.dumps(identity).encode()
        if script == inspection_script(CATALOG_OBJECT_QUERY):
            if fault == "diagnostic_failure":
                raise RuntimeError("MUST_NOT_LOG_PRIVATE_DIAGNOSTIC")
            return b'{"constraints":[],"indexes":[]}'
        assert script == inspection_script(CATALOG_QUERY)
        if fault in ("unlisted", "unlisted_struct", "provider"):
            raise original
        return b"{}"  # Actual catalog reader rejects a mismatched full digest.

    transport.sql.side_effect = sql
    with inspection_diagnostics():
        observed = drill_execution.inspection(transport, expected)
        with pytest.raises(Exception) as caught:
            await observed.verify(source, b"k" * 32, before, OracleBudget())
    assert isinstance(observed.verify, MethodType) and observed.verify.__func__.__name__ == "verify"
    failure = fault in ("unlisted", "unlisted_struct", "provider")
    if failure:
        assert caught.value is original
    else:
        assert isinstance(caught.value, ReleaseError) and str(caught.value) == "schema_profile"
    queries = [
        inspection_script(IDENTITY_QUERY),
        inspection_script(CATALOG_QUERY),
    ]
    if not failure:
        queries.append(inspection_script(CATALOG_OBJECT_QUERY))
    assert [call.args[0] for call in transport.sql.await_args_list] == queries
    prefix = ""
    if not failure:
        prefix = (
            "Restore: catalog object diagnostics unavailable\n"
            if fault == "diagnostic_failure"
            else 'RESTORE_TARGET_CATALOG_OBJECTS={"constraints":[],"indexes":[]}\n'
        )
    assert capsys.readouterr().out == (
        prefix
        + "Restore: actual target inspection rejected: "
        + ("unclassified_inspection_error" if failure else "schema_profile")
        + "\n"
    )


def test_catalog_diagnostics_only_emit_fixed_section_hex_hashes(capsys):
    value = {
        "columns": {"sha256": "a" * 64, "private_expression": "MUST_NOT_LOG"},
        "constraints": {"sha256": "MUST_NOT_LOG"},
        "private_schema": {"sha256": "b" * 64},
    }
    catalog_diagnostics("SOURCE", value)
    assert capsys.readouterr().out == (
        "RESTORE_SOURCE_CATALOG_DIGEST="
        + catalog_digest(value)
        + "\n"
        + 'RESTORE_SOURCE_CATALOG_SECTIONS={"columns":"'
        + "a" * 64
        + '"}\n'
    )
    with pytest.raises(ValueError, match="fixture_catalog_role"):
        catalog_diagnostics("MUST_NOT_LOG", value)
    assert capsys.readouterr().out == ""


def test_catalog_object_observation_redacts_definitions_unknown_names_and_bad_shapes(capsys):
    row = ["user_domains", "user_domains_pkey", "a" * 64, "b" * 64, 42]
    catalog_object_diagnostics(
        "SOURCE",
        {
            "constraints": [
                row,
                [[], "bad", "a" * 64, "b" * 64, 1],
                ["users", "PRIVATE EXPRESSION", "a" * 64, "b" * 64, 1],
            ],
            "indexes": [],
            "PRIVATE_EXPRESSION": [row],
        },
    )
    assert capsys.readouterr().out == (
        "RESTORE_SOURCE_CATALOG_OBJECTS="
        + json.dumps({"constraints": [row], "indexes": []}, sort_keys=True, separators=(",", ":"))
        + "\n"
    )
    with pytest.raises(ValueError, match="fixture_object_metadata_limit"):
        catalog_object_diagnostics("SOURCE", {"constraints": ["x" * 65536]})
    assert capsys.readouterr().out == ""
