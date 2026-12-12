"""One-byte execution barrier shared by synchronous agent and async producer."""

from __future__ import annotations

import os


def permitted(fd: int) -> bool:
    try:
        return os.read(fd, 1) == b"1"
    finally:
        os.close(fd)
