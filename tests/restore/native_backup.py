"""CI transport adapter for actual pinned PG tools inside the owned SOURCE.

Only the process boundary is adapted: original producer snapshot/one-dump/
publication/marker/budget code runs unchanged. No shipping admission bypass.
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from scripts.release_lib.contracts import require
from scripts.release_lib.drill_postgres import SOCKET
from src.services import backup_producer
from src.services.restore_io import owned_thread
from src.services.restore_process import execute


@contextmanager
def source_tools(source, *, before_dump=None, require_snapshot=True, toc_chunks=None):
    original = backup_producer.execute
    dumps = []

    async def adapted(program, args, **kwargs):
        require(program in ("pg_dump", "pg_restore"), "fixture_tool")
        observed = await source.inspect()
        require(observed["State"]["Running"] and source.resource.cid, "fixture_source_stopped")
        prefix = [
            "exec",
            "--user=999:999",
            "--env=PGPASSFILE=" + SOCKET + "/pgpass",
            "--env=LANG=C",
            "--env=LC_ALL=C",
            "--env=TZ=UTC",
        ]
        if program == "pg_dump":
            # Keep the SAME exported snapshot option and original output file.
            require(
                args[:8]
                == [
                    "-h",
                    "127.0.0.1",
                    "-p",
                    str(source.port),
                    "-U",
                    source.user,
                    "-d",
                    source.database,
                ],
                "fixture_dump_arguments",
            )
            require(args[8:10] == ["-Fc", "-f"] and len(args) in (11, 12), "fixture_dump_arguments")
            path = Path(args[10])
            extras = args[11:]
            require(
                (require_snapshot and len(extras) == 1 and extras[0].startswith("--snapshot="))
                or (not require_snapshot and not extras),
                "fixture_real_snapshot",
            )
            dumps.append(path)
            if before_dump is not None:
                # The producer's RR snapshot is already exported and held.
                # A separate real transaction may commit before pg_dump reads.
                await before_dump()
            # This existing private partial is the producer's actual draft.
            fd = os.open(path, os.O_WRONLY | os.O_TRUNC | os.O_NOFOLLOW)
            try:

                async def sink(chunk):
                    def write():
                        offset = 0
                        while offset < len(chunk):
                            count = os.write(fd, chunk[offset:])
                            require(count > 0, "fixture_dump_write")
                            offset += count

                    await owned_thread(write)

                return await execute(
                    "docker",
                    [
                        *prefix,
                        source.resource.cid,
                        "pg_dump",
                        "--host=" + SOCKET,
                        "--username=" + source.user,
                        "--dbname=" + source.database,
                        "-Fc",
                        *extras,
                    ],
                    **{
                        **kwargs,
                        "env": source.env,
                        "stdout_cap": 64 * 1024**2,
                        "stdout_sink": sink,
                    },
                )
            finally:
                os.close(fd)
        require(args == ["--list", str(dumps[-1])], "fixture_toc_arguments")
        stream = await owned_thread(Path(args[1]).open, "rb")
        try:
            original_sink = kwargs.get("stdout_sink")
            if toc_chunks is not None and original_sink is not None:

                async def observe_toc(chunk):
                    toc_chunks.append(len(chunk))
                    await original_sink(chunk)

                kwargs["stdout_sink"] = observe_toc

            async def chunks():
                while chunk := await owned_thread(stream.read, 65536):
                    yield chunk

            result = await execute(
                "docker",
                [*prefix, "--interactive", source.resource.cid, "pg_restore", "--list"],
                **{**kwargs, "env": source.env, "input_stream": chunks()},
            )
            if toc_chunks is not None and original_sink is None:
                toc_chunks.append(len(result))
            return result
        finally:
            await owned_thread(stream.close)

    with patch.object(backup_producer, "execute", autospec=original, side_effect=adapted):
        yield dumps
