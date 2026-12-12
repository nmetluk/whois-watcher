"""Internal async producer barrier entry; never a remote command endpoint."""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Resolve this installed agent copy without changing the caller cwd or environment.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.release_lib.child_gate import permitted


def main() -> int:
    if len(sys.argv) < 3 or sys.argv[2] not in (
        "pg_dump",
        "pg_restore",
        "/usr/bin/ssh",
        "docker",
        "source_authorization",
    ):
        return 2
    fd = int(sys.argv[1])
    if not permitted(fd):
        return 125
    if sys.argv[2] == "source_authorization":
        if len(sys.argv) != 4:
            return 2
        from scripts.release_lib.contracts import source_sha

        source_sha(sys.argv[3])
        args = [
            sys.executable,
            str(Path(__file__).resolve().with_name("drill_authorization.py")),
            sys.argv[3],
        ]
        os.execvpe(sys.executable, args, os.environ.copy())
    os.execvpe(sys.argv[2], sys.argv[2:], os.environ.copy())
    return 126


if __name__ == "__main__":
    raise SystemExit(main())
