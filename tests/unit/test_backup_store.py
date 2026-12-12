from __future__ import annotations

import dataclasses
import hashlib
import os
from datetime import UTC, datetime
from pathlib import Path

import pytest

from scripts.release_lib.schema import PROFILE_DIGEST
from src.db.repositories.restore_inspection_sql import RELATIONS
from src.services.backup_store import BackupStore
from src.services.restore_contracts import CompletedArchive, ProducerIdentity, SnapshotIdentity
from src.services.restore_oracle import COPY_HEADER, CopyOracle, OracleBudget

NOW = datetime(2026, 12, 12, 12, tzinfo=UTC)
HASH = "sha256:" + "a" * 64


def archive(store: BackupStore) -> CompletedArchive:
    draft = store.begin(NOW)
    draft.partial.write_bytes(b"synthetic-private-dump")
    store.publish(draft)
    budget = OracleBudget()
    tables = []
    for relation in RELATIONS:
        value = CopyOracle("public." + relation[0], HASH, b"k" * 32, budget)
        value.feed(COPY_HEADER + b"\xff\xff")
        tables.append(value.finish())
    result = CompletedArchive(
        1,
        "completed_backup_v1",
        draft.id,
        draft.final.name,
        draft.final.stat().st_size,
        "sha256:" + hashlib.sha256(draft.final.read_bytes()).hexdigest(),
        HASH,
        NOW.isoformat(),
        NOW.isoformat(),
        NOW.isoformat(),
        ProducerIdentity("own", "b" * 40, HASH, "docker-containerd-platform-manifest-v1", HASH),
        SnapshotIdentity(
            "123456", "synthetic", 160016, "UTF8", "C", "C", "c", None, "20261211_freshness", 8192
        ),
        HASH,
        HASH,
        PROFILE_DIGEST,
        "pg16-rowjson-copy-v1",
        "1" * 32,
        tuple(tables),
        True,
    )
    store.complete(result, b"k" * 32)
    return result


def test_ordinary_0755_missing_metadata_keeps_one_legacy_new_collection(tmp_path: Path) -> None:
    root = tmp_path / "backups"
    root.mkdir(mode=0o755)
    root.chmod(0o755)
    store = BackupStore(root)
    for i in range(40):
        path = root / f"ww-20261212-{i:06d}.dump"
        path.write_bytes(b"legacy")
        path.chmod(0o644)
        os.utime(path, ns=(i, i))
    draft = store.begin(NOW)
    draft.partial.write_bytes(b"ordinary-new")
    store.publish(draft)
    assert not store.metadata.exists()
    assert store.rotate(36) == 0
    assert len(list(root.glob("*.dump"))) == 36
    assert draft.final.stat().st_mode & 0o777 == 0o600
    assert not (root / "ww-20261212-000004.dump").exists()
    assert (root / "ww-20261212-000005.dump").exists()


def test_private_enrichment_refusal_does_not_prevent_ordinary_publication(tmp_path: Path) -> None:
    store = BackupStore(tmp_path)
    store.metadata.mkdir(mode=0o755)
    store.metadata.chmod(0o755)
    with pytest.raises(ValueError, match="backup_directory"):
        store.private()
    draft = store.begin(NOW)
    draft.partial.write_bytes(b"ordinary")
    store.publish(draft)
    assert draft.final.read_bytes() == b"ordinary"
    assert store.metadata.stat().st_mode & 0o777 == 0o755  # No automatic repair.


def test_pinned_export_survives_normal_rotation_without_reopening(tmp_path: Path) -> None:
    store = BackupStore(tmp_path)
    first = archive(store)
    os.utime(tmp_path / first.name, ns=(1, 1))
    pinned = store.pin(NOW)
    try:
        newer = store.begin(NOW)
        newer.partial.write_bytes(b"newer ordinary")
        store.publish(newer)
        assert store.rotate(1) == 0
        assert not (tmp_path / first.name).exists()
        pinned.verify()
        assert pinned.archive.read() == b"synthetic-private-dump"
        assert pinned.key() == b"k" * 32
    finally:
        pinned.close()


