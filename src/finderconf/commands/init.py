"""finderconf init — interactive wizard to create a new profile."""

from __future__ import annotations

import re
from datetime import UTC, datetime

import typer

from finderconf.core.profile import (
    ColumnId,
    ColumnView,
    GalleryView,
    IconView,
    ListView,
    ListViewColumn,
    Meta,
    Profile,
    View,
    ViewMode,
    Window,
)
from finderconf.storage.profile_store import ProfileExistsError, ProfileStore
from finderconf.ui import console, prompts

__all__ = ["register"]

_ALL_COLUMN_IDS = [c.value for c in ColumnId]

_DEFAULT_COLUMNS = ["name", "dateModified", "size", "kind"]


def register(app: typer.Typer) -> None:
    """Register the init command on app."""

    @app.command("init")
    def cmd() -> None:
        """Interactively create a new Finder view profile."""
        name = prompts.text(
            "Profile name",
            validate=lambda s: bool(s and re.match(r"^[a-zA-Z0-9_-]+$", s)),
        )
        description = prompts.text("Description (optional)")

        view_mode = prompts.select_enum("View mode", ViewMode, default=ViewMode.LIST)

        view = View(mode=view_mode)
        list_view: ListView | None = None
        icon_view: IconView | None = None
        column_view: ColumnView | None = None
        gallery_view: GalleryView | None = None
        window: Window | None = None

        if view_mode == ViewMode.LIST:
            list_view = _build_list_view()
        elif view_mode == ViewMode.ICON:
            icon_size = prompts.integer("Icon size", default=64, minimum=16, maximum=128)
            icon_view = IconView(icon_size=icon_size)
        elif view_mode == ViewMode.COLUMN:
            font_size = prompts.integer("Font size", default=12, minimum=10, maximum=16)
            column_view = ColumnView(font_size=font_size)
        elif view_mode == ViewMode.GALLERY:
            icon_size = prompts.integer("Gallery icon size", default=96, minimum=48, maximum=512)
            gallery_view = GalleryView(icon_size=icon_size)

        sidebar_width = prompts.integer("Sidebar width", default=200, minimum=0, maximum=800)
        window = Window(sidebar_width=sidebar_width)

        now = datetime.now(UTC)
        meta = Meta(name=name, description=description, created_at=now, updated_at=now)

        profile = Profile(
            meta=meta,
            view=view,
            icon_view=icon_view,
            list_view=list_view,
            column_view=column_view,
            gallery_view=gallery_view,
            window=window,
        )

        store = ProfileStore()
        overwrite = False
        if store.exists(name):
            overwrite = prompts.confirm(
                f"Profile {name!r} already exists. Overwrite?", default=False
            )
            if not overwrite:
                console.warn("Aborted.")
                raise typer.Exit(0)

        try:
            saved = store.save(name, profile, overwrite=overwrite)
        except ProfileExistsError as exc:
            console.fail(str(exc))
        except ValueError as exc:
            console.fail(str(exc))

        console.success(f"Profile {name!r} saved to {saved}")


def _build_list_view() -> ListView:
    """Interactive list view configuration sub-wizard."""
    visible_cols = prompts.multiselect(
        "Which columns should be visible?",
        choices=_ALL_COLUMN_IDS,
        defaults=_DEFAULT_COLUMNS,
    )
    if not visible_cols:
        visible_cols = list(_DEFAULT_COLUMNS)

    columns: list[ListViewColumn] = []
    for col_id in visible_cols:
        default_width = 300 if col_id == "name" else 120
        width = prompts.integer(
            f"  Width for '{col_id}' column",
            default=default_width,
            minimum=40,
            maximum=1200,
        )
        columns.append(ListViewColumn(id=ColumnId(col_id), visible=True, width=width))

    sort_choices = [c.value for c in ColumnId]
    sort_column_str = prompts.select(
        "Sort column", sort_choices, default=ColumnId.DATE_MODIFIED.value
    )
    sort_ascending = prompts.confirm("Sort ascending?", default=False)

    return ListView(
        sort_column=ColumnId(sort_column_str),
        sort_ascending=sort_ascending,
        columns=columns,
    )
