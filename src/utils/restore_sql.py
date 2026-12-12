"""Load the fixed repository definition without its application package exports.

Same file-by-path convention as the accepted private operational repository:
the agent remains stdlib-only; SQL itself stays owned by src/db/repositories.
Static analysis imports the actual definitions, not an Any-shaped substitute.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.db.repositories import restore_inspection_sql as _sql
else:
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / "src/db/repositories/restore_inspection_sql.py"
    spec = importlib.util.spec_from_file_location("_ww_restore_inspection_sql", path)
    if spec is None or spec.loader is None:
        raise ValueError("restore_repository_unavailable")
    _sql = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(_sql)

HEAD = _sql.HEAD
SERVER_VERSION = _sql.SERVER_VERSION
RELATIONS = _sql.RELATIONS
SESSION_SETTINGS = _sql.SESSION_SETTINGS
CATALOG_QUERY = _sql.CATALOG_QUERY
CATALOG_OBJECT_QUERY = _sql.CATALOG_OBJECT_QUERY
IDENTITY_QUERY = _sql.IDENTITY_QUERY
CLUSTER_QUERY = _sql.CLUSTER_QUERY
INVARIANTS_QUERY = _sql.INVARIANTS_QUERY
SEQUENCE_TABLES = _sql.SEQUENCE_TABLES
copy_query = _sql.copy_query

sequence_query = _sql.sequence_query
inspection_script = _sql.inspection_script