def test_rotation_retains_unsafe_entries_but_not_unlimited_bad_companions(tmp_path: Path) -> None:
    store = BackupStore(tmp_path)
    old = archive(store)
    metadata = store.metadata / (old.id + ".json")
    metadata.write_text('{"wrong":"schema"}')
    newer = store.begin(NOW)
    newer.partial.write_bytes(b"new")
    store.publish(newer)
    os.utime(tmp_path / old.name, ns=(1, 1))
    foreign = tmp_path / "outside"
    foreign.write_bytes(b"never delete")
    link = tmp_path / "ww-20261211-000000.dump"
    link.symlink_to(foreign)
    assert store.rotate(1) == 2
    assert metadata.exists() and link.is_symlink() and foreign.read_bytes() == b"never delete"
    assert not (tmp_path / old.name).exists()
    assert newer.final.exists()


def test_partial_substitution_never_publishes_or_overwrites(tmp_path: Path) -> None:
    store = BackupStore(tmp_path)
    draft = store.begin(NOW)
    draft.partial.unlink()
    outside = tmp_path / "outside"
    outside.write_bytes(b"preserved")
    draft.partial.symlink_to(outside)
    with pytest.raises(ValueError, match="backup_file"):
        store.publish(draft)
    assert not draft.final.exists() and outside.read_bytes() == b"preserved"


def test_completed_record_roundtrip_and_pinned_mutation_rejected(tmp_path: Path) -> None:
    store = BackupStore(tmp_path)
    value = archive(store)
    assert CompletedArchive.read(value.data()) == value
    pinned = store.pin(NOW)
    try:
        (tmp_path / value.name).write_bytes(b"rewritten-same-inode")
        with pytest.raises(ValueError, match="archive_changed"):
            pinned.verify()
    finally:
        pinned.close()


def test_wrong_047_048_signature_is_not_an_eligible_completed_record(tmp_path):
    value = archive(BackupStore(tmp_path))
    value.validate()
    with pytest.raises(ValueError, match="operational_profile"):
        dataclasses.replace(value, operational="sha256:" + "0" * 64).validate()


def test_pinned_hash_guard_rejects_wrong_digest_without_inode_size_or_time_change(tmp_path):
    store = BackupStore(tmp_path)
    archive(store)
    pinned = store.pin(NOW)
    try:
        original = pinned.manifest
        before = os.fstat(pinned.archive.fileno())
        pinned.manifest = dataclasses.replace(original, sha256="sha256:" + "0" * 64)
        with pytest.raises(ValueError, match="archive_changed"):
            pinned.verify()
        after = os.fstat(pinned.archive.fileno())
        assert (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns) == (
            before.st_dev,
            before.st_ino,
            before.st_size,
            before.st_mtime_ns,
        )
        pinned.manifest = original
        pinned.verify()
    finally:
        pinned.close()


def test_unknown_orphan_blocks_new_enrichment_without_blocking_ordinary_keep(tmp_path):
    store = BackupStore(tmp_path)
    completed = archive(store)
    orphan = store.metadata / ("f" * 32 + ".key")
    orphan.write_bytes(b"orphan secret fixture, not a key")
    orphan.chmod(0o600)
    with pytest.raises(ValueError, match="backup_metadata_incomplete"):
        store.private()
    # Existing independently complete snapshot remains exportable, no promotion
    # or destructive age/prefix cleanup of unknown companion data.
    pinned = store.pin(NOW)
    pinned.close()
    old = store.root / completed.name
    os.utime(old, ns=(1, 1))
    draft = store.begin(NOW)
    draft.partial.write_bytes(b"ordinary readable fixture")
    store.publish(draft)
    os.utime(draft.final, ns=(2, 2))
    store.rotate(1)
    assert list(store.root.glob("*.dump")) == [draft.final]
    assert orphan.exists() and orphan.read_bytes() == b"orphan secret fixture, not a key"
