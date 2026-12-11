"""Build away from served files, retain old assets, and atomically switch HTML.

Compatibility CLI delegates to scripts/release.py. The low-level functions are
retained for existing tests; standalone build/deploy is no longer an entry path.
"""

from __future__ import annotations

import hashlib
import logging
import os
import shutil
import subprocess
import tempfile
import time
from html.parser import HTMLParser
from pathlib import Path

MAX_BACKUP_AGE_SECONDS = 3600
logger = logging.getLogger(__name__)


class _AssetReferences(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.paths: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for key, value in attrs:
            if key in {"src", "href"} and value and value.startswith("/app/assets/"):
                self.paths.append(value.removeprefix("/app/"))


def activate_release(stage: Path, destination: Path) -> str:
    """Publish complete assets before HTML; keep previous content-hashed assets."""
    html = (stage / "index.html").read_bytes()
    refs = _AssetReferences()
    refs.feed(html.decode("utf-8"))
    if not refs.paths or not any(p.endswith(".js") for p in refs.paths):
        raise ValueError("Build has no JavaScript entry point")
    for path in refs.paths:
        asset = (stage / path).resolve()
        if not asset.is_relative_to(stage.resolve()) or not asset.is_file():
            raise ValueError("Build references a missing or invalid asset")

    destination.mkdir(parents=True, exist_ok=True)
    for source in (stage / "assets").rglob("*"):
        if source.is_symlink():
            raise ValueError("Build assets must not contain symlinks")
        if not source.is_file():
            continue
        target = destination / source.relative_to(stage)
        if target.exists():
            if target.read_bytes() != source.read_bytes():
                raise ValueError("An existing content-hashed asset has different content")
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        target.chmod(0o644)
    fd, temporary = tempfile.mkstemp(prefix=".index-", dir=destination)
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(html)
        os.chmod(temporary, 0o644)
        os.replace(temporary, destination / "index.html")
    finally:
        Path(temporary).unlink(missing_ok=True)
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
