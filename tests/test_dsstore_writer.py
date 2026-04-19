"""Tests for finderconf.dsstore.writer — Profile → .DS_Store write path."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import pytest

from finderconf.core.profile import (
    ArrangeBy,
    BackgroundType,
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
from finderconf.dsstore.reader import read_dsstore
from finderconf.dsstore.writer import WriterError, update_dsstore, write_dsstore

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def _meta(name: str = "test") -> Meta:
    now = datetime(2026, 4, 19, 12, 0, 0, tzinfo=UTC)
    return Meta(name=name, created_at=now, updated_at=now)


def _list_profile() -> Profile:
    return Profile(
        meta=_meta("list-test"),
        view=View(mode=ViewMode.LIST),
        list_view=ListView(
            icon_size=16,
            text_size=13,
            sort_column=ColumnId.DATE_MODIFIED,
            sort_ascending=False,
            columns=[
                ListViewColumn(id=ColumnId.NAME, visible=True, width=300),
                ListViewColumn(id=ColumnId.DATE_MODIFIED, visible=True, width=180),
                ListViewColumn(id=ColumnId.SIZE, visible=True, width=100),
            ],
        ),
        window=Window(sidebar_width=200),
    )


def _icon_profile() -> Profile:
    return Profile(
        meta=_meta("icon-test"),
        view=View(mode=ViewMode.ICON),
        icon_view=IconView(
            icon_size=64,
            arrange_by=ArrangeBy.NAME,
            background=BackgroundType.DEFAULT,
        ),
    )


def _column_profile() -> Profile:
    return Profile(
        meta=_meta("column-test"),
        view=View(mode=ViewMode.COLUMN),
        column_view=ColumnView(font_size=12, show_icons=True, show_preview_column=True),
    )


def _gallery_profile() -> Profile:
    return Profile(
        meta=_meta("gallery-test"),
        view=View(mode=ViewMode.GALLERY),
        gallery_view=GalleryView(icon_size=128, show_icon_preview=True),
    )


def _full_profile() -> Profile:
    return Profile(
        meta=_meta("full-test"),
        view=View(mode=ViewMode.LIST),
        icon_view=IconView(
            icon_size=48,
            arrange_by=ArrangeBy.KIND,
            background=BackgroundType.DEFAULT,
        ),
        list_view=ListView(
            icon_size=16,
            text_size=13,
            sort_column=ColumnId.NAME,
            sort_ascending=True,
            columns=[
                ListViewColumn(id=ColumnId.NAME, visible=True, width=250),
                ListViewColumn(id=ColumnId.SIZE, visible=True, width=80),
            ],
        ),
        column_view=ColumnView(font_size=12, show_preview_column=True),
        gallery_view=GalleryView(icon_size=96),
        window=Window(sidebar_width=180, show_path_bar=True),
    )


# ---------------------------------------------------------------------------
# Full profile round-trip
# ---------------------------------------------------------------------------


class TestWriteDsstoreRoundTrip:
    def test_full_profile_round_trip(self, tmp_path: Path) -> None:
        """Write a full profile, read back, assert all sections match."""
        profile = _full_profile()
        ds_path = tmp_path / ".DS_Store"

        write_dsstore(ds_path, profile)
        assert ds_path.exists()

        snapshot = read_dsstore(ds_path)

        # view
        assert snapshot.view is not None
        assert snapshot.view.mode == ViewMode.LIST

        # icon_view
        assert snapshot.icon_view is not None
        assert snapshot.icon_view.icon_size == 48
        assert snapshot.icon_view.arrange_by == ArrangeBy.KIND

        # list_view
        assert snapshot.list_view is not None
        assert snapshot.list_view.sort_column == ColumnId.NAME
        assert snapshot.list_view.sort_ascending is True
        assert len(snapshot.list_view.columns) == 2
        assert snapshot.list_view.columns[0].id == ColumnId.NAME
        assert snapshot.list_view.columns[0].width == 250

        # column_view
        assert snapshot.column_view is not None
        assert snapshot.column_view.font_size == 12
        assert snapshot.column_view.show_preview_column is True

        # gallery_view
        assert snapshot.gallery_view is not None
        assert snapshot.gallery_view.icon_size == 96

        # window
        assert snapshot.window is not None
        assert snapshot.window.sidebar_width == 180

    def test_file_mode_is_0644(self, tmp_path: Path) -> None:
        ds_path = tmp_path / ".DS_Store"
        write_dsstore(ds_path, _list_profile())
        mode = os.stat(ds_path).st_mode & 0o777
        assert mode == 0o644


# ---------------------------------------------------------------------------
# Individual section isolation
# ---------------------------------------------------------------------------


class TestSectionIsolation:
    def test_only_view(self, tmp_path: Path) -> None:
        profile = Profile(meta=_meta(), view=View(mode=ViewMode.ICON))
        ds_path = tmp_path / ".DS_Store"
        write_dsstore(ds_path, profile)
        snapshot = read_dsstore(ds_path)
        assert snapshot.view is not None
        assert snapshot.view.mode == ViewMode.ICON
        assert snapshot.icon_view is None
        assert snapshot.list_view is None
        assert snapshot.column_view is None
        assert snapshot.gallery_view is None
        assert snapshot.window is None

    def test_only_icon_view(self, tmp_path: Path) -> None:
        profile = Profile(
            meta=_meta(),
            icon_view=IconView(icon_size=32, background=BackgroundType.DEFAULT),
        )
        ds_path = tmp_path / ".DS_Store"
        write_dsstore(ds_path, profile)
        snapshot = read_dsstore(ds_path)
        assert snapshot.icon_view is not None
        assert snapshot.icon_view.icon_size == 32
        assert snapshot.view is None

    def test_only_list_view(self, tmp_path: Path) -> None:
        profile = Profile(
            meta=_meta(),
            list_view=ListView(
                sort_column=ColumnId.SIZE,
                sort_ascending=True,
                columns=[ListViewColumn(id=ColumnId.NAME, visible=True, width=200)],
            ),
        )
        ds_path = tmp_path / ".DS_Store"
        write_dsstore(ds_path, profile)
        snapshot = read_dsstore(ds_path)
        assert snapshot.list_view is not None
        assert snapshot.list_view.sort_column == ColumnId.SIZE
        assert snapshot.view is None

    def test_only_column_view(self, tmp_path: Path) -> None:
        profile = Profile(
            meta=_meta(),
            column_view=ColumnView(font_size=14, show_preview_column=False),
        )
        ds_path = tmp_path / ".DS_Store"
        write_dsstore(ds_path, profile)
        snapshot = read_dsstore(ds_path)
        assert snapshot.column_view is not None
        assert snapshot.column_view.font_size == 14
        assert snapshot.column_view.show_preview_column is False

    def test_only_gallery_view(self, tmp_path: Path) -> None:
        profile = Profile(
            meta=_meta(),
            gallery_view=GalleryView(icon_size=128),
        )
        ds_path = tmp_path / ".DS_Store"
        write_dsstore(ds_path, profile)
        snapshot = read_dsstore(ds_path)
        assert snapshot.gallery_view is not None
        assert snapshot.gallery_view.icon_size == 128

    def test_only_window(self, tmp_path: Path) -> None:
        profile = Profile(
            meta=_meta(),
            window=Window(sidebar_width=250, show_path_bar=False),
        )
        ds_path = tmp_path / ".DS_Store"
        write_dsstore(ds_path, profile)
        snapshot = read_dsstore(ds_path)
        assert snapshot.window is not None
        assert snapshot.window.sidebar_width == 250
        assert snapshot.window.show_path_bar is False


# ---------------------------------------------------------------------------
# All four ViewMode values
# ---------------------------------------------------------------------------


class TestAllViewModes:
    @pytest.mark.parametrize(
        "mode,profile_fn",
        [
            (ViewMode.LIST, _list_profile),
            (ViewMode.ICON, _icon_profile),
            (ViewMode.COLUMN, _column_profile),
            (ViewMode.GALLERY, _gallery_profile),
        ],
    )
    def test_view_mode_round_trips(
        self, tmp_path: Path, mode: ViewMode, profile_fn: object
    ) -> None:
        assert callable(profile_fn)
        profile = profile_fn()  # type: ignore[operator]  # profile_fn is always callable
        ds_path = tmp_path / ".DS_Store"
        write_dsstore(ds_path, profile)
        snapshot = read_dsstore(ds_path)
        assert snapshot.view is not None
        assert snapshot.view.mode == mode


# ---------------------------------------------------------------------------
# Atomic write behaviour
# ---------------------------------------------------------------------------


class TestAtomicWrite:
    def test_original_unchanged_when_replace_raises(self, tmp_path: Path) -> None:
        """If os.replace raises, the original file must remain untouched."""
        ds_path = tmp_path / ".DS_Store"
        original_content = b"original"
        ds_path.write_bytes(original_content)

        with (
            patch("os.replace", side_effect=OSError("simulated failure")),
            pytest.raises(WriterError),
        ):
            write_dsstore(ds_path, _list_profile())

        # Original file content must be unchanged
        assert ds_path.read_bytes() == original_content

    def test_no_file_created_when_replace_raises_and_no_original(self, tmp_path: Path) -> None:
        """If no original file existed and os.replace raises, no file should appear."""
        ds_path = tmp_path / ".DS_Store"
        assert not ds_path.exists()

        with (
            patch("os.replace", side_effect=OSError("simulated failure")),
            pytest.raises(WriterError),
        ):
            write_dsstore(ds_path, _list_profile())

        assert not ds_path.exists()


# ---------------------------------------------------------------------------
# Error paths
# ---------------------------------------------------------------------------


class TestWriterErrors:
    def test_nonexistent_parent_raises(self, tmp_path: Path) -> None:
        ds_path = tmp_path / "nonexistent_dir" / ".DS_Store"
        with pytest.raises(WriterError, match="Parent directory"):
            write_dsstore(ds_path, _list_profile())


# ---------------------------------------------------------------------------
# update_dsstore
# ---------------------------------------------------------------------------


class TestUpdateDsstore:
    def test_update_overwrites_existing(self, tmp_path: Path) -> None:
        """update_dsstore on an existing file replaces it (v1 simple behaviour)."""
        ds_path = tmp_path / ".DS_Store"

        # Write initial profile with LIST view
        initial = Profile(meta=_meta(), view=View(mode=ViewMode.LIST))
        write_dsstore(ds_path, initial)
        snapshot_before = read_dsstore(ds_path)
        assert snapshot_before.view is not None
        assert snapshot_before.view.mode == ViewMode.LIST

        # Update with ICON view
        updated = Profile(
            meta=_meta(),
            view=View(mode=ViewMode.ICON),
            icon_view=IconView(icon_size=64, background=BackgroundType.DEFAULT),
        )
        update_dsstore(ds_path, updated)
        snapshot_after = read_dsstore(ds_path)
        assert snapshot_after.view is not None
        assert snapshot_after.view.mode == ViewMode.ICON
        assert snapshot_after.icon_view is not None

    def test_update_creates_if_not_exists(self, tmp_path: Path) -> None:
        ds_path = tmp_path / ".DS_Store"
        assert not ds_path.exists()
        profile = Profile(meta=_meta(), view=View(mode=ViewMode.COLUMN))
        update_dsstore(ds_path, profile)
        assert ds_path.exists()
        snapshot = read_dsstore(ds_path)
        assert snapshot.view is not None
        assert snapshot.view.mode == ViewMode.COLUMN
