"""Bootstrap .DS_Store creation and profile-to-.DS_Store writing.

Uses the ds_store library to create fresh, minimal .DS_Store files and
populate them with profile sections.

Key library quirks handled here:
- vstl records use typecode b"type" (not b"blob"). The PlistCodec mapping
  interface does NOT handle this correctly for vstl. We use DSStoreEntry
  directly, reusing the same technique as scripts/generate_fixtures.py.
- icvp, lsvp/lsvP, and bwsp are auto-decoded by the library's PlistCodec when
  opened; the mapping interface accepts dicts for these. We always write the
  raw blob bytes to bypass PlistCodec re-encoding surprises.
- clmv and Flwv are NOT auto-decoded by PlistCodec; they must be written as
  raw bytes blobs.

Real Finder (macOS Sonoma+) stores view settings in the parent directory's
.DS_Store keyed by the child's basename, not in the child's own .DS_Store
under filename ".". All entry-construction helpers accept a filename so we
can target either.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any  # ds_store / plistlib boundary — values are untyped

from ds_store import DSStore
from ds_store.store import DSStoreEntry

from finderconf.core.profile import Profile
from finderconf.dsstore.codec import (
    encode_bwsp,
    encode_clmv,
    encode_flwv,
    encode_icvp,
    encode_lsvp_modern,
    encode_vstl,
)
from finderconf.dsstore.constants import (
    BWSP,
    CLMV,
    FLWV,
    ICVP,
    LSVP,
    VSTL,
)

__all__ = [
    "build_profile_entries",
    "create_empty_dsstore",
    "write_profile_to_dsstore",
]

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _vstl_entry(filename: str, code_bytes: bytes) -> DSStoreEntry:
    """Build a DSStoreEntry for the vstl record (typecode=b"type")."""
    return DSStoreEntry(filename, VSTL.encode("latin-1"), b"type", code_bytes)


def _blob_entry(filename: str, code: str, blob: bytes) -> DSStoreEntry:
    """Build a DSStoreEntry for a raw blob record under *filename*."""
    return DSStoreEntry(filename, code.encode("latin-1"), b"blob", blob)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def create_empty_dsstore(path: Path) -> None:
    """Create a minimal valid .DS_Store at *path*.

    Opens a new store in write mode and immediately flushes it. The resulting
    file has a valid B-tree header but no records.
    """
    with DSStore.open(str(path), "w+"):
        pass  # context-manager __exit__ calls flush() automatically


def build_profile_entries(profile: Profile, filename: str = ".") -> list[DSStoreEntry]:
    """Return a list of DSStoreEntry values representing *profile* under *filename*.

    Only non-None sections are emitted. The caller is responsible for placing
    these entries into a DS_Store (either a fresh one or merged alongside
    existing records for other filenames).
    """
    entries: list[Any] = []  # Any: DSStoreEntry from the ds_store library

    # vstl — view style (typecode=type, NOT blob)
    if profile.view is not None:
        entries.append(_vstl_entry(filename, encode_vstl(profile.view)))

    # icvp — icon view properties (binary plist blob)
    if profile.icon_view is not None:
        entries.append(_blob_entry(filename, ICVP, encode_icvp(profile.icon_view)))

    # lsvp — list view properties, dict-columns form (matches current Finder).
    if profile.list_view is not None:
        entries.append(_blob_entry(filename, LSVP, encode_lsvp_modern(profile.list_view)))

    # clmv — column view properties (binary plist blob, NOT auto-decoded)
    if profile.column_view is not None:
        entries.append(_blob_entry(filename, CLMV, encode_clmv(profile.column_view)))

    # Flwv — gallery view properties (binary plist blob, NOT auto-decoded)
    if profile.gallery_view is not None:
        entries.append(_blob_entry(filename, FLWV, encode_flwv(profile.gallery_view)))

    # bwsp — browser window properties (binary plist blob)
    if profile.window is not None:
        entries.append(_blob_entry(filename, BWSP, encode_bwsp(profile.window)))

    return entries


def write_profile_to_dsstore(
    path: Path, profile: Profile, filename: str = "."
) -> None:
    """Write *profile* into a FRESH .DS_Store at *path* under *filename*.

    The destination is overwritten wholesale; any existing .DS_Store at *path*
    is lost. For merge semantics that preserve records for other filenames,
    see `finderconf.dsstore.writer.write_view_for`.

    Record writing order matches scripts/generate_fixtures.py for consistency.
    """
    entries = build_profile_entries(profile, filename)
    if entries:
        with DSStore.open(str(path), "w+", initial_entries=entries):
            pass
    else:
        create_empty_dsstore(path)
