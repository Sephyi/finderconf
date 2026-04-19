"""Generate deterministic .DS_Store fixture files for testing.

Run with: uv run python scripts/generate_fixtures.py

Fixtures are written to tests/fixtures/DS_Stores/.
All generated files are deterministic: same input → identical bytes on the
same platform/library version.

NOTE: The ds_store library does not expose a public API for writing a vstl
(view-style) record with type=type directly through the mapping interface for
non-blob entries. We write vstl as a b"type" typecode record using DSStoreEntry
directly, bypassing the PlistCodec mapping.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure the project src is importable when run from any directory
_SRC = Path(__file__).parent.parent / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from ds_store import DSStore  # noqa: E402
from ds_store.store import DSStoreEntry  # noqa: E402

from finderconf.core.profile import (  # noqa: E402
    ArrangeBy,
    BackgroundType,
    ColumnId,
    ColumnView,
    GalleryView,
    IconView,
    ListView,
    ListViewColumn,
    View,
    ViewMode,
    Window,
)
from finderconf.dsstore.codec import (  # noqa: E402
    encode_bwsp,
    encode_clmv,
    encode_flwv,
    encode_icvp,
    encode_lsvp_modern,
    encode_vstl,
)
from finderconf.dsstore.constants import (  # noqa: E402
    BWSP,
    CLMV,
    FLWV,
    ICVP,
    LSVP,
    LSVP_MODERN,
    VSTL,
)

FIXTURES_DIR = Path(__file__).parent.parent / "tests" / "fixtures" / "DS_Stores"


def _write_vstl(ds: DSStore, view: View) -> None:
    """Write a vstl record (type=type) directly via DSStoreEntry.

    NOTE: The ds_store PlistCodec mapping only covers blob-decoded codes. vstl
    stores a raw 4-byte type code (typecode=b"type"), not a plist blob. We must
    use DSStoreEntry directly to write it without going through PlistCodec.
    """
    code = encode_vstl(view)
    entry = DSStoreEntry(".", VSTL.encode("latin-1"), b"type", code)
    ds.insert(entry)


def _write_blob(ds: DSStore, code: str, blob: bytes) -> None:
    """Write a blob record under filename "."."""
    # Use DSStoreEntry directly so we control the blob bytes exactly.
    # The mapping interface (ds["."][code] = blob) would re-encode through
    # PlistCodec for known codes, giving us a decoded dict back — we want raw bytes.
    entry = DSStoreEntry(".", code.encode("latin-1"), b"blob", blob)
    ds.insert(entry)


def _create(path: Path, entries: list[DSStoreEntry]) -> None:
    """Create a fresh .DS_Store at *path* with the given entries."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    with DSStore.open(str(path), "w+", initial_entries=entries):
        pass


def _entries_for(*parts: tuple[str, bytes]) -> list[DSStoreEntry]:
    """Build a list of DSStoreEntry objects from (code, blob) pairs."""
    result = []
    for code, blob in parts:
        result.append(DSStoreEntry(".", code.encode("latin-1"), b"blob", blob))
    return result


def generate_list_view_standard() -> None:
    """List view with 4 columns, sort by dateModified descending."""
    lv = ListView(
        icon_size=16,
        text_size=13,
        show_icon_preview=True,
        use_relative_dates=True,
        calculate_all_sizes=False,
        sort_column=ColumnId.DATE_MODIFIED,
        sort_ascending=False,
        columns=[
            ListViewColumn(id=ColumnId.NAME, visible=True, width=300),
            ListViewColumn(id=ColumnId.DATE_MODIFIED, visible=True, width=180),
            ListViewColumn(id=ColumnId.SIZE, visible=True, width=100),
            ListViewColumn(id=ColumnId.KIND, visible=True, width=120),
        ],
    )
    view = View(mode=ViewMode.LIST)
    window = Window(sidebar_width=200, show_sidebar=True, show_toolbar=True)

    vstl_entry = DSStoreEntry(".", VSTL.encode("latin-1"), b"type", encode_vstl(view))
    lsvp_entry = DSStoreEntry(".", LSVP_MODERN.encode("latin-1"), b"blob", encode_lsvp_modern(lv))
    bwsp_entry = DSStoreEntry(".", BWSP.encode("latin-1"), b"blob", encode_bwsp(window))

    _create(FIXTURES_DIR / "list_view_standard.DS_Store", [bwsp_entry, lsvp_entry, vstl_entry])
    print("  list_view_standard.DS_Store")


def generate_icon_view_default() -> None:
    """Icon view with default settings, no background color."""
    iv = IconView(
        icon_size=64,
        text_size=12,
        label_on_bottom=True,
        show_icon_preview=True,
        show_item_info=False,
        arrange_by=ArrangeBy.NONE,
        background=BackgroundType.DEFAULT,
    )
    view = View(mode=ViewMode.ICON)

    vstl_entry = DSStoreEntry(".", VSTL.encode("latin-1"), b"type", encode_vstl(view))
    icvp_entry = DSStoreEntry(".", ICVP.encode("latin-1"), b"blob", encode_icvp(iv))

    _create(FIXTURES_DIR / "icon_view_default.DS_Store", [icvp_entry, vstl_entry])
    print("  icon_view_default.DS_Store")


