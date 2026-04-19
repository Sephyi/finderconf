"""Bootstrap .DS_Store creation and profile-to-.DS_Store writing.

Uses the ds_store library to create fresh, minimal .DS_Store files and
populate them with profile sections.

Key library quirks handled here:
- vstl records use typecode b"type" (not b"blob"). The PlistCodec mapping
  interface does NOT handle this correctly for vstl. We use DSStoreEntry
  directly, reusing the same technique as scripts/generate_fixtures.py.
- icvp, lsvP, and bwsp are auto-decoded by the library's PlistCodec when
  opened; the mapping interface accepts dicts for these (the library re-encodes
  to binary plist internally). However, we write them as raw blob bytes via
  DSStoreEntry to avoid any PlistCodec re-encoding surprises.
- clmv and Flwv are NOT auto-decoded by PlistCodec; they must be written as
  raw bytes blobs.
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
    LSVP_MODERN,
    VSTL,
)

__all__ = [
    "create_empty_dsstore",
    "write_profile_to_dsstore",
]

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _vstl_entry(code_bytes: bytes) -> DSStoreEntry:
    """Build a DSStoreEntry for the vstl record (typecode=b"type")."""
    # vstl is a raw 4-byte type value, not a plist blob.  We construct the
    # entry directly to bypass PlistCodec.
    return DSStoreEntry(".", VSTL.encode("latin-1"), b"type", code_bytes)


def _blob_entry(code: str, blob: bytes) -> DSStoreEntry:
    """Build a DSStoreEntry for a raw blob record under filename "."."""
    return DSStoreEntry(".", code.encode("latin-1"), b"blob", blob)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def create_empty_dsstore(path: Path) -> None:
    """Create a minimal valid .DS_Store at *path*.

    Opens a new store in write mode and immediately flushes it.  The resulting
    file has a valid B-tree header but no records.
    """
    with DSStore.open(str(path), "w+"):
        pass  # context-manager __exit__ calls flush() automatically


def write_profile_to_dsstore(path: Path, profile: Profile) -> None:
    """Write every section present in *profile* as DS_Store records at *path*.

    Creates a fresh empty store, inserts records for all non-None profile
    sections (vstl, icvp, lsvP, clmv, Flwv, bwsp), flushes, and closes.

    Record writing order matches scripts/generate_fixtures.py for consistency.
    """
    entries: list[Any] = []  # Any: DSStoreEntry from the ds_store library

    # vstl — view style (typecode=type, NOT blob)
    if profile.view is not None:
        entries.append(_vstl_entry(encode_vstl(profile.view)))

    # icvp — icon view properties (binary plist blob)
    if profile.icon_view is not None:
        entries.append(_blob_entry(ICVP, encode_icvp(profile.icon_view)))

    # lsvP — list view properties, modern dict form (binary plist blob)
    if profile.list_view is not None:
        entries.append(_blob_entry(LSVP_MODERN, encode_lsvp_modern(profile.list_view)))

    # clmv — column view properties (binary plist blob, NOT auto-decoded)
    if profile.column_view is not None:
        entries.append(_blob_entry(CLMV, encode_clmv(profile.column_view)))

    # Flwv — gallery view properties (binary plist blob, NOT auto-decoded)
    if profile.gallery_view is not None:
        entries.append(_blob_entry(FLWV, encode_flwv(profile.gallery_view)))

    # bwsp — browser window properties (binary plist blob)
    if profile.window is not None:
        entries.append(_blob_entry(BWSP, encode_bwsp(profile.window)))

    if entries:
        with DSStore.open(str(path), "w+", initial_entries=entries):
            pass
    else:
        # No sections; write an empty but valid store
        create_empty_dsstore(path)
