"""Pure functions converting Profile sections to/from binary plist blobs.

No I/O. Every function is a pure transformation between Pydantic models and bytes.
"""

from __future__ import annotations

import plistlib
from typing import Any  # plistlib boundary — plist dicts are untyped

from finderconf.core.profile import (
    ArrangeBy,
    BackgroundType,
    ColumnId,
    ColumnView,
    GalleryView,
    IconView,
    ListView,
    ListViewColumn,
    View,
    Window,
)

from .constants import (
    ARRANGE_BY_TO_PLIST,
    BACKGROUND_TYPE_COLOR,
    BACKGROUND_TYPE_DEFAULT,
    BACKGROUND_TYPE_PICTURE,
    BWSP_KEY_SHOW_PATHBAR,
    BWSP_KEY_SHOW_SIDEBAR,
    BWSP_KEY_SHOW_STATUSBAR,
    BWSP_KEY_SHOW_TOOLBAR,
    BWSP_KEY_SIDEBAR_WIDTH,
    CLMV_KEY_FONT_SIZE,
    CLMV_KEY_SHOW_ICON_PREVIEW,
    CLMV_KEY_SHOW_ICONS,
    CLMV_KEY_SHOW_PREVIEW_COLUMN,
    COLUMN_ID_TO_PLIST,
    FLWV_KEY_ICON_SIZE,
    FLWV_KEY_SHOW_ICON_PREVIEW,
    ICVP_KEY_ARRANGE_BY,
    ICVP_KEY_BACKGROUND_COLOR_BLUE,
    ICVP_KEY_BACKGROUND_COLOR_GREEN,
    ICVP_KEY_BACKGROUND_COLOR_RED,
    ICVP_KEY_BACKGROUND_TYPE,
    ICVP_KEY_CALCULATE_ALL_SIZES,
    ICVP_KEY_ICON_SIZE,
    ICVP_KEY_LABEL_ON_BOTTOM,
    ICVP_KEY_SHOW_ICON_PREVIEW,
    ICVP_KEY_SHOW_ITEM_INFO,
    ICVP_KEY_TEXT_SIZE,
    ICVP_KEY_VIEW_OPTIONS_VERSION,
    LSVP_COLUMN_KEY_ASCENDING,
    LSVP_COLUMN_KEY_INDEX,
    LSVP_COLUMN_KEY_VISIBLE,
    LSVP_COLUMN_KEY_WIDTH,
    PLIST_TO_ARRANGE_BY,
    PLIST_TO_COLUMN_ID,
    VIEW_MODE_TO_VSTL_CODE,
    VSTL_CODE_TO_VIEW_MODE,
)


class CodecError(Exception):
    """Raised when a plist blob cannot be decoded into a profile model."""


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _loads(blob: bytes) -> dict[str, Any]:  # Any: plistlib dict values are untyped
    """Deserialize a binary plist blob into a Python dict."""
    try:
        return plistlib.loads(blob)
    except Exception as exc:
        raise CodecError(f"Failed to parse binary plist: {exc}") from exc


def _dumps(data: dict[str, Any]) -> bytes:  # Any: plistlib dict values are untyped
    """Serialize a Python dict to a binary plist blob."""
    return plistlib.dumps(data, fmt=plistlib.FMT_BINARY)


# ---------------------------------------------------------------------------
# vstl (view style) — stored as a raw 4-byte type value, NOT a plist
# ---------------------------------------------------------------------------


def encode_vstl(view: View) -> bytes:
    """Return the 4-byte vstl type code for the given View."""
    code = VIEW_MODE_TO_VSTL_CODE.get(view.mode)
    if code is None:
        raise CodecError(f"No vstl code for view mode: {view.mode!r}")
    return code


def decode_vstl(raw: bytes) -> View:
    """Decode a 4-byte vstl value into a View model."""
    mode = VSTL_CODE_TO_VIEW_MODE.get(raw)
    if mode is None:
        raise CodecError(f"Unknown vstl code: {raw!r}")
    return View(mode=mode)


# ---------------------------------------------------------------------------
# icvp (icon view properties)
# ---------------------------------------------------------------------------


