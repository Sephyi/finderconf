"""Tests for finderconf.storage.backup_store."""

from __future__ import annotations

import dataclasses
import time
from datetime import UTC, datetime
from pathlib import Path

import pytest

from finderconf.storage.backup_store import BackupEntry, BackupStore, BackupStoreError


def _make_ds_store(directory: Path, content: bytes = b"fake DS_Store data") -> Path:
    """Write a fake .DS_Store file and return its path."""
    p = directory / ".DS_Store"
    p.write_bytes(content)
    return p


# ---------------------------------------------------------------------------
# Full lifecycle
# ---------------------------------------------------------------------------


def test_backup_when_no_ds_store(tmp_path: Path) -> None:
    store = BackupStore(root=tmp_path / "backups")
    target = tmp_path / "target"
    target.mkdir()
    result = store.backup(target)
    assert result is None


def test_backup_creates_file(tmp_path: Path) -> None:
    store = BackupStore(root=tmp_path / "backups")
    target = tmp_path / "target"
    target.mkdir()
    _make_ds_store(target, b"DSDB content")

    backup_path = store.backup(target)
    assert backup_path is not None
    assert backup_path.exists()
    assert backup_path.read_bytes() == b"DSDB content"


def test_backup_creates_meta_json(tmp_path: Path) -> None:
    import json

    store = BackupStore(root=tmp_path / "backups")
    target = tmp_path / "target"
    target.mkdir()
    _make_ds_store(target, b"content")

    backup_path = store.backup(target)
    assert backup_path is not None
    meta_path = backup_path.parent / "meta.json"
    assert meta_path.exists()
    meta = json.loads(meta_path.read_text())
    assert meta["target_path"] == str(target.resolve())
    assert meta["original_size"] == len(b"content")
    assert "original_mtime" in meta


def test_list_backups_sorted_newest_first(tmp_path: Path) -> None:
    store = BackupStore(root=tmp_path / "backups")
    target = tmp_path / "target"
    target.mkdir()

    _make_ds_store(target, b"v1")
    store.backup(target)
    # Ensure distinct timestamps by modifying content
    time.sleep(0.01)
    _make_ds_store(target, b"v2")
    store.backup(target)

    entries = store.list_backups(target)
    assert len(entries) == 2
    assert entries[0].timestamp >= entries[1].timestamp


def test_list_backups_empty_when_none(tmp_path: Path) -> None:
    store = BackupStore(root=tmp_path / "backups")
    target = tmp_path / "target"
    target.mkdir()
    assert store.list_backups(target) == []


def test_latest_returns_newest(tmp_path: Path) -> None:
    store = BackupStore(root=tmp_path / "backups")
    target = tmp_path / "target"
    target.mkdir()

    _make_ds_store(target, b"first")
    store.backup(target)
    time.sleep(0.01)
    _make_ds_store(target, b"second")
    store.backup(target)

    latest = store.latest(target)
    assert latest is not None
    assert latest.path.read_bytes() == b"second"


def test_latest_none_when_no_backups(tmp_path: Path) -> None:
    store = BackupStore(root=tmp_path / "backups")
    target = tmp_path / "target"
    target.mkdir()
    assert store.latest(target) is None


def test_restore_latest(tmp_path: Path) -> None:
    store = BackupStore(root=tmp_path / "backups")
    target = tmp_path / "target"
    target.mkdir()

    _make_ds_store(target, b"original")
    store.backup(target)

    # Overwrite .DS_Store
    (target / ".DS_Store").write_bytes(b"modified")

    dest = store.restore(target)
    assert dest == target / ".DS_Store"
    assert dest.read_bytes() == b"original"


def test_restore_specific_entry(tmp_path: Path) -> None:
    store = BackupStore(root=tmp_path / "backups")
    target = tmp_path / "target"
    target.mkdir()

    _make_ds_store(target, b"first")
    store.backup(target)
    time.sleep(0.01)
    _make_ds_store(target, b"second")
    store.backup(target)

    entries = store.list_backups(target)
    older = entries[1]  # second-newest = "first"
    dest = store.restore(target, older)
    assert dest.read_bytes() == b"first"


