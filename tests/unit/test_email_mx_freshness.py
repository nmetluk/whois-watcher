"""TASK0155: strict UTC observation boundary, not attempt/schedule/deep build time."""

import subprocess
import sys
from datetime import UTC, datetime, timedelta, timezone

import pytest

from src.utils.mx_freshness import mx_observation_is_fresh

NOW = datetime(2026, 12, 20, 12, 0, 0, 123456, tzinfo=UTC)


def test_repository_freshness_policy_does_not_import_network_collectors():
    result = subprocess.run(
        [
            sys.executable,
            "-W",
            "error",
            "-c",
            """
import sys
from src.db.repositories.email_intel_cache import EmailIntelCacheRepository
assert 'src.email_intel.deep_client' not in sys.modules, 'email_collectors_eagerly_loaded'
print('repository_import_ok')
""",
        ],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == "repository_import_ok\n"


@pytest.mark.parametrize(
    "age,fresh",
    [
        (timedelta(0), True),
        (timedelta(hours=24) - timedelta(microseconds=1), True),
        (timedelta(hours=24), False),
        (timedelta(hours=24, microseconds=1), False),
        (timedelta(days=7), False),
        (-timedelta(microseconds=1), False),
    ],
)
def test_exact_success_observation_boundary(age, fresh):
    assert mx_observation_is_fresh(NOW - age, now=NOW) is fresh
    assert (
        mx_observation_is_fresh((NOW - age).astimezone(timezone(timedelta(hours=3))), now=NOW)
        is fresh
    )


def test_unknown_time_is_not_promoted_to_a_fresh_observation():
    assert not mx_observation_is_fresh(None, now=NOW)
    assert not mx_observation_is_fresh(NOW.replace(tzinfo=None), now=NOW)
    with pytest.raises(ValueError):
        mx_observation_is_fresh(NOW, now=NOW.replace(tzinfo=None))
