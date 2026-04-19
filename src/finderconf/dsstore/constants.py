"""Pure constants and enum mappings for .DS_Store record types and plist keys."""

from __future__ import annotations

from typing import Final

from finderconf.core.profile import ArrangeBy, ColumnId, ViewMode

# .DS_Store record type codes (4-byte codes stored in each record)
VSTL: Final = "vstl"  # view style (top-level, type=type)
ICVP: Final = "icvp"  # icon view properties (binary plist blob)
LSVP: Final = "lsvp"  # list view properties, array form (legacy)
LSVP_MODERN: Final = "lsvP"  # list view properties, dict form (modern, preferred for write)
LSVO: Final = "lsvo"  # legacy list view options (pre-10.6, parse-only)
CLMV: Final = "clmv"  # column view properties (binary plist blob)
FLWV: Final = "Flwv"  # gallery/coverflow view properties (binary plist blob)
BWSP: Final = "bwsp"  # browser window properties (binary plist blob)

# vstl blob codes — 4-byte type values written inside vstl records
VSTL_CODE_LIST: Final = b"Nlsv"
VSTL_CODE_ICON: Final = b"icnv"
VSTL_CODE_COLUMN: Final = b"clmv"
VSTL_CODE_GALLERY: Final = b"Flwv"

VSTL_CODE_TO_VIEW_MODE: Final[dict[bytes, ViewMode]] = {
    VSTL_CODE_LIST: ViewMode.LIST,
    VSTL_CODE_ICON: ViewMode.ICON,
    VSTL_CODE_COLUMN: ViewMode.COLUMN,
    VSTL_CODE_GALLERY: ViewMode.GALLERY,
}
VIEW_MODE_TO_VSTL_CODE: Final[dict[ViewMode, bytes]] = {
    v: k for k, v in VSTL_CODE_TO_VIEW_MODE.items()
}

# icvp plist keys
ICVP_KEY_ARRANGE_BY: Final = "arrangeBy"
ICVP_KEY_ICON_SIZE: Final = "iconSize"
ICVP_KEY_TEXT_SIZE: Final = "textSize"
ICVP_KEY_SHOW_ICON_PREVIEW: Final = "showIconPreview"
ICVP_KEY_SHOW_ITEM_INFO: Final = "showItemInfo"
ICVP_KEY_LABEL_ON_BOTTOM: Final = "labelOnBottom"
ICVP_KEY_CALCULATE_ALL_SIZES: Final = "calculateAllSizes"
ICVP_KEY_BACKGROUND_TYPE: Final = "backgroundType"
ICVP_KEY_BACKGROUND_COLOR_RED: Final = "backgroundColorRed"
ICVP_KEY_BACKGROUND_COLOR_GREEN: Final = "backgroundColorGreen"
ICVP_KEY_BACKGROUND_COLOR_BLUE: Final = "backgroundColorBlue"
ICVP_KEY_VIEW_OPTIONS_VERSION: Final = "viewOptionsVersion"

# Arrange-by values as seen in plist (camelCase strings)
ARRANGE_BY_TO_PLIST: Final[dict[ArrangeBy, str]] = {
    ArrangeBy.NONE: "none",
    ArrangeBy.NAME: "name",
    ArrangeBy.DATE_MODIFIED: "dateModified",
    ArrangeBy.DATE_CREATED: "dateCreated",
    ArrangeBy.DATE_LAST_OPENED: "dateLastOpened",
    ArrangeBy.SIZE: "size",
    ArrangeBy.KIND: "kind",
    ArrangeBy.LABEL: "label",
}
PLIST_TO_ARRANGE_BY: Final[dict[str, ArrangeBy]] = {v: k for k, v in ARRANGE_BY_TO_PLIST.items()}

# Background type mapping: icvp stores an int (0=default, 1=color, 2=picture)
BACKGROUND_TYPE_DEFAULT: Final = 0
BACKGROUND_TYPE_COLOR: Final = 1
BACKGROUND_TYPE_PICTURE: Final = 2

# lsvP columns dict keys (in the dict-form list view)
LSVP_COLUMN_KEY_VISIBLE: Final = "visible"
LSVP_COLUMN_KEY_WIDTH: Final = "width"
LSVP_COLUMN_KEY_ASCENDING: Final = "ascending"
LSVP_COLUMN_KEY_INDEX: Final = "index"
LSVP_COLUMN_KEY_IDENTIFIER: Final = "identifier"  # when present in some macOS versions

# ColumnId plist identifier mapping (both directions)
COLUMN_ID_TO_PLIST: Final[dict[ColumnId, str]] = {
    ColumnId.NAME: "name",
    ColumnId.DATE_MODIFIED: "dateModified",
    ColumnId.DATE_CREATED: "dateCreated",
    ColumnId.DATE_LAST_OPENED: "dateLastOpened",
    ColumnId.DATE_ADDED: "dateAdded",
    ColumnId.SIZE: "size",
    ColumnId.KIND: "kind",
    ColumnId.LABEL: "label",
    ColumnId.VERSION: "version",
    ColumnId.COMMENTS: "comments",
}
PLIST_TO_COLUMN_ID: Final[dict[str, ColumnId]] = {v: k for k, v in COLUMN_ID_TO_PLIST.items()}

# bwsp keys
BWSP_KEY_SHOW_SIDEBAR: Final = "ShowSidebar"
BWSP_KEY_SHOW_TOOLBAR: Final = "ShowToolbar"
BWSP_KEY_SHOW_PATHBAR: Final = "ShowPathbar"
BWSP_KEY_SHOW_STATUSBAR: Final = "ShowStatusBar"
BWSP_KEY_SIDEBAR_WIDTH: Final = "SidebarWidth"
BWSP_KEY_WINDOW_BOUNDS: Final = "WindowBounds"

# clmv plist keys
CLMV_KEY_FONT_SIZE: Final = "fontSize"
CLMV_KEY_SHOW_ICONS: Final = "showIcons"
CLMV_KEY_SHOW_ICON_PREVIEW: Final = "showIconPreview"
CLMV_KEY_SHOW_PREVIEW_COLUMN: Final = "showPreviewColumn"

# Flwv (gallery) plist keys
FLWV_KEY_ICON_SIZE: Final = "iconSize"
FLWV_KEY_SHOW_ICON_PREVIEW: Final = "showIconPreview"
