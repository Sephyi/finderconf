"""Parse .DS_Store files into DSStoreSnapshot and Profile instances.

On macOS, Finder stores per-directory view settings (view mode, list-view
columns, window chrome, etc.) in the PARENT directory's .DS_Store, keyed by
the child's basename. Only when the parent isn't writable (e.g. /Users) does
Finder fall back to the directory's own .DS_Store under the special filename
".". Both cases are handled here:

- `read_dsstore(path, filename=...)` is the low-level primitive that parses a
  single .DS_Store file filtering records by one exact filename.
- `read_view_for(directory)` is the high-level helper the CLI should use: it
  looks in `parent/.DS_Store` keyed by `basename(directory)` first, then falls
  back to `directory/.DS_Store` keyed by `"."`.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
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
    """Parsed view-profile records for a single directory."""

    view: View | None
    icon_view: IconView | None
    list_view: ListView | None
    column_view: ColumnView | None
    gallery_view: GalleryView | None
    window: Window | None
    raw_keys: tuple[str, ...]  # sorted tuple of record codes encountered

    @property
    def is_empty(self) -> bool:
        """True if no managed section was populated."""
        return all(
            getattr(self, f) is None
            for f in ("view", "icon_view", "list_view", "column_view", "gallery_view", "window")
        )


_EMPTY_SNAPSHOT = DSStoreSnapshot(
    view=None,
    icon_view=None,
    list_view=None,
    column_view=None,
    gallery_view=None,
    window=None,
    raw_keys=(),
)

# Sentinel filenames that older / alternative tooling has used to mean
# "directory-scope record". Real Finder uses ".", but we accept a couple of
# variants on read so files written by different tools still parse.
_DOT_SENTINELS: frozenset[str] = frozenset((".", "", "\x00" * 10))


def read_dsstore(path: Path, filename: str = ".") -> DSStoreSnapshot:
    """Parse the .DS_Store at *path*, returning records scoped to *filename*.

    *filename* is the exact record-filename to filter on. Pass ``"."`` to get
    directory-scope ("self") records; pass a child name like ``"commitbee"``
    to get records describing how that child should be viewed. The reader
    additionally accepts the legacy empty-string / null-sentinel variants as
    equivalent to ``"."``.

    Raises ReaderError if the file does not exist, cannot be opened, or
    contains data that cannot be decoded.
    """
    if not path.exists():
        raise ReaderError(f"File not found: {path}")

    try:
        with DSStore.open(str(path), "r") as store:
            return _parse_store(store, path, filename)
    except ReaderError:
        raise
    except Exception as exc:
        raise ReaderError(f"Failed to read {path}: {exc}") from exc


def read_view_for(directory: Path) -> tuple[DSStoreSnapshot, Path | None]:
    """Resolve the Finder view settings currently describing *directory*.

    Looks first in ``directory.parent/.DS_Store`` under ``filename=directory.name``
    (where Finder writes current view state when the parent is user-writable).
    Falls back to ``directory/.DS_Store`` under ``filename="."`` (the only place
    Finder can store settings when the parent isn't writable, e.g. ``~/``).

    Returns ``(snapshot, source_path)`` — ``source_path`` is the .DS_Store file
    that provided the data, or ``None`` if neither location held anything.
    When both locations carry data the parent wins, because that's where
    Finder is actually reading from; records from self.".' are merged in only
    for sections the parent didn't supply.
    """
    parent_store = directory.parent / ".DS_Store"
    self_store = directory / ".DS_Store"

    parent_snap = _try_read(parent_store, directory.name)
    self_snap = _try_read(self_store, ".")

    if parent_snap is not None and not parent_snap.is_empty:
        merged = _overlay(parent_snap, self_snap) if self_snap is not None else parent_snap
        return merged, parent_store
    if self_snap is not None and not self_snap.is_empty:
        return self_snap, self_store
    if parent_snap is not None:
        return parent_snap, parent_store
    if self_snap is not None:
        return self_snap, self_store
    return _EMPTY_SNAPSHOT, None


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


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _try_read(path: Path, filename: str) -> DSStoreSnapshot | None:
    """Best-effort read: returns None on any failure (missing file, parse error)."""
    if not path.exists():
        return None
    try:
        return read_dsstore(path, filename=filename)
    except ReaderError:
        return None


def _overlay(primary: DSStoreSnapshot, fallback: DSStoreSnapshot) -> DSStoreSnapshot:
    """Fill in `None` fields on *primary* from *fallback*, union raw_keys."""
    kwargs: dict[str, object] = {}
    for field in ("view", "icon_view", "list_view", "column_view", "gallery_view", "window"):
        value = getattr(primary, field)
        if value is None:
            value = getattr(fallback, field)
        kwargs[field] = value
    kwargs["raw_keys"] = tuple(sorted(set(primary.raw_keys) | set(fallback.raw_keys)))
    return replace(primary, **kwargs)


def _parse_store(store: DSStore, path: Path, filename: str) -> DSStoreSnapshot:
    """Iterate store entries and build a DSStoreSnapshot for exactly *filename*."""
    is_dot_target = filename == "." or filename in _DOT_SENTINELS
    by_code: dict[str, object] = {}
    seen_codes: set[str] = set()

    try:
        for entry in store:
            code_str = entry.code.decode("latin-1") if isinstance(entry.code, bytes) else str(
                entry.code
            )
            seen_codes.add(code_str)
            entry_fn = entry.filename
            if is_dot_target:
                match = entry_fn == "." or entry_fn in _DOT_SENTINELS
            else:
                match = entry_fn == filename
            if not match:
                continue
            # Last-writer-wins for duplicate (filename, code) pairs.
            by_code[code_str] = entry.value
    except Exception as exc:
        raise ReaderError(f"Error iterating {path}: {exc}") from exc

    raw_keys = tuple(sorted(seen_codes))

    view = _safe_decode_vstl(by_code.get(VSTL), path)
    icon_view = _safe_decode_icvp(by_code.get(ICVP), path)

    # Accept either code letter casing; real Finder writes `lsvp`, some older
    # tooling writes `lsvP`. Shape of the value is what determines semantics.
    list_view = _safe_decode_list_view(by_code.get(LSVP_MODERN), by_code.get(LSVP), path)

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
        if isinstance(value, (bytes, bytearray)):
            return decode_vstl(bytes(value))
        if isinstance(value, str):
            return decode_vstl(value.encode("latin-1"))
        return None
    except CodecError as exc:
        raise ReaderError(f"Failed to decode vstl in {path}: {exc}") from exc


def _safe_decode_icvp(value: object, path: Path) -> IconView | None:
    if value is None:
        return None
    try:
        if isinstance(value, dict):
            import plistlib

            return decode_icvp(plistlib.dumps(value, fmt=plistlib.FMT_BINARY))
        if isinstance(value, (bytes, bytearray)):
            return decode_icvp(bytes(value))
        return None
    except CodecError as exc:
        raise ReaderError(f"Failed to decode icvp in {path}: {exc}") from exc


def _safe_decode_list_view(
    modern: object, legacy: object, path: Path
) -> ListView | None:
    """Decode the first non-None list-view payload found.

    The ds_store library auto-decodes `lsvp` / `lsvP` to a Python value, so
    ``modern`` / ``legacy`` arrive as either a dict, a list, or raw bytes.
    The genuine legacy plist (per Mac-Finder-DSStore docs) has a TOP-LEVEL
    list; the modern plist has a top-level dict whose `columns` may itself be
    either a list-of-{identifier:…} or a dict-keyed-by-identifier (Sonoma+).
    decode_lsvp_modern handles both column shapes, so we only need to dispatch
    to decode_lsvp_legacy when the entire payload is a list.
    """
    import plistlib

    for candidate in (modern, legacy):
        if candidate is None:
            continue
        try:
            if isinstance(candidate, (bytes, bytearray)):
                blob = bytes(candidate)
                payload = plistlib.loads(blob)
            elif isinstance(candidate, (dict, list)):
                blob = plistlib.dumps(candidate, fmt=plistlib.FMT_BINARY)
                payload = candidate
            else:
                continue
        except Exception as exc:
            raise ReaderError(f"Failed to parse list-view plist in {path}: {exc}") from exc

        try:
            if isinstance(payload, list):
                return decode_lsvp_legacy(blob)
            return decode_lsvp_modern(blob)
        except CodecError as exc:
            raise ReaderError(f"Failed to decode list view in {path}: {exc}") from exc
    return None


def _safe_decode_clmv(value: object, path: Path) -> ColumnView | None:
    if value is None:
        return None
    try:
        if isinstance(value, dict):
            import plistlib

            return decode_clmv(plistlib.dumps(value, fmt=plistlib.FMT_BINARY))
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

            return decode_flwv(plistlib.dumps(value, fmt=plistlib.FMT_BINARY))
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

            return decode_bwsp(plistlib.dumps(value, fmt=plistlib.FMT_BINARY))
        if isinstance(value, (bytes, bytearray)):
            return decode_bwsp(bytes(value))
        return None
    except CodecError as exc:
        raise ReaderError(f"Failed to decode bwsp in {path}: {exc}") from exc
