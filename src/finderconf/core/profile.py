"""Pydantic v2 models for finderconf profile schema."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator

__all__ = [
    "ArrangeBy",
    "BackgroundType",
    "ColumnId",
    "ColumnView",
    "GalleryView",
    "GlobalSection",
    "IconView",
    "ListView",
    "ListViewColumn",
    "Meta",
    "NewWindowTarget",
    "Profile",
    "SearchScope",
    "View",
    "ViewMode",
    "Window",
]


class ViewMode(StrEnum):
    """Finder view mode identifiers."""

    LIST = "list"
    ICON = "icon"
    COLUMN = "column"
    GALLERY = "gallery"


class ArrangeBy(StrEnum):
    """Icon view arrange-by options."""

    NONE = "none"
    NAME = "name"
    DATE_MODIFIED = "dateModified"
    DATE_CREATED = "dateCreated"
    DATE_LAST_OPENED = "dateLastOpened"
    SIZE = "size"
    KIND = "kind"
    LABEL = "label"


class ColumnId(StrEnum):
    """List view column identifiers."""

    NAME = "name"
    DATE_MODIFIED = "dateModified"
    DATE_CREATED = "dateCreated"
    DATE_LAST_OPENED = "dateLastOpened"
    DATE_ADDED = "dateAdded"
    SIZE = "size"
    KIND = "kind"
    LABEL = "label"
    VERSION = "version"
    COMMENTS = "comments"


class BackgroundType(StrEnum):
    """Icon view background type."""

    DEFAULT = "default"
    COLOR = "color"
    PICTURE = "picture"


class NewWindowTarget(StrEnum):
    """Target for new Finder windows."""

    HOME = "home"
    DESKTOP = "desktop"
    DOCUMENTS = "documents"
    ICLOUD = "icloud"
    RECENTS = "recents"
    CUSTOM = "custom"


class SearchScope(StrEnum):
    """Default Finder search scope."""

    CURRENT = "current"
    THIS_MAC = "this_mac"
    PREVIOUS = "previous"


class Meta(BaseModel):
    """Profile metadata section."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    name: str
    description: str = ""
    created_at: datetime
    updated_at: datetime
    schema_: int = Field(default=1, alias="schema")


class View(BaseModel):
    """Per-folder view mode section."""

    model_config = ConfigDict(extra="forbid")

    mode: ViewMode


class IconView(BaseModel):
    """Icon view configuration mapped to DS_Store icvp plist."""

    model_config = ConfigDict(extra="forbid")

    icon_size: int = Field(ge=16, le=128, default=64)
    text_size: int = Field(ge=10, le=16, default=12)
    label_on_bottom: bool = True
    show_icon_preview: bool = True
    show_item_info: bool = False
    arrange_by: ArrangeBy = ArrangeBy.NONE
    calculate_all_sizes: bool = False
    background: BackgroundType = BackgroundType.DEFAULT
    background_color: tuple[float, float, float] | None = None

    @model_validator(mode="after")
    def _validate_background_color(self) -> IconView:
        """Ensure background_color is set iff background == COLOR."""
        if self.background == BackgroundType.COLOR and self.background_color is None:
            raise ValueError("background_color is required when background='color'")
        if self.background != BackgroundType.COLOR and self.background_color is not None:
            raise ValueError("background_color must not be set when background is not 'color'")
        return self


class ListViewColumn(BaseModel):
    """A single column configuration in list view."""

    model_config = ConfigDict(extra="forbid")

    id: ColumnId
    visible: bool = True
    width: int = Field(ge=40, le=1200, default=120)


class ListView(BaseModel):
    """List view configuration mapped to DS_Store lsvP plist."""

    model_config = ConfigDict(extra="forbid")

    icon_size: int = Field(ge=16, le=32, default=16)
    text_size: int = Field(ge=10, le=16, default=13)
    show_icon_preview: bool = True
    use_relative_dates: bool = True
    calculate_all_sizes: bool = False
    sort_column: ColumnId = ColumnId.NAME
    sort_ascending: bool = True
    columns: list[ListViewColumn] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_unique_column_ids(self) -> ListView:
        """Reject duplicate column ids in columns list."""
        seen: set[str] = set()
        for col in self.columns:
            if col.id in seen:
                raise ValueError(f"Duplicate column id: {col.id!r}")
            seen.add(col.id)
        return self


class ColumnView(BaseModel):
    """Column view configuration mapped to DS_Store clmv plist."""

    model_config = ConfigDict(extra="forbid")

    font_size: int = Field(ge=10, le=16, default=12)
    show_icons: bool = True
    show_icon_preview: bool = True
    show_preview_column: bool = True


class GalleryView(BaseModel):
    """Gallery view configuration mapped to DS_Store Flwv plist."""

    model_config = ConfigDict(extra="forbid")

    icon_size: int = Field(ge=48, le=512, default=96)
    show_icon_preview: bool = True


class Window(BaseModel):
    """Window appearance configuration mapped to DS_Store bwsp plist."""

    model_config = ConfigDict(extra="forbid")

    sidebar_width: int = Field(ge=0, le=800, default=200)
    show_sidebar: bool = True
    show_toolbar: bool = True
    show_path_bar: bool = True
    show_status_bar: bool = True


class GlobalSection(BaseModel):
    """Global Finder preferences (com.apple.finder.plist)."""

    model_config = ConfigDict(extra="forbid")

    show_hidden_files: bool | None = None
    show_all_extensions: bool | None = None
    default_view_style: ViewMode | None = None
    new_window_target: NewWindowTarget | None = None
    new_window_target_path: str | None = None
    default_search_scope: SearchScope | None = None
    remove_trash_items_after_days: int | None = Field(default=None, ge=0, le=365)
    show_warning_before_emptying_trash: bool | None = None
    show_warning_before_removing_from_icloud: bool | None = None
    keep_folders_on_top_in_windows: bool | None = None
    keep_folders_on_top_when_sorting: bool | None = None


class Profile(BaseModel):
    """Top-level finderconf profile."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    meta: Meta
    view: View | None = None
    icon_view: IconView | None = None
    list_view: ListView | None = None
    column_view: ColumnView | None = None
    gallery_view: GalleryView | None = None
    window: Window | None = None
    global_: GlobalSection | None = Field(default=None, alias="global")
