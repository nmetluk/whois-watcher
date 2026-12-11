"""CI-only exact ancestry/start/pidfd tracking; never a shipping agent helper."""

from __future__ import annotations

import os
import select
import signal
import time
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Owned:
    pid: int
    start: str
    fd: int


def identity(pid: int) -> tuple[int, str] | None:
    try:
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        return int(fields[1]), fields[19]
    except FileNotFoundError:
        return None


def descendants(parent: int) -> list[Owned]:
    root = identity(parent)
    if root is None:
        return []
    result: list[Owned] = []
    pending = [(parent, root[1])]
    seen = {parent}
    try:
        while pending:
            pid, start = pending.pop()
            before = identity(pid)
            if before is None or before[1] != start:
                continue
            children = set()
            try:
                threads = list(Path(f"/proc/{pid}/task").iterdir())
            except FileNotFoundError:
                continue
            if len(threads) > 256:
                raise ValueError("owned_thread_cap")
            for thread in threads:
                try:
                    children.update((thread / "children").read_text().split())
                except FileNotFoundError:
                    continue
            for child in children:
                child_pid = int(child)
                if child_pid in seen:
                    continue
                if len(seen) >= 256:
                    raise ValueError("owned_descendant_cap")
                seen.add(child_pid)
                current = identity(child_pid)
                if current is None or current[0] != pid:
                    continue
                try:
                    fd = os.pidfd_open(child_pid)
                except ProcessLookupError:
                    continue
                # pidfd binds this process; repeat ancestry/start checks after opening it.
                if identity(child_pid) != current or identity(pid) != before:
                    os.close(fd)
                    continue
                result.append(Owned(child_pid, current[1], fd))
                pending.append((child_pid, current[1]))
        return result
    except BaseException:
        close(result)
        raise


def alive(values: list[Owned]) -> list[Owned]:
    return [value for value in values if not select.select([value.fd], [], [], 0)[0]]


def stop(values: list[Owned]) -> None:
    # pidfds cannot target a reused host PID. Never signal an unrecorded process.
    for number, budget in ((signal.SIGTERM, 2), (signal.SIGKILL, 5)):
        remaining = alive(values)
        for value in remaining:
            with suppress(ProcessLookupError):
                signal.pidfd_send_signal(value.fd, number)
        until = time.monotonic() + budget
        while remaining and time.monotonic() < until:
            time.sleep(0.05)
            remaining = alive(remaining)
        if not remaining:
            return
    raise ValueError("owned_descendants_alive")


def close(values: list[Owned]) -> None:
    for value in values:
        os.close(value.fd)