def encode_icvp(icon_view: IconView) -> bytes:
    """Encode an IconView into a binary plist blob (icvp format)."""
    arrange_plist = ARRANGE_BY_TO_PLIST.get(icon_view.arrange_by)
    if arrange_plist is None:
        raise CodecError(f"Unknown arrange_by value: {icon_view.arrange_by!r}")

    data: dict[str, Any] = {  # Any: plist values are heterogeneous
        ICVP_KEY_VIEW_OPTIONS_VERSION: 1,
        ICVP_KEY_ARRANGE_BY: arrange_plist,
        ICVP_KEY_ICON_SIZE: float(icon_view.icon_size),
        ICVP_KEY_TEXT_SIZE: float(icon_view.text_size),
        ICVP_KEY_SHOW_ICON_PREVIEW: icon_view.show_icon_preview,
        ICVP_KEY_SHOW_ITEM_INFO: icon_view.show_item_info,
        ICVP_KEY_LABEL_ON_BOTTOM: icon_view.label_on_bottom,
        ICVP_KEY_CALCULATE_ALL_SIZES: icon_view.calculate_all_sizes,
    }

    if icon_view.background == BackgroundType.DEFAULT:
        data[ICVP_KEY_BACKGROUND_TYPE] = BACKGROUND_TYPE_DEFAULT
    elif icon_view.background == BackgroundType.COLOR:
        data[ICVP_KEY_BACKGROUND_TYPE] = BACKGROUND_TYPE_COLOR
        # background_color is guaranteed non-None when background == COLOR
        # (validated by Pydantic model_validator)
        r, g, b = icon_view.background_color  # type: ignore[misc]
        data[ICVP_KEY_BACKGROUND_COLOR_RED] = float(r)
        data[ICVP_KEY_BACKGROUND_COLOR_GREEN] = float(g)
        data[ICVP_KEY_BACKGROUND_COLOR_BLUE] = float(b)
    elif icon_view.background == BackgroundType.PICTURE:
        data[ICVP_KEY_BACKGROUND_TYPE] = BACKGROUND_TYPE_PICTURE
    else:
        raise CodecError(f"Unknown background type: {icon_view.background!r}")

    return _dumps(data)


def decode_icvp(blob: bytes) -> IconView:
    """Decode a binary plist blob into an IconView model."""
    data = _loads(blob)

    arrange_raw = data.get(ICVP_KEY_ARRANGE_BY, "none")
    arrange_by = PLIST_TO_ARRANGE_BY.get(arrange_raw)
    if arrange_by is None:
        # Tolerate unknown arrange values by defaulting
        arrange_by = ArrangeBy.NONE

    bg_int = data.get(ICVP_KEY_BACKGROUND_TYPE, BACKGROUND_TYPE_DEFAULT)
    if bg_int == BACKGROUND_TYPE_COLOR:
        background = BackgroundType.COLOR
        background_color = (
            float(data.get(ICVP_KEY_BACKGROUND_COLOR_RED, 1.0)),
            float(data.get(ICVP_KEY_BACKGROUND_COLOR_GREEN, 1.0)),
            float(data.get(ICVP_KEY_BACKGROUND_COLOR_BLUE, 1.0)),
        )
    elif bg_int == BACKGROUND_TYPE_PICTURE:
        background = BackgroundType.PICTURE
        background_color = None
    else:
        background = BackgroundType.DEFAULT
        background_color = None

    return IconView(
        icon_size=int(data.get(ICVP_KEY_ICON_SIZE, 64)),
        text_size=int(data.get(ICVP_KEY_TEXT_SIZE, 12)),
        label_on_bottom=bool(data.get(ICVP_KEY_LABEL_ON_BOTTOM, True)),
        show_icon_preview=bool(data.get(ICVP_KEY_SHOW_ICON_PREVIEW, True)),
        show_item_info=bool(data.get(ICVP_KEY_SHOW_ITEM_INFO, False)),
        arrange_by=arrange_by,
        calculate_all_sizes=bool(data.get(ICVP_KEY_CALCULATE_ALL_SIZES, False)),
        background=background,
        background_color=background_color,
    )


# ---------------------------------------------------------------------------
# lsvP (list view properties — modern dict form)
# ---------------------------------------------------------------------------

