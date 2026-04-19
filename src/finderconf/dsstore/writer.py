"""Profile → .DS_Store writer.

Two levels of API:

- `write_dsstore(path, profile, filename=".")` writes a profile into the
  .DS_Store at *path* atomically. Only the managed-section records for
  *filename* are replaced; every other record (different filename, or
  non-managed codes like Iloc / moDD / vSrn that Finder also stores) is
  preserved. A fresh empty store is created if *path* does not exist.

- `write_view_for(directory, profile)` is the high-level helper that mirrors
  Finder's storage model: writes to `directory.parent/.DS_Store` keyed by
  `basename(directory)` when the parent is user-writable, and falls back to
  `directory/.DS_Store` keyed by "." otherwise. Returns the .DS_Store path
  that received the write.
"""

from __future__ import annotations

import contextlib
import os
import shutil
import stat
from pathlib import Path
from typing import Any  # ds_store boundary — library values are untyped

from ds_store import DSStore

from finderconf.core.profile import Profile
from finderconf.dsstore.constants import (
    BWSP,
    CLMV,
    FLWV,
    ICVP,
    LSVO,
    LSVP,
    LSVP_MODERN,
    VSTL,
)
from finderconf.dsstore.template import (
    build_profile_entries,
    create_empty_dsstore,
)

__all__ = [
    "WriterError",
    "update_dsstore",
    "write_dsstore",
    "write_view_for",
]


class WriterError(Exception):
    """Raised when a .DS_Store write operation fails."""


# Codes finderconf fully manages. Writing a profile replaces these (for the
# target filename) and leaves every other code untouched.
_MANAGED_CODES: frozenset[bytes] = frozenset(
    code.encode("latin-1") for code in (VSTL, ICVP, LSVP, LSVP_MODERN, LSVO, CLMV, FLWV, BWSP)
)


def write_dsstore(path: Path, profile: Profile, filename: str = ".") -> None:
    """Write *profile* into the .DS_Store at *path* under *filename*, atomically.

    If *path* exists, every record for a different (filename, code) pair is
    preserved and only the managed-section records for the given *filename*
    are replaced. If *path* does not exist, a fresh store is created.

    The write goes through a pid-scoped sibling temp file and finishes with
    ``os.replace``, so a crash mid-write never leaves a partial target.
    """
    parent = path.parent
    if not parent.exists():
        raise WriterError(f"Parent directory does not exist: {parent}")

    # Read preserved entries from an existing store, if any.
    preserved: list[Any] = []  # Any: DSStoreEntry from ds_store
    if path.exists():
        try:
            with DSStore.open(str(path), "r") as existing:
                for entry in existing:
                    if entry.filename == filename and entry.code in _MANAGED_CODES:
                        continue  # drop records we're about to overwrite
                    preserved.append(entry)
        except Exception as exc:
            raise WriterError(f"Failed to read existing .DS_Store at {path}: {exc}") from exc

    new_entries = build_profile_entries(profile, filename)

    tmp = parent / f".DS_Store.tmp.{os.getpid()}"
    try:
        try:
            all_entries = preserved + new_entries
            if all_entries:
                with DSStore.open(str(tmp), "w+", initial_entries=all_entries):
                    pass
            else:
                create_empty_dsstore(tmp)
        except Exception as exc:
            raise WriterError(f"Failed to build DS_Store at {tmp}: {exc}") from exc

        try:
            os.replace(tmp, path)
        except Exception as exc:
            raise WriterError(f"Failed to rename {tmp} → {path}: {exc}") from exc

        try:
            os.chmod(path, stat.S_IRUSR | stat.S_IWUSR | stat.S_IRGRP | stat.S_IROTH)
        except Exception as exc:
            raise WriterError(f"Failed to set permissions on {path}: {exc}") from exc

    except WriterError:
        raise
    except Exception as exc:
        raise WriterError(f"Unexpected error writing {path}: {exc}") from exc
    finally:
        with contextlib.suppress(Exception):
            tmp.unlink(missing_ok=True)


def write_view_for(directory: Path, profile: Profile) -> Path:
    """Write *profile* so Finder will apply it when *directory* is opened.

    Mirrors Finder's own storage model. Preferred target is
    ``directory.parent/.DS_Store`` with records keyed by ``basename(directory)``.
    If the parent is not user-writable, falls back to
    ``directory/.DS_Store`` with records keyed by ``"."``.

    Returns the .DS_Store path that received the write.
    """
    parent = directory.parent
    use_parent = _is_writable_dir(parent)

    if use_parent:
        dest_store = parent / ".DS_Store"
        filename = directory.name or "."
    else:
        if not directory.is_dir():
            raise WriterError(f"Target is not a directory: {directory}")
        dest_store = directory / ".DS_Store"
        filename = "."

    write_dsstore(dest_store, profile, filename=filename)
    return dest_store


def _is_writable_dir(path: Path) -> bool:
    """Best-effort check: *path* exists, is a directory, and is writable by us."""
    try:
        return path.is_dir() and os.access(path, os.W_OK)
    except OSError:
        return False


def update_dsstore(path: Path, profile: Profile) -> None:
    """Back-compat alias: merges *profile* into the existing store at *path*.

    Equivalent to ``write_dsstore(path, profile, filename=".")``. Unlike the
    previous implementation, this now preserves any records not owned by
    finderconf (e.g. Iloc per-file positions).
    """
    write_dsstore(path, profile, filename=".")


# Internal legacy alias for tests / callers that still import the old helper.
# Retained only so `shutil.copy` + atomicity tests keep working; new code
# should use `write_dsstore` or `write_view_for`.
_copy_helper = shutil.copy
