"""Profile → .DS_Store writer.

Provides atomic write and update operations for .DS_Store files.

update_dsstore v1 limitation: falls back to a full replace (write_dsstore)
rather than merging existing per-file records (e.g. Iloc icon positions).
A true merge would require reading existing entries and selectively
overwriting only the directory-scope records managed by finderconf while
preserving all other records. This is tracked for v1.1.
"""

from __future__ import annotations

import contextlib
import os
import stat
from pathlib import Path

from finderconf.core.profile import Profile
from finderconf.dsstore.template import write_profile_to_dsstore

__all__ = [
    "WriterError",
    "update_dsstore",
    "write_dsstore",
]


class WriterError(Exception):
    """Raised when a .DS_Store write operation fails."""


def write_dsstore(path: Path, profile: Profile) -> None:
    """Write *profile* to *path* atomically.

    Writes to a temp file in the same directory, then renames over *path*.
    Sets file mode 0644 after rename.  Raises WriterError on failure.
    """
    parent = path.parent
    if not parent.exists():
        raise WriterError(f"Parent directory does not exist: {parent}")

    tmp = parent / f".DS_Store.tmp.{os.getpid()}"
    try:
        try:
            write_profile_to_dsstore(tmp, profile)
        except Exception as exc:
            raise WriterError(f"Failed to write DS_Store to {tmp}: {exc}") from exc

        try:
            os.replace(tmp, path)
        except Exception as exc:
            raise WriterError(f"Failed to rename {tmp} → {path}: {exc}") from exc

        # Set permissions to 0644 after rename
        try:
            os.chmod(path, stat.S_IRUSR | stat.S_IWUSR | stat.S_IRGRP | stat.S_IROTH)
        except Exception as exc:
            raise WriterError(f"Failed to set permissions on {path}: {exc}") from exc

    except WriterError:
        raise
    except Exception as exc:
        raise WriterError(f"Unexpected error writing {path}: {exc}") from exc
    finally:
        # Clean up temp file if it still exists (e.g. rename failed)
        with contextlib.suppress(Exception):
            tmp.unlink(missing_ok=True)


def update_dsstore(path: Path, profile: Profile) -> None:
    """Update an existing .DS_Store at *path* with sections from *profile*.

    v1 implementation: falls back to write_dsstore (full replace). Existing
    per-file records such as Iloc (icon positions) are NOT preserved in v1.
    A true merge-while-preserving-unmanaged-records is planned for v1.1.
    """
    write_dsstore(path, profile)