def generate_column_view_preview() -> None:
    """Column view with preview column enabled."""
    cv = ColumnView(
        font_size=12,
        show_icons=True,
        show_icon_preview=True,
        show_preview_column=True,
    )
    view = View(mode=ViewMode.COLUMN)
    window = Window(sidebar_width=220, show_path_bar=True, show_status_bar=False)

    vstl_entry = DSStoreEntry(".", VSTL.encode("latin-1"), b"type", encode_vstl(view))
    clmv_entry = DSStoreEntry(".", CLMV.encode("latin-1"), b"blob", encode_clmv(cv))
    bwsp_entry = DSStoreEntry(".", BWSP.encode("latin-1"), b"blob", encode_bwsp(window))

    _create(FIXTURES_DIR / "column_view_preview.DS_Store", [bwsp_entry, clmv_entry, vstl_entry])
    print("  column_view_preview.DS_Store")


def generate_gallery_view_basic() -> None:
    """Gallery view with large icons."""
    gv = GalleryView(icon_size=128, show_icon_preview=True)
    view = View(mode=ViewMode.GALLERY)

    vstl_entry = DSStoreEntry(".", VSTL.encode("latin-1"), b"type", encode_vstl(view))
    flwv_entry = DSStoreEntry(".", FLWV.encode("latin-1"), b"blob", encode_flwv(gv))

    _create(FIXTURES_DIR / "gallery_view_basic.DS_Store", [flwv_entry, vstl_entry])
    print("  gallery_view_basic.DS_Store")


def generate_mixed_settings() -> None:
    """Mixed: list view + icon view + window + gallery view all present."""
    lv = ListView(
        icon_size=16,
        text_size=13,
        sort_column=ColumnId.NAME,
        sort_ascending=True,
        columns=[
            ListViewColumn(id=ColumnId.NAME, visible=True, width=250),
            ListViewColumn(id=ColumnId.SIZE, visible=True, width=80),
        ],
    )
    iv = IconView(
        icon_size=48,
        arrange_by=ArrangeBy.KIND,
        background=BackgroundType.DEFAULT,
    )
    gv = GalleryView(icon_size=96)
    view = View(mode=ViewMode.LIST)
    window = Window(sidebar_width=180)

    vstl_entry = DSStoreEntry(".", VSTL.encode("latin-1"), b"type", encode_vstl(view))
    lsvp_entry = DSStoreEntry(".", LSVP_MODERN.encode("latin-1"), b"blob", encode_lsvp_modern(lv))
    icvp_entry = DSStoreEntry(".", ICVP.encode("latin-1"), b"blob", encode_icvp(iv))
    flwv_entry = DSStoreEntry(".", FLWV.encode("latin-1"), b"blob", encode_flwv(gv))
    bwsp_entry = DSStoreEntry(".", BWSP.encode("latin-1"), b"blob", encode_bwsp(window))

    _create(
        FIXTURES_DIR / "mixed_settings.DS_Store",
        [bwsp_entry, flwv_entry, icvp_entry, lsvp_entry, vstl_entry],
    )
    print("  mixed_settings.DS_Store")


def generate_legacy_lsvp_array() -> None:
    """Uses the legacy lsvp array form (read path only)."""
    import plistlib

    # Build a legacy lsvp array: list of single-key dicts
    legacy_data = [
        {"name": {"visible": True, "width": 240, "ascending": True}},
        {"dateModified": {"visible": True, "width": 160}},
        {"size": {"visible": False, "width": 80}},
    ]
    lsvp_blob = plistlib.dumps(legacy_data, fmt=plistlib.FMT_BINARY)
    view = View(mode=ViewMode.LIST)
    window = Window()

    vstl_entry = DSStoreEntry(".", VSTL.encode("latin-1"), b"type", encode_vstl(view))
    lsvp_entry = DSStoreEntry(".", LSVP.encode("latin-1"), b"blob", lsvp_blob)
    bwsp_entry = DSStoreEntry(".", BWSP.encode("latin-1"), b"blob", encode_bwsp(window))

    _create(
        FIXTURES_DIR / "legacy_lsvp_array.DS_Store",
        [bwsp_entry, lsvp_entry, vstl_entry],
    )
    print("  legacy_lsvp_array.DS_Store")


def main() -> None:
    print(f"Writing fixtures to {FIXTURES_DIR} ...")
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    generate_list_view_standard()
    generate_icon_view_default()
    generate_column_view_preview()
    generate_gallery_view_basic()
    generate_mixed_settings()
    generate_legacy_lsvp_array()
    print("Done.")


if __name__ == "__main__":
    main()