# lsvp/lsvP top-level plist keys (dict form).
#
# On current macOS (Sonoma+) Finder stores list-view properties under the code
# `lsvp` (lowercase p) with `columns` as a dict keyed by column identifier.
# Older macOS versions / some reverse-engineering references use `lsvP`
# (capital P). The shape of the `columns` field is what actually distinguishes
# the two encodings (dict-of-dicts vs list-of-dicts), not the code letter.
# Real Finder values use `textSize`; older / some docs say `fontSize`.
# `axTextSize` also appears — a duplicate of `textSize` for accessibility.
_LSVP_KEY_ICON_SIZE = "iconSize"
_LSVP_KEY_TEXT_SIZE = "textSize"
_LSVP_KEY_TEXT_SIZE_ALT1 = "fontSize"  # accepted on decode only
_LSVP_KEY_TEXT_SIZE_ALT2 = "axTextSize"  # accepted on decode only
_LSVP_KEY_SHOW_ICON_PREVIEW = "showIconPreview"
_LSVP_KEY_USE_RELATIVE_DATES = "useRelativeDates"
_LSVP_KEY_CALCULATE_ALL_SIZES = "calculateAllSizes"
_LSVP_KEY_SORT_COLUMN = "sortColumn"
_LSVP_KEY_SORT_ASCENDING = "sortAscending"
_LSVP_KEY_COLUMNS = "columns"
_LSVP_KEY_VIEW_OPTIONS_VERSION = "viewOptionsVersion"


def encode_lsvp_modern(list_view: ListView) -> bytes:
    """Encode a ListView into a binary plist blob in the modern dict-columns form.

    Produces the shape actual Finder writes on Sonoma+: `columns` is a dict
    keyed by column identifier, values contain `index`, `visible`, `width`,
    `ascending`. The caller chooses whether to store this blob under the code
    `lsvp` (current Finder) or `lsvP` (some legacy tooling).
    """
    sort_col_plist = COLUMN_ID_TO_PLIST.get(list_view.sort_column)
    if sort_col_plist is None:
        raise CodecError(f"Unknown sort column: {list_view.sort_column!r}")

    columns_data: dict[str, dict[str, Any]] = {}
    for idx, col in enumerate(list_view.columns):
        col_plist = COLUMN_ID_TO_PLIST.get(col.id)
        if col_plist is None:
            raise CodecError(f"Unknown column id: {col.id!r}")
        # Match Finder's convention: ascending=True is the per-column default.
        columns_data[col_plist] = {
            LSVP_COLUMN_KEY_INDEX: idx,
            LSVP_COLUMN_KEY_VISIBLE: col.visible,
            LSVP_COLUMN_KEY_WIDTH: col.width,
            LSVP_COLUMN_KEY_ASCENDING: (
                list_view.sort_ascending if col.id == list_view.sort_column else True
            ),
        }

    data: dict[str, Any] = {  # Any: plist values are heterogeneous
        _LSVP_KEY_ICON_SIZE: float(list_view.icon_size),
        _LSVP_KEY_TEXT_SIZE: float(list_view.text_size),
        _LSVP_KEY_SHOW_ICON_PREVIEW: list_view.show_icon_preview,
        _LSVP_KEY_USE_RELATIVE_DATES: list_view.use_relative_dates,
        _LSVP_KEY_CALCULATE_ALL_SIZES: list_view.calculate_all_sizes,
        _LSVP_KEY_SORT_COLUMN: sort_col_plist,
        _LSVP_KEY_SORT_ASCENDING: list_view.sort_ascending,
        _LSVP_KEY_COLUMNS: columns_data,
        _LSVP_KEY_VIEW_OPTIONS_VERSION: 1,
    }
    return _dumps(data)


def _read_text_size(data: dict[str, Any]) -> int:
    for key in (_LSVP_KEY_TEXT_SIZE, _LSVP_KEY_TEXT_SIZE_ALT1, _LSVP_KEY_TEXT_SIZE_ALT2):
        if key in data:
            return max(10, min(16, int(data[key])))
    return 13