def test_restore_raises_when_no_backups(tmp_path: Path) -> None:
    store = BackupStore(root=tmp_path / "backups")
    target = tmp_path / "target"
    target.mkdir()

    with pytest.raises(BackupStoreError):
        store.restore(target)


def test_prune_keeps_n_newest(tmp_path: Path) -> None:
    store = BackupStore(root=tmp_path / "backups")
    target = tmp_path / "target"
    target.mkdir()

    for i in range(5):
        _make_ds_store(target, f"v{i}".encode())
        store.backup(target)
        time.sleep(0.01)

    removed = store.prune(target, keep=3)
    assert removed == 2
    assert len(store.list_backups(target)) == 3


def test_prune_keep_more_than_exist(tmp_path: Path) -> None:
    store = BackupStore(root=tmp_path / "backups")
    target = tmp_path / "target"
    target.mkdir()

    _make_ds_store(target, b"only")
    store.backup(target)

    removed = store.prune(target, keep=20)
    assert removed == 0
    assert len(store.list_backups(target)) == 1


# ---------------------------------------------------------------------------
# Hashing determinism
# ---------------------------------------------------------------------------


def test_same_path_same_subdir(tmp_path: Path) -> None:
    store = BackupStore(root=tmp_path / "backups")
    target = tmp_path / "target"
    target.mkdir()

    _make_ds_store(target, b"a")
    p1 = store.backup(target)
    _make_ds_store(target, b"b")
    time.sleep(0.01)
    p2 = store.backup(target)

    assert p1 is not None
    assert p2 is not None
    # Both should share the same per-target hash directory
    assert p1.parent.parent == p2.parent.parent


def test_different_paths_different_subdirs(tmp_path: Path) -> None:
    store = BackupStore(root=tmp_path / "backups")
    target1 = tmp_path / "alpha"
    target2 = tmp_path / "beta"
    target1.mkdir()
    target2.mkdir()

    _make_ds_store(target1, b"a")
    _make_ds_store(target2, b"b")
    p1 = store.backup(target1)
    p2 = store.backup(target2)

    assert p1 is not None
    assert p2 is not None
    assert p1.parent.parent != p2.parent.parent


# ---------------------------------------------------------------------------
# Concurrent backup: tight timestamps → unique directories
# ---------------------------------------------------------------------------


def test_concurrent_backup_unique_dirs(tmp_path: Path) -> None:
    """Multiple backups even with near-identical timestamps must be unique."""
    store = BackupStore(root=tmp_path / "backups")
    target = tmp_path / "target"
    target.mkdir()

    paths = []
    for i in range(10):
        _make_ds_store(target, f"v{i}".encode())
        result = store.backup(target)
        assert result is not None
        paths.append(result.parent)

    # All parent directories (timestamp dirs) must be unique
    assert len(set(str(p) for p in paths)) == len(paths)


# ---------------------------------------------------------------------------
# BackupEntry dataclass
# ---------------------------------------------------------------------------


def test_backup_entry_frozen() -> None:
    entry = BackupEntry(path=Path("/tmp/test"), timestamp=datetime(2026, 1, 1, tzinfo=UTC), size=42)
    with pytest.raises((AttributeError, TypeError, dataclasses.FrozenInstanceError)):
        entry.size = 100  # type: ignore[misc]


def test_backup_entry_size_matches_file(tmp_path: Path) -> None:
    store = BackupStore(root=tmp_path / "backups")
    target = tmp_path / "target"
    target.mkdir()
    content = b"x" * 512
    _make_ds_store(target, content)
    store.backup(target)

    entry = store.latest(target)
    assert entry is not None
    assert entry.size == 512
