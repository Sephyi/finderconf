"""Parse .DS_Store files into DSStoreSnapshot and Profile instances."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ds_store import DSStore

from finderconf.core.profile import (
    ColumnView,
    GalleryView,
    IconView,
    ListView,
    Meta,
    Profile,
    View,
    Window,
)

from .codec import (
    CodecError,
    decode_bwsp,
    decode_clmv,
    decode_flwv,
    decode_icvp,
    decode_lsvp_legacy,
    decode_lsvp_modern,
    decode_vstl,
)
from .constants import BWSP, CLMV, FLWV, ICVP, LSVP, LSVP_MODERN, VSTL


class ReaderError(Exception):
    """Raised when a .DS_Store file cannot be read or parsed."""


@dataclass(frozen=True)
class DSStoreSnapshot:
    """Parsed contents of a .DS_Store file, keyed on directory-scope records."""

    view: View | None
    icon_view: IconView | None
    list_view: ListView | None
    column_view: ColumnView | None
    gallery_view: GalleryView | None
    window: Window | None
    raw_keys: tuple[str, ...]  # sorted tuple of record codes encountered


def read_dsstore(path: Path) -> DSStoreSnapshot:
    """Parse a .DS_Store file at *path* and return a DSStoreSnapshot.

    Raises ReaderError if the file does not exist, cannot be opened, or
    contains data that cannot be decoded.
    """
    if not path.exists():
        raise ReaderError(f"File not found: {path}")

    try:
        with DSStore.open(str(path), "r") as store:
            return _parse_store(store, path)
    except ReaderError:
        raise
    except Exception as exc:
        raise ReaderError(f"Failed to read {path}: {exc}") from exc


def _parse_store(store: DSStore, path: Path) -> DSStoreSnapshot:
    """Iterate store entries and build a DSStoreSnapshot."""
    # Collect all records for "." (directory-scope entries).
    # NOTE: The ds_store library stores the directory's own records under the
    # sentinel filename "\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00" (null bytes)
    # or sometimes under "." depending on how the file was written. We collect
    # ALL entries keyed by code and prefer "." records; if none present, take any
    # filename that has the relevant codes (the directory root record).
    # In practice, Finder writes its own settings with filename = the empty
    # string or a null sentinel.  The safest approach is: collect every record
    # regardless of filename, deduplicate by code (last writer wins), and pick
    # the record from filename "." if available, else any record for that code.

    by_code: dict[str, object] = {}
    seen_codes: set[str] = set()

    try:
        for entry in store:
            code_bytes = entry.code
            if isinstance(code_bytes, bytes):
                code_str = code_bytes.decode("latin-1")
            else:
                code_str = str(code_bytes)
            seen_codes.add(code_str)
            # Prefer records from "." filename; also accept records where the
            # filename is empty or the sentinel.
            fn = entry.filename
            if fn in (".", "", "\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00"):
                by_code[code_str] = entry.value
            elif code_str not in by_code:
                # Fall back to any entry for this code
                by_code[code_str] = entry.value
    except Exception as exc:
        raise ReaderError(f"Error iterating {path}: {exc}") from exc

    raw_keys = tuple(sorted(seen_codes))

    view = _safe_decode_vstl(by_code.get(VSTL), path)
    icon_view = _safe_decode_icvp(by_code.get(ICVP), path)

    # lsvP takes precedence over lsvp (modern dict form preferred)
    lsvp_modern_blob = by_code.get(LSVP_MODERN)
    lsvp_legacy_blob = by_code.get(LSVP)
    list_view = _safe_decode_list_view(lsvp_modern_blob, lsvp_legacy_blob, path)

    column_view = _safe_decode_clmv(by_code.get(CLMV), path)
    gallery_view = _safe_decode_flwv(by_code.get(FLWV), path)
    window = _safe_decode_bwsp(by_code.get(BWSP), path)

    return DSStoreSnapshot(
        view=view,
        icon_view=icon_view,
        list_view=list_view,
        column_view=column_view,
        gallery_view=gallery_view,
        window=window,
        raw_keys=raw_keys,
    )


def _safe_decode_vstl(value: object, path: Path) -> View | None:
    if value is None:
        return None
    try:
        # vstl value is a raw bytes type code (not a plist blob)
        if isinstance(value, (bytes, bytearray)):
            return decode_vstl(bytes(value))
        # The ds_store library may decode vstl as a string in some cases
        if isinstance(value, str):
            return decode_vstl(value.encode("latin-1"))
        return None
    except CodecError as exc:
        raise ReaderError(f"Failed to decode vstl in {path}: {exc}") from exc


def _safe_decode_icvp(value: object, path: Path) -> IconView | None:
    if value is None:
        return None
    try:
        # The ds_store library decodes icvp blobs via PlistCodec automatically;
        # value arrives as a dict. We re-serialize to bytes and decode.
        if isinstance(value, dict):
            import plistlib

            blob = plistlib.dumps(value, fmt=plistlib.FMT_BINARY)
            return decode_icvp(blob)
        if isinstance(value, (bytes, bytearray)):
            return decode_icvp(bytes(value))
        return None
    except CodecError as exc:
        raise ReaderError(f"Failed to decode icvp in {path}: {exc}") from exc


def _safe_decode_list_view(modern: object, legacy: object, path: Path) -> ListView | None:
    """Decode list view from lsvP (preferred) or fall back to lsvp."""
    if modern is not None:
        try:
            if isinstance(modern, dict):
                import plistlib

                blob = plistlib.dumps(modern, fmt=plistlib.FMT_BINARY)
                return decode_lsvp_modern(blob)
            if isinstance(modern, (bytes, bytearray)):
                return decode_lsvp_modern(bytes(modern))
        except CodecError as exc:
            raise ReaderError(f"Failed to decode lsvP in {path}: {exc}") from exc
    if legacy is not None:
        try:
            if isinstance(legacy, list):
                import plistlib

                blob = plistlib.dumps(legacy, fmt=plistlib.FMT_BINARY)
                return decode_lsvp_legacy(blob)
            if isinstance(legacy, (bytes, bytearray)):
                return decode_lsvp_legacy(bytes(legacy))
        except CodecError as exc:
            raise ReaderError(f"Failed to decode lsvp in {path}: {exc}") from exc
    return None


def _safe_decode_clmv(value: object, path: Path) -> ColumnView | None:
    if value is None:
        return None
    try:
        if isinstance(value, dict):
            import plistlib

            blob = plistlib.dumps(value, fmt=plistlib.FMT_BINARY)
            return decode_clmv(blob)
        if isinstance(value, (bytes, bytearray)):
            return decode_clmv(bytes(value))
        return None
    except CodecError as exc:
        raise ReaderError(f"Failed to decode clmv in {path}: {exc}") from exc


def _safe_decode_flwv(value: object, path: Path) -> GalleryView | None:
    if value is None:
        return None
    try:
        if isinstance(value, dict):
            import plistlib

            blob = plistlib.dumps(value, fmt=plistlib.FMT_BINARY)
            return decode_flwv(blob)
        if isinstance(value, (bytes, bytearray)):
            return decode_flwv(bytes(value))
        return None
    except CodecError as exc:
        raise ReaderError(f"Failed to decode Flwv in {path}: {exc}") from exc


def _safe_decode_bwsp(value: object, path: Path) -> Window | None:
    if value is None:
        return None
    try:
        if isinstance(value, dict):
            import plistlib

            blob = plistlib.dumps(value, fmt=plistlib.FMT_BINARY)
            return decode_bwsp(blob)
        if isinstance(value, (bytes, bytearray)):
            return decode_bwsp(bytes(value))
        return None
    except CodecError as exc:
        raise ReaderError(f"Failed to decode bwsp in {path}: {exc}") from exc


def snapshot_to_profile(snapshot: DSStoreSnapshot, meta: Meta) -> Profile:
    """Build a Profile from a DSStoreSnapshot and caller-supplied Meta."""
    return Profile(
        meta=meta,
        view=snapshot.view,
        icon_view=snapshot.icon_view,
        list_view=snapshot.list_view,
        column_view=snapshot.column_view,
        gallery_view=snapshot.gallery_view,
        window=snapshot.window,
    )
