"""Fixed stdlib source authorization child; no URL/repository/command parameter."""

from __future__ import annotations

import sys

from scripts.release_lib.contracts import source_sha
from scripts.release_lib.gates import SourceGate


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
