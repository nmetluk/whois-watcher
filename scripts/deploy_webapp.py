"""Build away from served files, retain old assets, and atomically switch HTML.

Compatibility CLI delegates to scripts/release.py. The low-level functions are
retained for existing tests; standalone build/deploy is no longer an entry path.
"""

from __future__ import annotations

import hashlib
import logging
import subprocess
import time
from pathlib import Path

MAX_BACKUP_AGE_SECONDS = 3600
logger = logging.getLogger(__name__)


def activate_release(stage: Path, destination: Path) -> str:
    """Legacy low-level helper; CLI activation still requires all paired gates."""
    from scripts.release_lib.assets import publish, validate
    from scripts.release_lib.bundle import tree
    from scripts.release_lib.contracts import ReleaseError

    files = tree(stage)
    html = validate(stage, files)
    destination.mkdir(parents=True, exist_ok=True)
    try:
        publish(stage, destination, files, activate=True)
    except ReleaseError as exc:
        if str(exc) == "static_collision":
            raise ValueError("An existing content-hashed asset has different content") from exc
        raise
    return hashlib.sha256(html).hexdigest()[:12]


def verify_backup(path: Path) -> None:
    if not path.is_file() or path.stat().st_size == 0:
        raise ValueError("A nonempty manual database backup is required")
    if time.time() - path.stat().st_mtime > MAX_BACKUP_AGE_SECONDS:
        raise ValueError("Manual backup must be less than one hour old")
    with path.open("rb") as source:
        subprocess.run(
            ["docker", "exec", "-i", "ww-postgres", "pg_restore", "--list"],
            stdin=source,
            stdout=subprocess.DEVNULL,
            check=True,
        )


def main() -> None:
    """Compatibility entry only: every activation uses paired release gates."""
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.release import main as release_main

    raise SystemExit(release_main(sys.argv[1:]))


if __name__ == "__main__":
    main()
