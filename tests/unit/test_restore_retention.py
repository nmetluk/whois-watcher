"""Exact terminal metadata intent survives partial cleanup; no live effects."""

from pathlib import Path
from unittest.mock import patch

import pytest

from scripts.release_lib.contracts import canonical, digest
from scripts.release_lib.state import Child, atomic
from tests.unit import test_restore_state as state_tests

store = state_tests.store


def terminal(store, tmp_path):
    value = state_tests.admit(store, tmp_path)
    root = store.path(value.run)
    children = root / "children"
    children.mkdir(mode=0o700)
    values = [
        Child("auth_" + letter * 32, 333, "synthetic-other-boot:1", None, 0)
        for letter in ("a", "b")
    ]
    for child in values:
        atomic(children / (child.operation + ".json"), child.data())
    value = store.advance(value, "CLEANING", error="admission_unavailable")
    value = store.finish(
        value,
        None,
        digest(canonical([child.data() for child in values])),
        "FAILED",
        "admission_unavailable",
    )
    return (
        value,
        children / (values[0].operation + ".json"),
        children / (values[1].operation + ".json"),
    )


def interrupt(store, value, second):
    unlink = Path.unlink

    def remove(path, *args, **kwargs):
        if path == second:
            raise OSError("controlled metadata unlink interruption")
        return unlink(path, *args, **kwargs)

    with patch.object(Path, "unlink", autospec=True, side_effect=remove), pytest.raises(OSError):
        store.compact(value)


def test_exact_metadata_cleanup_restarts_after_partial_unlink_without_replaying_work(
    store, tmp_path
):
    with store.exclusive():
        value, first, second = terminal(store, tmp_path)
        interrupt(store, value, second)
        assert not first.exists() and second.exists()
        assert (store.path(value.run) / "retention.json").exists()
        store.compact(value)
        assert {p.name for p in store.path(value.run).iterdir()} == {"journal.json", "receipt.json"}
        store.compact(value)
        assert store.receipt(value.run).state == "FAILED" and store.latest() is None


def test_replaced_same_content_inode_is_retained_and_never_guessed_as_own(store, tmp_path):
    with store.exclusive():
        value, _, second = terminal(store, tmp_path)
        interrupt(store, value, second)
        raw = second.read_bytes()
        replacement = second.parent / "replacement"
        replacement.write_bytes(raw)
        replacement.chmod(0o600)
        replacement.replace(second)
        before = second.stat().st_ino
        with pytest.raises(ValueError, match="retention_replacement"):
            store.compact(value)
        assert second.exists() and second.stat().st_ino == before and second.read_bytes() == raw
        assert (store.path(value.run) / "retention.json").exists()
