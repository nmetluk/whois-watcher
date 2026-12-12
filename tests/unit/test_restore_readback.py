"""Real pipe/graph parser ownership, with a typed controlled Docker boundary."""

from __future__ import annotations

import asyncio
import threading
from unittest.mock import create_autospec, patch

import pytest

from scripts.release_lib import drill_readback as image
from tests.release_helpers import bundle


@pytest.mark.parametrize("mode", ["normal", "truncated", "transport_error"])
async def test_pipe_readback_has_exact_eof_graph_and_child_error_controls(tmp_path, mode):
    artifact = bundle(tmp_path, compressed=True)
    data = (artifact.root / "backend.oci.tar").read_bytes()
    owner = create_autospec(image.Owner, instance=True)
    owner.remaining.return_value = 2
    completed = asyncio.Event()
    expected = ValueError("controlled_transport_failure")

    async def command(args, stage, timeout, *, cap, sink, **kwargs):
        assert args == ["image", "save", "--platform", "linux/amd64", image.PG_ID]
        assert stage == "image_readback" and timeout == 2
        try:
            stream = data[:100] if mode == "truncated" else data
            for offset in range(0, len(stream), 37):
                await sink(stream[offset : offset + 37])
            if mode == "transport_error":
                raise expected
            return b""
        finally:
            completed.set()

    owner.command.side_effect = command
    if mode == "normal":
        result = await image._graph(owner, artifact.oci)
        assert result[2:] == (artifact.oci.manifest, artifact.oci.config)
    else:
        with pytest.raises(ValueError) as error:
            await image._graph(owner, artifact.oci)
        if mode == "transport_error":
            assert error.value is expected
        else:
            assert str(error.value) == "archive_truncated"
    assert completed.is_set()
    owner.command.assert_awaited_once()


async def test_parser_failure_stops_and_actually_joins_stream_producer(tmp_path):
    artifact = bundle(tmp_path, compressed=True)
    owner = create_autospec(image.Owner, instance=True)
    owner.remaining.return_value = 2
    cancelled, joined, release = asyncio.Event(), asyncio.Event(), asyncio.Event()

    async def command(*args, sink, **kwargs):
        try:
            await sink(b"x" * 512)  # Invalid tar header, actual parser rejects it.
            await asyncio.Event().wait()
        finally:
            cancelled.set()
            await release.wait()
            joined.set()

    owner.command.side_effect = command
    task = asyncio.create_task(image._graph(owner, artifact.oci))
    await asyncio.wait_for(cancelled.wait(), 1)
    assert not task.done() and not joined.is_set()
    release.set()
    with pytest.raises(ValueError):
        await task
    assert joined.is_set()


async def test_cancellation_keeps_parser_and_owned_writer_until_both_finish(tmp_path):
    artifact = bundle(tmp_path, compressed=True)
    owner = create_autospec(image.Owner, instance=True)
    owner.remaining.return_value = 2
    started, release, joined = threading.Event(), threading.Event(), threading.Event()
    child_stopped = asyncio.Event()
    original = image.readback

    def parse(*args, **kwargs):
        started.set()
        assert release.wait(2)
        try:
            return original(*args, **kwargs)
        finally:
            joined.set()

    async def command(*args, **kwargs):
        try:
            await asyncio.Event().wait()
        finally:
            child_stopped.set()

    owner.command.side_effect = command
    with patch.object(image, "readback", autospec=True, side_effect=parse):
        task = asyncio.create_task(image._graph(owner, artifact.oci))
        for _ in range(500):
            if started.is_set():
                break
            await asyncio.sleep(0.001)
        assert started.is_set()
        task.cancel()
        await asyncio.wait_for(child_stopped.wait(), 1)
        task.cancel()
        await asyncio.sleep(0.01)
        assert not task.done() and not joined.is_set()
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert joined.is_set()
