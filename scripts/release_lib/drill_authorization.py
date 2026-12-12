"""Fixed stdlib source authorization child; no URL/repository/command parameter."""

from __future__ import annotations

import sys
import time
import uuid
from pathlib import Path
from typing import TYPE_CHECKING

# Resolve this installed agent copy without changing the caller cwd or environment.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.release_lib.contracts import source_sha
from scripts.release_lib.gates import SourceGate
from src.services.restore_process import environment, execute

if TYPE_CHECKING:
    from scripts.release_lib.drill_postgres import OwnedPostgres


async def check_source(owner: OwnedPostgres, source: str) -> None:
    source_sha(source)
    operation = "source_authorization_" + uuid.uuid4().hex
    await execute(
        "source_authorization",
        [source],
        marker=owner.children / (operation + ".json"),
        operation=operation,
        env=environment(),
        deadline=time.monotonic() + owner.remaining(120),
        stdout_cap=65536,
        stderr_cap=owner.diagnostic_cap,
    )


def main() -> int:
    if len(sys.argv) != 2:
        return 2
    source_sha(sys.argv[1])
    SourceGate().shipping(sys.argv[1])
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        # Never pass HTTP bodies, headers or source diagnostics into RPC output.
        raise SystemExit(1) from None
