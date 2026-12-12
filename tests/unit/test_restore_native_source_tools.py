"""Actual file/stream adapter preserves the producer's snapshot and child gate."""

import time
from unittest.mock import patch

import pytest

from scripts.release_lib.drill_fixture import SourceFixture
from scripts.release_lib.drill_postgres import PG_ID, SOCKET, Resource
from src.services import backup_producer
from tests.restore import native_backup


@pytest.mark.parametrize("streamed", [False, True])
async def test_dump_snapshot_original_marker_and_bounded_stream_are_not_replaced(
    tmp_path, streamed
):
    source = SourceFixture(tmp_path / "source", "1" * 32, time.monotonic() + 60)
    source.port = 12345
    source.resource = Resource(
        1,
        source.run,
        "a" * 32,
        "ww-restore-" + source.run + "-" + "a" * 32,
        "sha256:" + "a" * 64,
        PG_ID,
        "sha256:" + "a" * 64,
        "b" * 64,
        "STARTED",
    )
    partial = tmp_path / "one.partial"
    partial.write_bytes(b"")
    partial.chmod(0o600)
    events, received, toc_chunks, toc_received = [], [], [], []
    dump_marker, toc_marker = tmp_path / "dump.json", tmp_path / "toc.json"

    async def committed():
        events.append("concurrent_commit")

    async def child(program, args, **kwargs):
        assert program == "docker" and kwargs["env"] == source.env
        assert args[:3] == ["exec", "--user=999:999", "--env=PGPASSFILE=" + SOCKET + "/pgpass"]
        assert args[3:6] == ["--env=LANG=C", "--env=LC_ALL=C", "--env=TZ=UTC"]
        if "pg_dump" in args:
            assert events == ["concurrent_commit"]
            assert args[-1] == "--snapshot=00000003-00000001-1"
            assert "--host=" + SOCKET in args
            assert str(partial) not in args and "-f" not in args
            assert kwargs["marker"] == dump_marker and kwargs["operation"] == "dump"
            assert kwargs["deadline"] == 1234
            for block in (b"PGDMP", b"synthetic", b"archive"):
                await kwargs["stdout_sink"](block)
            events.append("one_dump")
            return b""
        assert args[-2:] == ["pg_restore", "--list"] and "--interactive" in args
        assert kwargs["marker"] == toc_marker and kwargs["operation"] == "toc"
        received.extend([block async for block in kwargs["input_stream"]])
        if kwargs.get("stdout_sink") is not None:
            await kwargs["stdout_sink"](b"actual toc boundary")
            return b""
        return b"actual toc boundary"

    async def consume_toc(chunk):
        toc_received.append(chunk)

    common = {"env": source.env, "deadline": 1234}
    with (
        patch.object(source, "inspect", autospec=True, return_value={"State": {"Running": True}}),
        patch.object(native_backup, "execute", autospec=True, side_effect=child) as command,
        native_backup.source_tools(source, before_dump=committed, toc_chunks=toc_chunks) as dumps,
    ):
        await backup_producer.execute(
            "pg_dump",
            [
                "-h",
                "127.0.0.1",
                "-p",
                "12345",
                "-U",
                source.user,
                "-d",
                source.database,
                "-Fc",
                "-f",
                str(partial),
                "--snapshot=00000003-00000001-1",
            ],
            marker=dump_marker,
            operation="dump",
            **common,
        )
        toc_args = {"stdout_sink": consume_toc, "stdout_cap": None} if streamed else {}
        assert await backup_producer.execute(
            "pg_restore",
            ["--list", str(partial)],
            marker=toc_marker,
            operation="toc",
            **toc_args,
            **common,
        ) == (b"" if streamed else b"actual toc boundary")
        assert dumps == [partial]
    assert events == ["concurrent_commit", "one_dump"]
    assert partial.read_bytes() == b"".join(received) == b"PGDMPsyntheticarchive"
    assert command.await_count == 2
    assert sum(toc_chunks) == len(b"actual toc boundary")
    assert toc_received == ([b"actual toc boundary"] if streamed else [])
