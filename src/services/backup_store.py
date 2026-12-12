"""Ordinary backup compatibility and separate private enrichment admission.

Filesystem work runs through owned_thread at asynchronous runtime boundaries.
Only safe exact files in the one ordinary keep collection may be rotated.
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import BinaryIO

from scripts.release_lib.contracts import canonical, require, timestamp, unique
from src.services.restore_contracts import NAME, RUN, CompletedArchive


@dataclass(frozen=True)
class Draft:
    id: str
    partial: Path
    final: Path
    device: int
    inode: int


@dataclass
class PinnedArchive:
    manifest: CompletedArchive
    archive: BinaryIO
    manifest_file: BinaryIO
    key_file: BinaryIO
    stat: os.stat_result

    def close(self) -> None:
        for value in (self.archive, self.manifest_file, self.key_file):
            value.close()

    def key(self) -> bytes:
        self.key_file.seek(0)
        value = self.key_file.read(33)
        require(len(value) == 32, "archive_key")
        return value

    def verify(self) -> None:
        before = os.fstat(self.archive.fileno())
        require(
            (before.st_dev, before.st_ino, before.st_size)
            == (self.stat.st_dev, self.stat.st_ino, self.manifest.size)
            and before.st_mtime_ns == self.stat.st_mtime_ns,
            "archive_changed",
        )
        self.archive.seek(0)
        value = hashlib.sha256()
        while chunk := self.archive.read(65536):
            value.update(chunk)
        after = os.fstat(self.archive.fileno())
        require(
            before.st_mtime_ns == after.st_mtime_ns
            and before.st_size == after.st_size
            and after.st_nlink in (0, 1)
            and "sha256:" + value.hexdigest() == self.manifest.sha256,
            "archive_changed",
        )
        self.archive.seek(0)


class BackupStore:
    def __init__(self, root: Path) -> None:
        require(not root.is_symlink(), "backup_directory")
        root.mkdir(parents=True, mode=0o700, exist_ok=True)
        self.root = root
        self._directory(root, private=False)
        self.metadata = root / ".drill-metadata"

    @staticmethod
    def _directory(path: Path, *, private: bool) -> None:
        st = path.lstat()
        require(
            stat.S_ISDIR(st.st_mode)
            and st.st_uid == os.getuid()
            and st.st_mode & (0o077 if private else 0o022) == 0,
            "backup_directory",
        )

    @staticmethod
    def _file(path: Path, *, private: bool = False) -> os.stat_result:
        st = path.lstat()
        require(
            stat.S_ISREG(st.st_mode)
            and st.st_uid == os.getuid()
            and st.st_nlink == 1
            and st.st_mode & (0o077 if private else 0o022) == 0,
            "backup_file",
        )
        return st

    @contextmanager
    def guard(self, *, shared: bool = False) -> Iterator[None]:
        import fcntl

        self._directory(self.root, private=False)
        path = self.root / ".backup.guard"
        fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        try:

            def validate() -> None:
                named, opened = self._file(path, private=True), os.fstat(fd)
                require(
                    (named.st_dev, named.st_ino) == (opened.st_dev, opened.st_ino), "backup_guard"
                )

            validate()
            deadline = time.monotonic() + 5
            while True:
                try:
                    fcntl.flock(fd, (fcntl.LOCK_SH if shared else fcntl.LOCK_EX) | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    require(time.monotonic() < deadline, "backup_busy")
                    time.sleep(0.01)  # Filesystem thread only, never the runtime event loop.
            validate()
            yield
        finally:
            os.close(fd)  # Persistent inode, never unlink/recreate a held guard.

    def private(self) -> None:
        with self.guard():
            self._private_checked()

    def _private_checked(self) -> None:
        require(not self.metadata.is_symlink(), "backup_metadata")
        self.metadata.mkdir(mode=0o700, exist_ok=True)
        self._directory(self.metadata, private=True)
        # One unresolved companion/partial stops further enrichment, not ordinary
        # backup or rotation. Never grow an unbounded orphan-key collection or
        # guess ownership from a prefix/age after a crash.
        for path in self.metadata.iterdir():
            require(
                path.suffix in (".key", ".json") and bool(RUN.fullmatch(path.stem)),
                "backup_metadata_incomplete",
            )
            self._file(path, private=True)
            if path.suffix == ".key":
                require(
                    path.stat().st_size == 32 and (self.metadata / (path.stem + ".json")).is_file(),
                    "backup_metadata_incomplete",
                )
            else:
                value = self._manifest(path)
                require(value.id == path.stem, "backup_metadata_incomplete")
                key = self.metadata / (value.id + ".key")
                require(self._file(key, private=True).st_size == 32, "backup_metadata_incomplete")
                require(
                    self._file(self.root / value.name, private=True).st_size == value.size,
                    "backup_metadata_incomplete",
                )

    def begin(self, now: datetime) -> Draft:
        identifier = uuid.uuid4().hex
        final = self.root / (
            "ww-" + now.astimezone(UTC).strftime("%Y%m%d-%H%M%S") + "-" + identifier + ".dump"
        )
        partial = final.with_name("." + final.name + ".partial")
        fd = os.open(partial, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            st = os.fstat(fd)
            os.fsync(fd)
        finally:
            os.close(fd)
        return Draft(identifier, partial, final, st.st_dev, st.st_ino)

    def verify_draft(self, draft: Draft) -> os.stat_result:
        require(
            draft.partial.parent == self.root and draft.final.parent == self.root, "backup_draft"
        )
        st = self._file(draft.partial, private=True)
        require((st.st_dev, st.st_ino) == (draft.device, draft.inode), "backup_changed")
        return st

    def publish(self, draft: Draft) -> None:
        with self.guard():
            self.verify_draft(draft)
            fd = os.open(draft.partial, os.O_RDONLY | os.O_NOFOLLOW)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
            # Atomic no-overwrite final publication, under shared exporter guard.
            os.link(draft.partial, draft.final, follow_symlinks=False)
            draft.partial.unlink()
            self._sync(self.root)

    def discard(self, draft: Draft) -> None:
        """Only after the producer has confirmed every child actually exited."""
        with self.guard():
            self.verify_draft(draft)
            draft.partial.unlink()
            self._sync(self.root)

    @staticmethod
    def _sync(path: Path) -> None:
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def _write(self, path: Path, value: bytes) -> None:
        temp = path.with_name("." + path.name + "-" + uuid.uuid4().hex)
        fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            with os.fdopen(fd, "wb") as out:
                out.write(value)
                out.flush()
                os.fsync(out.fileno())
            require(not path.exists() and not path.is_symlink(), "backup_metadata_collision")
            os.link(temp, path, follow_symlinks=False)
            temp.unlink()
            self._sync(path.parent)
        finally:
            temp.unlink(missing_ok=True)

    def complete(self, value: CompletedArchive, key: bytes) -> None:
        value.validate()
        require(len(key) == 32, "archive_key")
        with self.guard():
            self._private_checked()
            archive = self.root / value.name
            require(self._file(archive, private=True).st_size == value.size, "archive_size")
            self._write(self.metadata / (value.id + ".key"), key)
            # Completion manifest LAST. A crash before it is never eligible.
            self._write(self.metadata / (value.id + ".json"), canonical(value.data()))

    def _manifest(self, path: Path) -> CompletedArchive:
        self._file(path, private=True)
        with path.open("rb") as source:
            raw = source.read(65537)
        require(len(raw) <= 65536, "archive_metadata_limit")
        return CompletedArchive.read(json.loads(raw, object_pairs_hook=unique))

    def rotate(self, keep: int) -> int:
        require(isinstance(keep, int) and not isinstance(keep, bool) and keep >= 1, "backup_keep")
        retained = 0
        with self.guard():
            candidates = []
            for path in self.root.iterdir():
                if not NAME.fullmatch(path.name):
                    continue
                try:
                    candidates.append((self._file(path), path))
                except (OSError, ValueError):
                    retained += 1
            candidates.sort(key=lambda pair: (-pair[0].st_mtime_ns, pair[1].name))
            for before, path in candidates[keep:]:
                try:
                    after = self._file(path)
                    require(
                        (before.st_dev, before.st_ino) == (after.st_dev, after.st_ino),
                        "backup_changed",
                    )
                    companions: tuple[Path, ...] = ()
                    identifier = path.stem.rsplit("-", 1)[-1]
                    manifest = self.metadata / (identifier + ".json")
                    if manifest.exists() or manifest.is_symlink():
                        try:
                            self._directory(self.metadata, private=True)
                            value = self._manifest(manifest)
                            require(
                                value.id == identifier and value.name == path.name,
                                "archive_binding",
                            )
                            key = self.metadata / (identifier + ".key")
                            self._file(key, private=True)
                            companions = manifest, key
                        except (OSError, ValueError):
                            retained += 1  # Retain bad companions, not an unlimited archive bucket.
                    final = self._file(path)
                    require(
                        (final.st_dev, final.st_ino) == (before.st_dev, before.st_ino),
                        "backup_changed",
                    )
                    path.unlink()
                    for companion in companions:
                        companion.unlink()
                except (OSError, ValueError):
                    # Preserve unsafe/ambiguous companions; ordinary rotation of
                    # other safe entries continues. Report a count, never payload.
                    retained += 1
            self._sync(self.root)
        return retained

    def pin(self, now: datetime, max_age: int = 93600, skew: int = 30) -> PinnedArchive:
        with self.guard(shared=True):
            self._directory(self.metadata, private=True)
            candidates = []
            for path in self.metadata.iterdir():
                if not path.name.endswith(".json"):
                    continue
                try:
                    value = self._manifest(path)
                    require(path.name == value.id + ".json", "archive_binding")
                    candidates.append((timestamp(value.completed_at), value.id, value, path))
                except (OSError, ValueError):
                    continue
            require(bool(candidates), "archive_unavailable")
            end, _, value, manifest_path = max(candidates, key=lambda row: (row[0], row[1]))
            require(
                now - timedelta(seconds=max_age) <= end <= now + timedelta(seconds=skew),
                "archive_stale",
            )
            path = self.root / value.name
            archive_stat = self._file(path, private=True)
            key_path = self.metadata / (value.id + ".key")
            self._file(key_path, private=True)
            files: list[BinaryIO] = []
            try:
                for item in (path, manifest_path, key_path):
                    expected = self._file(item, private=True)
                    fd = os.open(item, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
                    files.append(os.fdopen(fd, "rb"))
                    observed = os.fstat(fd)
                    require(
                        observed.st_nlink == 1
                        and observed.st_uid == os.getuid()
                        and observed.st_mode & 0o077 == 0
                        and (observed.st_dev, observed.st_ino)
                        == (expected.st_dev, expected.st_ino),
                        "archive_binding",
                    )
                pinned = PinnedArchive(value, files[0], files[1], files[2], archive_stat)
                pinned.key()
                pinned.verify()
                return pinned
            except BaseException:
                for source in files:
                    source.close()
                raise
