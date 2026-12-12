"""Async producer/SSH subprocess with persisted pre-exec ownership and pidfd join.

Linux execution only; portable control codecs do not imply portable isolation.
No stdout/stderr/env/provider strings are included in raised stage codes.
"""

from __future__ import annotations

import asyncio
import dataclasses
import os
import select
import signal
import sys
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path
from typing import Literal, Protocol, cast

from scripts.release_lib.contracts import require
from scripts.release_lib.state import Child, atomic, process_identity
from src.services.restore_io import owned_task, owned_thread


class ChildOutcomeUnknownError(RuntimeError):
    pass


class ChildFailedError(ValueError):
    def __init__(self, rc: int) -> None:
        super().__init__("child_failed")
        self.rc = rc


class LinuxOS(Protocol):
    def pidfd_open(self, pid: int, flags: int = 0) -> int: ...


class LinuxSignal(Protocol):
    def pidfd_send_signal(
        self,
        pidfd: int,
        signalnum: int,
        siginfo: None = None,
        flags: int = 0,
    ) -> None: ...


def confirmed_exit(pid: int, start: str, observed: str | None, *, waited: bool = False) -> bool:
    """Unknown /proc reads are not death proof for a reviewed orphan.

    A persisted actual wait is sufficient unless contradicted by the SAME live
    identity. Otherwise require a different known identity, ESRCH, or a ready
    pidfd. Opening/polling this FD never signals a possibly reused PID.
    """
    if observed is not None:
        return observed != start
    if waited:
        return True
    if sys.platform != "linux" or not hasattr(os, "pidfd_open"):
        return False
    try:
        fd = cast(LinuxOS, os).pidfd_open(pid)
    except ProcessLookupError:
        return True
    except OSError:
        return False
    try:
        return bool(select.select([fd], [], [], 0)[0])
    except OSError:
        return False
    finally:
        os.close(fd)


def environment(password: str | None = None) -> dict[str, str]:
    value = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": "C", "TZ": "UTC"}
    if password is not None:
        value["PGPASSWORD"] = password
    if "RUNNER_TRACKING_ID" in os.environ:
        value["RUNNER_TRACKING_ID"] = os.environ["RUNNER_TRACKING_ID"]
    return value


def _record(path: Path, pid: int, operation: str) -> tuple[Child, int]:
    require(not path.exists() and not path.is_symlink(), "child_already_recorded")
    start = process_identity(pid)
    require(start is not None, "child_identity")
    assert start is not None
    fd = cast(LinuxOS, os).pidfd_open(pid)
    try:
        require(process_identity(pid) == start, "child_identity")
        value = Child(operation, pid, start, None, None)
        atomic(path, value.data())
        return value, fd
    except BaseException:
        os.close(fd)
        raise


