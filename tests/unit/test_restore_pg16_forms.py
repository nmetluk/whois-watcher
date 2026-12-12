"""Exact known forms are independently bound to actual native observations."""

import hashlib
import json
from pathlib import Path

from src.db.repositories.restore_inspection_sql import PG16_EQUIVALENT_DEFINITIONS
from src.services.restore_schema import migration_fingerprint, reference


def test_equivalence_pairs_match_independent_native_hash_length_and_identity_evidence():
    root = Path(__file__).resolve().parents[2]
    observed = json.loads(
        (root / "tests/fixtures/restore/pg16-definition-observations.json").read_bytes()
    )
    assert observed["migrations"] == migration_fingerprint(root)
    assert observed["source_catalog"] == reference(root).catalog
    assert observed["server_version"] == 160016
    pairs = {(v[0], v[1], v[2]): v for v in PG16_EQUIVALENT_DEFINITIONS}
    count = 0
    for section, rows in observed["objects"].items():
        for row in rows:
            pair = pairs[(section, row["table"], row["name"])]
            assert row["source"][1] == row["target"][1]  # All non-definition fields match.
            for role, definition in (("source", pair[4]), ("target", pair[5])):
                # PG jsonb string rendering for these ASCII public definitions.
                sha = hashlib.sha256(json.dumps(definition).encode()).hexdigest()
                assert (sha, len(definition)) == (row[role][0], row[role][2])
            count += 1
    assert count == len(pairs) == 2
