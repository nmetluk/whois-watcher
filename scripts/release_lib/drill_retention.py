"""Crash-resumable removal of terminal restore metadata, never live resources."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from scripts.release_lib.contracts import Record, canonical, digest, hash_value, require, unique
from scripts.release_lib.drill_postgres import Resource
from scripts.release_lib.drill_transfer import SourcePin
from scripts.release_lib.state import Child, atomic, process_identity
from src.services.restore_control import private_file

if TYPE_CHECKING:
    from scripts.release_lib.drill_state import DrillRun, DrillStore


@dataclass(frozen=True)
class MetadataFile(Record):
    path: str
    device: int
    inode: int
    sha256: str

    def validate(self) -> None:
        require(
            self.path in ("resource.json", "source-pin.json")
            or bool(re.fullmatch(r"children/[a-zA-Z0-9_]{1,128}\.json", self.path)),
            "retention_path",
        )
        require(self.device >= 0 and self.inode > 0, "retention_inode")
        hash_value(self.sha256)


@dataclass(frozen=True)
class RetentionIntent(Record):
    format: Literal[1]
    kind: Literal["restore_retention_v1"]
    run: str
    receipt: str
    files: tuple[MetadataFile, ...]

    def validate(self) -> None:
        require(bool(re.fullmatch(r"[0-9a-f]{32}", self.run)), "retention_run")
        hash_value(self.receipt)
        require(len(self.files) <= 256, "retention_limit")
        names = [entry.path for entry in self.files]
        require(len(set(names)) == len(names), "retention_duplicates")
        for entry in self.files:
            entry.validate()
        require(len(canonical(self.data())) <= 65536, "retention_limit")


def observed(path: Path, relative: str) -> MetadataFile:
    before = path.lstat()
    raw = private_file(path, 65536)
    after = path.lstat()
    require((before.st_dev, before.st_ino) == (after.st_dev, after.st_ino), "retention_changed")
    result = MetadataFile(relative, before.st_dev, before.st_ino, digest(raw))
    result.validate()
    return result


def compact(store: DrillStore, value: DrillRun) -> None:
    require(store.locked and store.read(value.run) == value, "retention_owner")
    require(value.state in ("VERIFIED", "FAILED", "CANCELLED", "RETIRED"), "retention_terminal")
    store.receipt(value.run)
    root = store.path(value.run)
    if {p.name for p in root.iterdir()} == {"journal.json", "receipt.json"}:
        return  # Already compact; a valid terminal receipt is retained.
    known = {
        "journal.json",
        "receipt.json",
        "resource.json",
        "source-pin.json",
        "children",
        "retention.json",
    }
    require({p.name for p in root.iterdir()} <= known, "retention_unknown")
    path = root / "retention.json"
    if path.exists() or path.is_symlink():
        intent = RetentionIntent.read(
            json.loads(private_file(path, 65536), object_pairs_hook=unique)
        )
        require(intent.run == value.run and intent.receipt == value.receipt, "retention_binding")
    else:
        files, children = [], []
        folder = root / "children"
        if folder.exists() or folder.is_symlink():
            info = folder.lstat()
            require(
                folder.is_dir()
                and not folder.is_symlink()
                and info.st_uid == os.getuid()
                and info.st_mode & 0o077 == 0,
                "retention_children",
            )
            for child_path in sorted(folder.iterdir()):
                child = Child.read(
                    json.loads(private_file(child_path, 65536), object_pairs_hook=unique)
                )
                require(
                    child_path.name == child.operation + ".json"
                    and (child.rc is not None or value.state == "RETIRED")
                    and process_identity(child.pid) != child.start,
                    "retention_child_unknown",
                )
                children.append(child.data())
                files.append(observed(child_path, "children/" + child_path.name))
        require(digest(canonical(children)) == value.termination, "retention_termination")
        resource_path = root / "resource.json"
        if resource_path.exists() or resource_path.is_symlink():
            resource = Resource.read(
                json.loads(private_file(resource_path, 65536), object_pairs_hook=unique)
            )
            require(
                resource == value.resource and resource.state == "REMOVED", "retention_resource"
            )
            files.append(observed(resource_path, "resource.json"))
        else:
            require(value.resource is None, "retention_resource_missing")
        pin_path = root / "source-pin.json"
        if pin_path.exists() or pin_path.is_symlink():
            pin = SourcePin.read(
                json.loads(private_file(pin_path, 65536), object_pairs_hook=unique)
            )
            require(
                pin.archive_sha256 == value.archive.sha256
                and pin.archive_size == value.archive.size,
                "retention_source_pin",
            )
            files.append(observed(pin_path, "source-pin.json"))
        intent = RetentionIntent(1, "restore_retention_v1", value.run, value.receipt, tuple(files))
        intent.validate()
        atomic(path, intent.data())  # Persist exact metadata intent BEFORE unlink.
    listed = {entry.path for entry in intent.files}
    folder = root / "children"
    if folder.exists() or folder.is_symlink():
        info = folder.lstat()
        require(
            folder.is_dir()
            and not folder.is_symlink()
            and info.st_uid == os.getuid()
            and info.st_mode & 0o077 == 0,
            "retention_children",
        )
        require(
            {"children/" + p.name for p in folder.iterdir()} <= listed, "retention_unknown_child"
        )
    for name in ("resource.json", "source-pin.json"):
        item = root / name
        require(not (item.exists() or item.is_symlink()) or name in listed, "retention_unlisted")
    for entry in intent.files:
        item = root / entry.path
        if item.exists() or item.is_symlink():
            require(observed(item, entry.path) == entry, "retention_replacement")
            item.unlink()
    if folder.exists():
        folder.rmdir()  # No recursive deletion, discovery, Docker or PID kill.
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
        private_file(path, 65536)
        path.unlink()
        os.fsync(fd)
    finally:
        os.close(fd)
