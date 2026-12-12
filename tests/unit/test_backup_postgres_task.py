"""Original ordinary backup scenarios retained at the typed executor boundary.

Real FS/store/producer/task/Redis serialization; actual Linux process/PG tests
cover the executor separately. No permissive fake process attributes.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from redis.asyncio import Redis

from src.config.limits import Limits
from src.config.settings import Settings
from src.tasks.backup_postgres import backup_postgres


@pytest.fixture
def mock_settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        bot_token="synthetic",
        webhook_base_url="https://own.invalid",
        webhook_secret="synthetic",
        postgres_password="pw",
        backup_dir=str(tmp_path),
        backup_keep=3,
        backup_min_bytes=100,
    )


@pytest.fixture
def mock_sync_redis() -> AsyncMock:
    value = AsyncMock(spec=Redis)
    value.set = AsyncMock(spec=Redis.set)
    return value


async def execute_ok(program: str, args: list[str], **_kwargs: object) -> bytes:
    if program == "pg_dump":
        Path(args[args.index("-f") + 1]).write_bytes(b"x" * 200)
        return b""
    assert program == "pg_restore" and args[0] == "--list"
    return b"synthetic-private-TOC"


class TestBackupPostgres:
    async def test_success_writes_status_and_rotates(
        self, mock_sync_redis: AsyncMock, mock_settings: Settings
    ) -> None:
        root = Path(mock_settings.backup_dir)
        root.chmod(0o755)
        for i in range(5):
            (root / f"ww-20261201-{i:06d}.dump").write_bytes(b"legacy")
        with patch(
            "src.services.backup_producer.execute", autospec=True, side_effect=execute_ok
        ) as command:
            result = await backup_postgres(
                {"settings": mock_settings, "sync_redis": mock_sync_redis}
            )
        assert result["status"] == "success" and result["ok"] is True
        assert result["size"] == 200 and result["drill_eligible"] is False
        assert len(list(root.glob("*.dump"))) == 3
        assert Path(result["path"]).stat().st_mode & 0o777 == 0o600
        assert not (root / ".drill-metadata").exists()
        assert command.await_count == 2
        mock_sync_redis.set.assert_awaited_once()
        args, kwargs = mock_sync_redis.set.call_args
        assert args[0] == "ops:last_backup" and kwargs == {"ex": 7200}
        assert json.loads(args[1])["ok"] is True

    async def test_pg_dump_fails_marks_ok_false(self, mock_settings: Settings) -> None:
        with patch(
            "src.services.backup_producer.execute",
            autospec=True,
            side_effect=ValueError("child_failed"),
        ) as command:
            result = await backup_postgres({"settings": mock_settings})
        assert result["ok"] is False and result["error"] == "backup_failed"
        assert command.await_count == 1

    async def test_small_dump_fails_verify(self, mock_settings: Settings) -> None:
        async def small(program: str, args: list[str], **kwargs: object) -> bytes:
            assert program == "pg_dump"
            Path(args[args.index("-f") + 1]).write_bytes(b"x")
            return b""

        with patch(
            "src.services.backup_producer.execute", autospec=True, side_effect=small
        ) as command:
            result = await backup_postgres({"settings": mock_settings})
        assert result["ok"] is False and result["drill_eligible"] is False
        assert command.await_count == 1  # Do not attempt TOC/repeat dump after failure.

    async def test_verify_fails_marks_not_ok(self, mock_settings: Settings) -> None:
        async def fail(program: str, args: list[str], **kwargs: object) -> bytes:
            if program == "pg_restore":
                raise ValueError("child_failed")
            return await execute_ok(program, args, **kwargs)

        with patch(
            "src.services.backup_producer.execute", autospec=True, side_effect=fail
        ) as command:
            result = await backup_postgres({"settings": mock_settings})
        assert result["ok"] is False and result["status"] == "failed"
        assert command.await_count == 2

    async def test_task_never_raises_on_subprocess_error(self, mock_settings: Settings) -> None:
        with patch(
            "src.services.backup_producer.execute",
            autospec=True,
            side_effect=RuntimeError("MUST_NOT_LEAK_SQL_OR_SECRET"),
        ):
            result = await backup_postgres({"settings": mock_settings})
        assert result["ok"] is False and result["error"] == "backup_failed"
        assert "MUST_NOT_LEAK" not in json.dumps(result)

    async def test_rotation_keeps_exactly_keep_files(self, mock_settings: Settings) -> None:
        mock_settings.backup_keep = 2
        root = Path(mock_settings.backup_dir)
        for i in range(4):
            (root / f"ww-20261201-{i:06d}.dump").write_bytes(b"legacy")
        with patch(
            "src.services.backup_producer.execute",
            autospec=True,
            side_effect=ValueError("child_failed"),
        ):
            result = await backup_postgres({"settings": mock_settings})
        assert result["ok"] is False
        assert len(list(root.glob("*.dump"))) == 2  # Legacy rotation also after failed dump.


async def test_enabled_missing_enrichment_still_runs_one_ordinary_dump(
    mock_settings: Settings,
    tmp_path: Path,
) -> None:
    mock_settings.restore_drill_enabled = True
    mock_settings.restore_drill_control_profile = tmp_path / "not-installed.json"
    with patch(
        "src.services.backup_producer.execute", autospec=True, side_effect=execute_ok
    ) as command:
        result = await backup_postgres({"settings": mock_settings})
    assert result["ok"] is True and result["drill_eligible"] is False
    assert result["drill_error"] == "enrichment_unavailable"
    assert [c.args[0] for c in command.await_args_list].count("pg_dump") == 1


async def test_cancellation_has_no_successful_redis_record(
    mock_settings: Settings,
    mock_sync_redis: AsyncMock,
) -> None:
    with (
        patch(
            "src.services.backup_producer.execute",
            autospec=True,
            side_effect=asyncio.CancelledError,
        ),
        pytest.raises(asyncio.CancelledError),
    ):
        await backup_postgres({"settings": mock_settings, "sync_redis": mock_sync_redis})
    mock_sync_redis.set.assert_not_awaited()


async def test_active_settings_and_limits_do_not_eagerly_read_global(
    mock_settings: Settings,
) -> None:
    with (
        patch("src.tasks.backup_postgres.get_settings", side_effect=AssertionError("global")),
        patch("src.tasks.backup_postgres.get_limits", side_effect=AssertionError("global")),
        patch("src.services.backup_producer.execute", autospec=True, side_effect=execute_ok),
    ):
        result = await backup_postgres(
            {"settings": mock_settings, "limits": Limits(_env_file=None)}
        )
    assert result["ok"] is True


async def test_empty_toc_is_not_an_ordinary_success_and_never_repeats_dump(mock_settings):
    async def empty_toc(program, args, **kwargs):
        if program == "pg_dump":
            return await execute_ok(program, args, **kwargs)
        return b" \n"

    with patch(
        "src.services.backup_producer.execute", autospec=True, side_effect=empty_toc
    ) as command:
        result = await backup_postgres({"settings": mock_settings})
    assert result["ok"] is False and result["drill_eligible"] is False
    assert [call.args[0] for call in command.await_args_list] == ["pg_dump", "pg_restore"]
