"""Shared fixtures for finderconf test suite."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from finderconf.core.profile import (
    ArrangeBy,
    BackgroundType,
    ColumnId,
    ColumnView,
    GalleryView,
    GlobalSection,
    IconView,
    ListView,
    ListViewColumn,
    Meta,
    NewWindowTarget,
    Profile,
    SearchScope,
    View,
    ViewMode,
    Window,
)


@pytest.fixture
def sample_profile_toml() -> str:
    """Return a valid TOML string with ALL sections filled."""
    return """\
[meta]
name = "full-profile"
description = "All sections populated"
created_at = "2026-04-19T12:00:00+00:00"
updated_at = "2026-04-19T12:00:00+00:00"
schema = 1

[view]
mode = "list"

[icon_view]
icon_size = 64
text_size = 12
label_on_bottom = true
show_icon_preview = true
show_item_info = false
arrange_by = "name"
calculate_all_sizes = false
background = "default"

[list_view]
icon_size = 16
text_size = 13
show_icon_preview = true
use_relative_dates = true
calculate_all_sizes = false
sort_column = "dateModified"
sort_ascending = false

[[list_view.columns]]
id = "name"
visible = true
width = 300

[[list_view.columns]]
id = "dateModified"
visible = true
width = 180

[[list_view.columns]]
id = "size"
visible = true
width = 100

[[list_view.columns]]
id = "kind"
visible = true
width = 120

[column_view]
font_size = 12
show_icons = true
show_icon_preview = true
show_preview_column = true

[gallery_view]
icon_size = 96
show_icon_preview = true

[window]
sidebar_width = 200
show_sidebar = true
show_toolbar = true
show_path_bar = true
show_status_bar = true

[global]
show_hidden_files = false
show_all_extensions = true
default_view_style = "list"
new_window_target = "home"
new_window_target_path = ""
default_search_scope = "current"
remove_trash_items_after_days = 30
show_warning_before_emptying_trash = true
show_warning_before_removing_from_icloud = true
keep_folders_on_top_in_windows = true
keep_folders_on_top_when_sorting = true
"""


@pytest.fixture
def minimal_profile() -> Profile:
    """Return a Profile instance with only meta populated."""
    return Profile(
        meta=Meta(
            name="minimal",
            created_at=datetime(2026, 4, 19, 12, 0, 0, tzinfo=UTC),
            updated_at=datetime(2026, 4, 19, 12, 0, 0, tzinfo=UTC),
        )
    )


@pytest.fixture
def full_profile() -> Profile:
    """Return a Profile instance with every section populated."""
    return Profile(
        meta=Meta(
            name="full-profile",
            description="All sections populated",
            created_at=datetime(2026, 4, 19, 12, 0, 0, tzinfo=UTC),
            updated_at=datetime(2026, 4, 19, 12, 0, 0, tzinfo=UTC),
        ),
        view=View(mode=ViewMode.LIST),
        icon_view=IconView(
            icon_size=64,
            text_size=12,
            label_on_bottom=True,
            show_icon_preview=True,
            show_item_info=False,
            arrange_by=ArrangeBy.NAME,
            calculate_all_sizes=False,
            background=BackgroundType.DEFAULT,
            background_color=None,
        ),
        list_view=ListView(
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
        ),
        column_view=ColumnView(
            font_size=12,
            show_icons=True,
            show_icon_preview=True,
            show_preview_column=True,
        ),
        gallery_view=GalleryView(icon_size=96, show_icon_preview=True),
        window=Window(
            sidebar_width=200,
            show_sidebar=True,
            show_toolbar=True,
            show_path_bar=True,
            show_status_bar=True,
        ),
        **{
            "global": GlobalSection(
                show_hidden_files=False,
                show_all_extensions=True,
                default_view_style=ViewMode.LIST,
                new_window_target=NewWindowTarget.HOME,
                new_window_target_path="",
                default_search_scope=SearchScope.CURRENT,
                remove_trash_items_after_days=30,
                show_warning_before_emptying_trash=True,
                show_warning_before_removing_from_icloud=True,
                keep_folders_on_top_in_windows=True,
                keep_folders_on_top_when_sorting=True,
            )
        },
    )