def decode_lsvp_modern(blob: bytes) -> ListView:
    """Decode a modern list-view plist blob into a ListView model.

    Accepts both shapes of `columns`: a dict keyed by identifier (what Finder
    writes today under the `lsvp` code) or a list of dicts each carrying an
    `identifier` field (older / alternative encoders). Unknown column ids are
    skipped rather than failing.
    """
    data = _loads(blob)

    sort_raw = data.get(_LSVP_KEY_SORT_COLUMN, "name")
    sort_column = PLIST_TO_COLUMN_ID.get(sort_raw, ColumnId.NAME)
    sort_ascending = bool(data.get(_LSVP_KEY_SORT_ASCENDING, True))

    raw_cols = data.get(_LSVP_KEY_COLUMNS)
    columns: list[ListViewColumn] = []
    ordered: list[tuple[int, ColumnId, dict[str, Any]]] = []

    if isinstance(raw_cols, dict):
        # Dict-of-dicts form: keyed by column identifier.
        for identifier, col_data in raw_cols.items():
            col_id = PLIST_TO_COLUMN_ID.get(str(identifier))
            if col_id is None or not isinstance(col_data, dict):
                continue
            idx = int(col_data.get(LSVP_COLUMN_KEY_INDEX, len(ordered)))
            ordered.append((idx, col_id, col_data))
    elif isinstance(raw_cols, list):
        # List-of-dicts form: each dict carries an `identifier` field.
        for pos, col_data in enumerate(raw_cols):
            if not isinstance(col_data, dict):
                continue
            col_id = PLIST_TO_COLUMN_ID.get(str(col_data.get("identifier", "")))
            if col_id is None:
                continue
            idx = int(col_data.get(LSVP_COLUMN_KEY_INDEX, pos))
            ordered.append((idx, col_id, col_data))

    # Deterministic order and duplicate-id guard.
    seen: set[ColumnId] = set()
    for _idx, col_id, col_data in sorted(ordered, key=lambda t: t[0]):
        if col_id in seen:
            continue
        seen.add(col_id)
        width_raw = col_data.get(LSVP_COLUMN_KEY_WIDTH, 120)
        width = max(40, min(1200, int(width_raw)))
        columns.append(
            ListViewColumn(
                id=col_id,
                visible=bool(col_data.get(LSVP_COLUMN_KEY_VISIBLE, True)),
                width=width,
            )
        )

    icon_size = max(16, min(32, int(data.get(_LSVP_KEY_ICON_SIZE, 16))))
    text_size = _read_text_size(data)

    return ListView(
        icon_size=icon_size,
        text_size=text_size,
        show_icon_preview=bool(data.get(_LSVP_KEY_SHOW_ICON_PREVIEW, True)),
        use_relative_dates=bool(data.get(_LSVP_KEY_USE_RELATIVE_DATES, True)),
        calculate_all_sizes=bool(data.get(_LSVP_KEY_CALCULATE_ALL_SIZES, False)),
        sort_column=sort_column,
        sort_ascending=sort_ascending,
        columns=columns,
    )


def decode_lsvp_legacy(blob: bytes) -> ListView:
    """Decode a legacy lsvp array-form binary plist blob into a ListView model.

    The legacy form stores columns as a list of dicts keyed by column identifier
    (e.g. [{"name": {"visible": True, "width": 120, "ascending": True}}, ...]).
    This is a read-only path; finderconf never writes the legacy form.
    """
    data = _loads(blob)

    # The legacy form is a list of single-key dicts:
    # [{"name": {"visible": True, "width": 120, "ascending": True}}, ...]
    # The first column is also the sort column (ascending key applies to it).
    if not isinstance(data, list):
        # Some older versions stored as a dict; treat as empty columns
        return ListView()

    columns: list[ListViewColumn] = []
    sort_column: ColumnId = ColumnId.NAME
    sort_ascending: bool = True

    for idx, entry in enumerate(data):
        if not isinstance(entry, dict):
            continue
        for col_key, col_attrs in entry.items():
            col_id = PLIST_TO_COLUMN_ID.get(col_key)
            if col_id is None:
                continue
            if not isinstance(col_attrs, dict):
                continue
            visible = bool(col_attrs.get("visible", True))
            width_raw = col_attrs.get("width", 120)
            width = max(40, min(1200, int(width_raw)))
            columns.append(ListViewColumn(id=col_id, visible=visible, width=width))
            # The legacy form encodes sort column as the one with "ascending" key
            if "ascending" in col_attrs and idx == 0:
                sort_ascending = bool(col_attrs["ascending"])
                sort_column = col_id

    return ListView(
        sort_column=sort_column,
        sort_ascending=sort_ascending,
        columns=columns,
    )


