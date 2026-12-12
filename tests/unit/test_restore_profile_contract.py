from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from src.config.limits import Limits
from src.config.settings import Settings
from src.db.models import Base
from src.db.repositories.restore_inspection_sql import RELATIONS, copy_query


def test_fixed_projection_names_match_real_orm_including_all_pk_components() -> None:
    names = {r[0] for r in RELATIONS}
    assert names == set(Base.metadata.tables) | {"alembic_version"}
    for name, columns, order in RELATIONS:
        if name == "alembic_version":
            continue
        table = Base.metadata.tables[name]
        assert columns == tuple(c.name for c in table.columns)
        assert tuple(q.split('"')[1] for q in order) == tuple(c.name for c in table.primary_key)
    with pytest.raises(ValueError, match="unsupported_relation"):
        copy_query("users; DROP TABLE users")


def test_default_off_needs_no_new_environment_or_private_files() -> None:
    settings = Settings(
        _env_file=None,
        bot_token="synthetic",
        webhook_base_url="https://own.invalid",
        webhook_secret="synthetic",
    )
    assert settings.restore_drill_enabled is False
    assert settings.restore_drill_control_profile is None
    with pytest.raises(ValidationError, match="private_absolute_profile"):
        Settings(
            _env_file=None,
            bot_token="synthetic",
            webhook_base_url="https://own.invalid",
            webhook_secret="synthetic",
            restore_drill_enabled=True,
            restore_drill_control_profile=Path("relative"),
        )


@pytest.mark.parametrize(
    "field,value",
    [
        ("restore_drill_total_timeout_seconds", 901),
        ("restore_drill_max_archive_bytes", 67108865),
        ("restore_drill_max_oracle_rows", 0),
        ("restore_drill_clock_skew_seconds", -1),
    ],
)
def test_new_limits_cannot_raise_approved_ceilings(field: str, value: int) -> None:
    with pytest.raises(ValidationError):
        Limits.model_validate({field: value})


def test_tightening_preserves_cleanup_and_row_reserves() -> None:
    with pytest.raises(ValidationError, match="cleanup_reserve"):
        Limits(_env_file=None, restore_drill_total_timeout_seconds=60)
    with pytest.raises(ValidationError, match="row_budget"):
        Limits(_env_file=None, restore_drill_max_oracle_bytes=1024)


def test_active_limits_are_closed_wire_bounds_and_can_only_tighten():
    from dataclasses import replace

    from src.services.restore_contracts import DrillBounds
    from src.services.restore_dispatch import request_bounds

    active = Limits(
        _env_file=None,
        restore_drill_restore_timeout_seconds=7,
        restore_drill_cleanup_timeout_seconds=11,
    )
    bounded = request_bounds(active)
    assert bounded.restore_timeout_seconds == 7 and bounded.cleanup_timeout_seconds == 11
    assert DrillBounds.read(bounded.data()) == bounded
    with pytest.raises(ValueError, match="drill_bound"):
        replace(bounded, restore_timeout_seconds=361).validate()
    raw = bounded.data()
    raw["max_archive_bytes"] = True
    with pytest.raises(ValueError, match="invalid_type"):
        DrillBounds.read(raw)
