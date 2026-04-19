"""XDG-compliant on-disk backup store for .DS_Store files."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

__all__ = [
    "BackupEntry",
    "BackupStore",
    "BackupStoreError",
]


class BackupStoreError(Exception):
    """Raised when a backup operation cannot be completed."""


@dataclass(frozen=True)
class BackupEntry:
    """A single backup snapshot."""

    path: Path
    timestamp: datetime
    size: int


def _state_dir() -> Path:
    """Return XDG_STATE_HOME or ~/.local/state."""
    xdg = os.environ.get("XDG_STATE_HOME", "")
    if xdg:
        return Path(xdg)
    return Path.home() / ".local" / "state"


def _hash_path(abs_target_path: Path) -> str:
    """Return a SHA-256 hex digest (first 40 chars) of the absolute path string."""
    return hashlib.sha256(str(abs_target_path).encode()).hexdigest()[:40]


def _iso_timestamp() -> str:
    """Return an ISO 8601 timestamp suitable for use as a directory name."""
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")


class BackupStore:
    """Manages timestamped .DS_Store backups under an XDG state directory."""

    def __init__(self, root: Path | None = None) -> None:
        if root is None:
            root = _state_dir() / "finderconf" / "backups"
        self._root = root

    @property
    def root(self) -> Path:
        """Return the backup root directory."""
        return self._root

    def _target_root(self, target_dir: Path) -> Path:
        """Return the per-target backup root (hash-keyed)."""
        abs_path = target_dir.resolve()
        return self._root / _hash_path(abs_path)

    def backup(self, target_dir: Path) -> Path | None:
        """Back up target_dir/.DS_Store if it exists.

        Returns the backup file path, or None if no .DS_Store was found.
        Writes are atomic: tmp file then rename.
        """
        ds_store = target_dir / ".DS_Store"
        if not ds_store.exists():
            return None

        target_root = self._target_root(target_dir)
        ts_dir = target_root / _iso_timestamp()
        ts_dir.mkdir(parents=True, exist_ok=True)

        dest = ts_dir / "DS_Store"
        tmp = ts_dir / f"DS_Store.tmp.{os.getpid()}"

        try:
            shutil.copy2(ds_store, tmp)
            os.replace(tmp, dest)
        except Exception:
            tmp.unlink(missing_ok=True)
            raise

        # Write sidecar meta.json
        stat = ds_store.stat()
        meta = {
            "target_path": str(target_dir.resolve()),
            "original_size": stat.st_size,
            "original_mtime": datetime.fromtimestamp(stat.st_mtime, tz=UTC).isoformat(),
        }
        meta_path = ts_dir / "meta.json"
        meta_tmp = ts_dir / f"meta.json.tmp.{os.getpid()}"
        try:
            meta_tmp.write_text(json.dumps(meta, indent=2), encoding="utf-8")
            os.replace(meta_tmp, meta_path)
        except Exception:
            meta_tmp.unlink(missing_ok=True)
            raise

        return dest

    def list_backups(self, target_dir: Path) -> list[BackupEntry]:
        """Return sorted (newest first) list of BackupEntry for target_dir."""
        target_root = self._target_root(target_dir)
        if not target_root.exists():
            return []

        entries: list[BackupEntry] = []
        for ts_dir in target_root.iterdir():
            ds_path = ts_dir / "DS_Store"
            if not ds_path.exists():
                continue
            try:
                ts = datetime.strptime(ts_dir.name, "%Y%m%dT%H%M%S%f").replace(tzinfo=UTC)
            except ValueError:
                continue
            entries.append(BackupEntry(path=ds_path, timestamp=ts, size=ds_path.stat().st_size))

        entries.sort(key=lambda e: e.timestamp, reverse=True)
        return entries

    def latest(self, target_dir: Path) -> BackupEntry | None:
        """Return the newest backup entry, or None if no backups exist."""
        entries = self.list_backups(target_dir)
        return entries[0] if entries else None

    def restore(self, target_dir: Path, entry: BackupEntry | None = None) -> Path:
        """Restore a backup to target_dir/.DS_Store.

        Uses the given entry or the latest if None. Raises BackupStoreError if
        no entries exist. Write is atomic.
        """
        if entry is None:
            entry = self.latest(target_dir)
        if entry is None:
            raise BackupStoreError(f"No backups found for {target_dir!r}")

        dest = target_dir / ".DS_Store"
        tmp = target_dir / f".DS_Store.tmp.{os.getpid()}"
        try:
            shutil.copy2(entry.path, tmp)
            os.replace(tmp, dest)
        except Exception:
            tmp.unlink(missing_ok=True)
            raise

        return dest

    def prune(self, target_dir: Path, keep: int = 20) -> int:
        """Remove all but the `keep` newest backups. Returns count removed."""
        entries = self.list_backups(target_dir)
        to_remove = entries[keep:]
        for entry in to_remove:
            ts_dir = entry.path.parent
            shutil.rmtree(ts_dir, ignore_errors=True)
        return len(to_remove)
