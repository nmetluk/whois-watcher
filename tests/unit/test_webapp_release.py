"""Static deployment retains cached assets and never publishes incomplete HTML."""

import os
import time
from pathlib import Path

import pytest

from scripts.deploy_webapp import MAX_BACKUP_AGE_SECONDS, activate_release, verify_backup


def test_missing_or_empty_backup_is_rejected(tmp_path: Path) -> None:
    backup = tmp_path / "database.dump"
    with pytest.raises(ValueError, match="nonempty"):
        verify_backup(backup)
    backup.touch()
    with pytest.raises(ValueError, match="nonempty"):
        verify_backup(backup)


def test_stale_backup_is_rejected_before_docker_is_called(tmp_path: Path) -> None:
    backup = tmp_path / "database.dump"
    backup.write_bytes(b"not an actual dump")
    stale = time.time() - MAX_BACKUP_AGE_SECONDS - 60
    os.utime(backup, (stale, stale))
    with pytest.raises(ValueError, match="one hour"):
        verify_backup(backup)


def test_release_keeps_old_assets_and_switches_entrypoint(tmp_path: Path) -> None:
    live = tmp_path / "live"
    (live / "assets").mkdir(parents=True)
    (live / "assets/old.js").write_text("old bundle")
    (live / "index.html").write_text("old index")
    stage = tmp_path / "stage"
    (stage / "assets").mkdir(parents=True)
    (stage / "assets/new.js").write_text("new bundle")
    html = '<script type="module" src="/app/assets/new.js"></script>'
    (stage / "index.html").write_text(html)

    assert len(activate_release(stage, live)) == 12
    assert (live / "index.html").read_text() == html
    assert (live / "assets/new.js").read_text() == "new bundle"
    assert (live / "assets/old.js").read_text() == "old bundle"
    assert not list(live.glob(".index-*"))


def test_incomplete_release_leaves_live_html_untouched(tmp_path: Path) -> None:
    live = tmp_path / "live"
    live.mkdir()
    (live / "index.html").write_text("working index")
    stage = tmp_path / "stage"
    stage.mkdir()
    (stage / "index.html").write_text('<script src="/app/assets/missing.js"></script>')

    with pytest.raises(ValueError, match="missing"):
        activate_release(stage, live)
    assert (live / "index.html").read_text() == "working index"
    assert not (live / "assets").exists()


def test_release_never_overwrites_a_cached_asset(tmp_path: Path) -> None:
    stage, live = tmp_path / "stage", tmp_path / "live"
    for folder in [stage, live]:
        (folder / "assets").mkdir(parents=True)
    (live / "assets/bundle.js").write_text("cached content")
    (live / "index.html").write_text("working index")
    (stage / "assets/bundle.js").write_text("different content")
    (stage / "index.html").write_text('<script src="/app/assets/bundle.js"></script>')

    with pytest.raises(ValueError, match="different content"):
        activate_release(stage, live)
    assert (live / "index.html").read_text() == "working index"
    assert (live / "assets/bundle.js").read_text() == "cached content"


def test_published_static_is_readable_under_private_controller_umask(tmp_path: Path) -> None:
    stage, live = tmp_path / "stage", tmp_path / "live"
    (stage / "assets/nested").mkdir(parents=True)
    live.mkdir(mode=0o755)
    live.chmod(0o755)  # Existing public bind root, independent of the runner's umask.
    (stage / "assets/nested/new.js").write_text("new bundle")
    html = '<script src="/app/assets/nested/new.js"></script>'
    (stage / "index.html").write_text(html)
    previous = os.umask(0o077)
    try:
        activate_release(stage, live)
    finally:
        os.umask(previous)
    assert (live / "index.html").read_text() == html
    assert (live / "assets/nested/new.js").read_text() == "new bundle"
    for folder in (live, live / "assets", live / "assets/nested"):
        assert folder.stat().st_mode & 0o005 == 0o005
    for file in (live / "index.html", live / "assets/nested/new.js"):
        assert file.stat().st_mode & 0o004 == 0o004
