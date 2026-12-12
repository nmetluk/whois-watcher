"""One drill image readback: recorded async CLI + bounded pipe + joined parser.

No second disk archive or unrecorded metadata subprocess. The accepted graph
reader is reused; cancellation owns both the real CLI and parsing thread.
"""

from __future__ import annotations

import asyncio
import json
import os
import threading
import time
from collections.abc import Awaitable, Callable
from typing import BinaryIO, Protocol, cast

from scripts.release_lib.bundle import OCI
from scripts.release_lib.contracts import canonical, digest, require, unique
from scripts.release_lib.drill_image import PG_CONFIG, PG_ID, metadata, validate_inspected
from scripts.release_lib.drill_transfer import FdReader
from scripts.release_lib.runtime import engine_metadata, readback
from src.services.restore_io import owned_task


class Owner(Protocol):
    def remaining(self, ceiling: float, deadline: float | None = None) -> float: ...

    async def command(
        self,
        args: list[str],
        stage: str,
        timeout: float,
        *,
        input_bytes: bytes | None = None,
        cap: int = 65536,
        sink: Callable[[bytes], Awaitable[None]] | None = None,
    ) -> bytes: ...


class _ReadbackFd(FdReader):
    def read(self, size: int) -> bytes:
        require(size >= 0, "readback_unbounded_read")
        return super().read(min(size, 65536))


async def attest(owner: Owner) -> dict[str, object]:
    image = metadata()
    version = json.loads(
        await owner.command(["version", "--format", "{{json .Server}}"], "image_version", 30),
        object_pairs_hook=unique,
    )
    info = json.loads(
        await owner.command(
            [
                "info",
                "--format",
                '{"DriverStatus":{{json .DriverStatus}},"SecurityOptions":{{json .SecurityOptions}}}',
            ],
            "image_store",
            30,
        ),
        object_pairs_hook=unique,
    )
    engine = engine_metadata(version, info)
    require(engine.os == "linux" and engine.architecture == "amd64", "pg_native_platform")
    observed = json.loads(
        await owner.command(["image", "inspect", PG_ID], "image_inspect", 30),
        object_pairs_hook=unique,
    )
    validate_inspected(observed, image)
    proof = await _graph(owner, image)
    owner.remaining(120)  # Reject a late result under the same caller-owned phase.
    return {
        "runtimeId": PG_ID,
        "config": PG_CONFIG,
        "engine": engine.data(),
        "graph": digest(canonical(list(proof))),
        "readbackBytes": proof[1],
    }


async def _graph(owner: Owner, image: OCI) -> tuple[str, int, str, str]:
    cap = sum(blob.size for blob in image.blobs) + 16 * 1024**2
    remaining = owner.remaining(120)
    deadline = time.monotonic() + remaining
    read_fd, write_fd = os.pipe()
    try:
        os.set_blocking(write_fd, False)
    except BaseException:
        os.close(read_fd)
        os.close(write_fd)
        raise
    stop = threading.Event()
    loop = asyncio.get_running_loop()

    async def output(chunk: bytes) -> None:
        offset = 0
        while offset < len(chunk):
            try:
                count = os.write(write_fd, chunk[offset:])
                require(count > 0, "image_pipe_closed")
                offset += count
            except BlockingIOError:
                ready: asyncio.Future[None] = loop.create_future()

                def writable(future: asyncio.Future[None] = ready) -> None:
                    if not future.done():
                        future.set_result(None)

                loop.add_writer(write_fd, writable)
                try:
                    await ready
                finally:
                    loop.remove_writer(write_fd)

    def parse() -> tuple[str, int, str, str]:
        reader = _ReadbackFd(read_fd, deadline, stop)
        return readback(cast(BinaryIO, reader), image, cap=cap)

    parser = asyncio.create_task(asyncio.to_thread(parse))
    child = asyncio.create_task(
        owner.command(
            ["image", "save", "--platform", "linux/amd64", PG_ID],
            "image_readback",
            remaining,
            cap=cap,
            sink=output,
        )
    )
    try:
        done, _ = await asyncio.wait((parser, child), return_when=asyncio.FIRST_COMPLETED)
        if parser in done:
            # Early parse failure must stop/join the CLI, not leave it blocked
            # behind a consumer which no longer drains the pipe.
            parser.result()
        await child
        os.close(write_fd)
        write_fd = -1
        proof = await asyncio.shield(parser)
        require(time.monotonic() < deadline, "image_readback_deadline")
        return proof
    finally:

        async def close() -> None:
            stop.set()
            if not child.done():
                child.cancel()
            # Cancelled await is not actual thread/process completion. The
            # writer and parser both finish before any fd can be closed/reused.
            await asyncio.gather(child, parser, return_exceptions=True)

        await owned_task(asyncio.create_task(close()))
        if write_fd >= 0:
            os.close(write_fd)
        os.close(read_fd)