async def execute(
    program: Literal["pg_dump", "pg_restore", "/usr/bin/ssh", "docker", "source_authorization"],
    args: list[str],
    *,
    marker: Path,
    operation: str,
    env: dict[str, str],
    deadline: float,
    stdout_cap: int | None = 262144,
    stderr_cap: int = 262144,
    input_stream: AsyncIterator[bytes] | None = None,
    stdout_sink: Callable[[bytes], Awaitable[None]] | None = None,
) -> bytes:
    require(
        sys.platform == "linux"
        and hasattr(os, "pidfd_open")
        and hasattr(signal, "pidfd_send_signal")
        and deadline > time.monotonic(),
        "child_admission",
    )
    require(
        program in ("pg_dump", "pg_restore", "/usr/bin/ssh", "docker", "source_authorization")
        and 0 < stderr_cap <= 262144
        and (
            (stdout_cap is None and stdout_sink is not None)
            or (isinstance(stdout_cap, int) and not isinstance(stdout_cap, bool) and stdout_cap > 0)
        )
        and len(args) <= 128
        and all(isinstance(a, str) and len(a) <= 4096 and "\0" not in a for a in args),
        "child_arguments",
    )
    read_fd, write_fd = os.pipe()
    process: asyncio.subprocess.Process | None = None
    owner: Child | None = None
    pidfd: int | None = None
    tasks: list[asyncio.Task[bytes] | asyncio.Task[None]] = []
    try:

        async def spawn() -> None:
            nonlocal process
            process = await asyncio.create_subprocess_exec(
                sys.executable,
                str(Path(__file__).resolve().parents[2] / "scripts/release_lib/drill_child.py"),
                str(read_fd),
                program,
                *args,
                pass_fds=(read_fd,),
                start_new_session=True,
                env=env,
                stdin=(
                    asyncio.subprocess.PIPE
                    if input_stream is not None
                    else asyncio.subprocess.DEVNULL
                ),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

        # A cancelled create_subprocess await is not proof no child was spawned.
        # Transfer its exact Process into this owner's scope BEFORE completion.
        await owned_task(asyncio.create_task(spawn()))
        assert process is not None
        os.close(read_fd)
        read_fd = -1

        def record() -> None:
            nonlocal owner, pidfd
            assert process is not None
            owner, pidfd = _record(marker, process.pid, operation)

        # Never lose a pidfd returned by a thread during cancellation.
        await owned_thread(record)
        if time.monotonic() >= deadline:
            raise TimeoutError("child_deadline")  # No permit after the shared phase expired.
        os.set_blocking(write_fd, False)
        require(os.write(write_fd, b"1") == 1, "child_barrier")
        os.close(write_fd)
        write_fd = -1

        async def read(stream: asyncio.StreamReader | None, cap: int | None, keep: bool) -> bytes:
            require(stream is not None, "child_pipe")
            assert stream is not None
            data, total = bytearray(), 0
            while chunk := await stream.read(65536):
                total += len(chunk)
                require(cap is None or total <= cap, "child_output_limit")
                if keep:
                    if stdout_sink is None:
                        data.extend(chunk)
                    else:
                        await stdout_sink(chunk)
            return bytes(data)

        async def write() -> None:
            if input_stream is None:
                return
            assert process is not None and process.stdin is not None
            async for chunk in input_stream:
                require(len(chunk) <= 65536, "child_input_chunk")
                process.stdin.write(chunk)
                await process.stdin.drain()
            process.stdin.close()
            await process.stdin.wait_closed()

        async with asyncio.timeout_at(deadline):
            output = asyncio.create_task(read(process.stdout, stdout_cap, True))
            error = asyncio.create_task(read(process.stderr, stderr_cap, False))
            writer = asyncio.create_task(write())
            tasks.extend((output, error, writer))
            # Keep all tasks strongly owned through cancellation and actual close.
            await asyncio.gather(output, error, writer)
            rc = await process.wait()
            assert owner is not None
            owner = dataclasses.replace(owner, rc=rc if rc >= 0 else 128 - rc)
            await owned_thread(atomic, marker, owner.data())
            if rc != 0:
                raise ChildFailedError(rc)
            return output.result()
    finally:
        original = sys.exception()
        if read_fd >= 0:
            os.close(read_fd)
        if write_fd >= 0:
            os.close(write_fd)  # No permit => a not-yet-exec'd child exits safely.

        async def cleanup() -> None:
            if process is not None and process.returncode is None:
                try:
                    if pidfd is not None:
                        cast(LinuxSignal, signal).pidfd_send_signal(pidfd, signal.SIGTERM)
                    else:
                        # Before the ownership record/permit, only the barrier
                        # interpreter exists; its exact asyncio child is retained.
                        process.terminate()
                    try:
                        await asyncio.wait_for(process.wait(), 10)
                    except TimeoutError:
                        if pidfd is not None:
                            cast(LinuxSignal, signal).pidfd_send_signal(pidfd, signal.SIGKILL)
                        else:
                            process.kill()
                        await asyncio.wait_for(process.wait(), 10)
                except ProcessLookupError:
                    await asyncio.wait_for(process.wait(), 10)
                except TimeoutError as exc:
                    raise ChildOutcomeUnknownError("child_outcome_unknown") from exc
            for task in tasks:
                if not task.done():
                    task.cancel()
            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)
            if (
                process is not None
                and owner is not None
                and owner.rc is None
                and process.returncode is not None
            ):
                rc = process.returncode
                await owned_thread(
                    atomic,
                    marker,
                    dataclasses.replace(owner, rc=rc if rc >= 0 else 128 - rc).data(),
                )

        closing = asyncio.create_task(cleanup())
        cancelled: asyncio.CancelledError | None = None
        while not closing.done():
            try:
                await asyncio.shield(closing)
            except asyncio.CancelledError as exc:
                cancelled = exc
                continue
            except Exception:
                break
        cleanup_error: BaseException | None = None
        try:
            closing.result()
        except BaseException as exc:
            cleanup_error = exc
        finally:
            if pidfd is not None:
                os.close(pidfd)
        if isinstance(original, asyncio.CancelledError):
            raise original
        if cancelled is not None:
            raise cancelled
        if cleanup_error is not None:
            raise cleanup_error