# ---------------------------------------------------------------------------
# clmv (column view properties)
# ---------------------------------------------------------------------------


def encode_clmv(column_view: ColumnView) -> bytes:
    """Encode a ColumnView into a binary plist blob (clmv format)."""
    data: dict[str, Any] = {  # Any: plist values are heterogeneous
        CLMV_KEY_FONT_SIZE: float(column_view.font_size),
        CLMV_KEY_SHOW_ICONS: column_view.show_icons,
        CLMV_KEY_SHOW_ICON_PREVIEW: column_view.show_icon_preview,
        CLMV_KEY_SHOW_PREVIEW_COLUMN: column_view.show_preview_column,
    }
    return _dumps(data)


def decode_clmv(blob: bytes) -> ColumnView:
    """Decode a binary plist blob into a ColumnView model."""
    data = _loads(blob)
    font_size_raw = int(data.get(CLMV_KEY_FONT_SIZE, 12))
    font_size = max(10, min(16, font_size_raw))
    return ColumnView(
        font_size=font_size,
        show_icons=bool(data.get(CLMV_KEY_SHOW_ICONS, True)),
        show_icon_preview=bool(data.get(CLMV_KEY_SHOW_ICON_PREVIEW, True)),
        show_preview_column=bool(data.get(CLMV_KEY_SHOW_PREVIEW_COLUMN, True)),
    )


# ---------------------------------------------------------------------------
# Flwv (gallery/coverflow view properties)
# ---------------------------------------------------------------------------


def encode_flwv(gallery_view: GalleryView) -> bytes:
    """Encode a GalleryView into a binary plist blob (Flwv format)."""
    data: dict[str, Any] = {  # Any: plist values are heterogeneous
        FLWV_KEY_ICON_SIZE: float(gallery_view.icon_size),
        FLWV_KEY_SHOW_ICON_PREVIEW: gallery_view.show_icon_preview,
    }
    return _dumps(data)


def decode_flwv(blob: bytes) -> GalleryView:
    """Decode a binary plist blob into a GalleryView model."""
    data = _loads(blob)
    icon_size_raw = int(data.get(FLWV_KEY_ICON_SIZE, 96))
    # Clamp to model bounds [48, 512]
    icon_size = max(48, min(512, icon_size_raw))
    return GalleryView(
        icon_size=icon_size,
        show_icon_preview=bool(data.get(FLWV_KEY_SHOW_ICON_PREVIEW, True)),
    )


# ---------------------------------------------------------------------------
# bwsp (browser window properties)
# ---------------------------------------------------------------------------


def encode_bwsp(window: Window) -> bytes:
    """Encode a Window into a binary plist blob (bwsp format)."""
    data: dict[str, Any] = {  # Any: plist values are heterogeneous
        BWSP_KEY_SHOW_SIDEBAR: window.show_sidebar,
        BWSP_KEY_SHOW_TOOLBAR: window.show_toolbar,
        BWSP_KEY_SHOW_PATHBAR: window.show_path_bar,
        BWSP_KEY_SHOW_STATUSBAR: window.show_status_bar,
        BWSP_KEY_SIDEBAR_WIDTH: window.sidebar_width,
    }
    return _dumps(data)


def decode_bwsp(blob: bytes) -> Window:
    """Decode a binary plist blob into a Window model."""
    data = _loads(blob)
    sidebar_width_raw = int(data.get(BWSP_KEY_SIDEBAR_WIDTH, 200))
    sidebar_width = max(0, min(800, sidebar_width_raw))
    return Window(
        sidebar_width=sidebar_width,
        show_sidebar=bool(data.get(BWSP_KEY_SHOW_SIDEBAR, True)),
        show_toolbar=bool(data.get(BWSP_KEY_SHOW_TOOLBAR, True)),
        show_path_bar=bool(data.get(BWSP_KEY_SHOW_PATHBAR, True)),
        show_status_bar=bool(data.get(BWSP_KEY_SHOW_STATUSBAR, True)),
    )
