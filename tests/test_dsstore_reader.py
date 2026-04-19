"""Tests for finderconf.dsstore.reader — reading fixture .DS_Store files."""

from __future__ import annotations

from pathlib import Path

import pytest

from finderconf.core.profile import ColumnId, ViewMode
from finderconf.dsstore.reader import ReaderError, read_dsstore

FIXTURES = Path(__file__).parent / "fixtures" / "DS_Stores"


def fixture(name: str) -> Path:
    return FIXTURES / name


class TestReadListViewStandard:
    def test_view_mode_is_list(self) -> None:
        snap = read_dsstore(fixture("list_view_standard.DS_Store"))
        assert snap.view is not None
        assert snap.view.mode == ViewMode.LIST

    def test_list_view_present(self) -> None:
        snap = read_dsstore(fixture("list_view_standard.DS_Store"))
        assert snap.list_view is not None

    def test_list_view_column_count(self) -> None:
        snap = read_dsstore(fixture("list_view_standard.DS_Store"))
        assert snap.list_view is not None
        assert len(snap.list_view.columns) == 4

    def test_list_view_sort_column(self) -> None:
        snap = read_dsstore(fixture("list_view_standard.DS_Store"))
        assert snap.list_view is not None
        assert snap.list_view.sort_column == ColumnId.DATE_MODIFIED

    def test_list_view_sort_ascending_false(self) -> None:
        snap = read_dsstore(fixture("list_view_standard.DS_Store"))
        assert snap.list_view is not None
        assert snap.list_view.sort_ascending is False

    def test_window_present(self) -> None:
        snap = read_dsstore(fixture("list_view_standard.DS_Store"))
        assert snap.window is not None

    def test_raw_keys_contains_vstl(self) -> None:
        snap = read_dsstore(fixture("list_view_standard.DS_Store"))
        assert "vstl" in snap.raw_keys

    def test_raw_keys_is_sorted(self) -> None:
        snap = read_dsstore(fixture("list_view_standard.DS_Store"))
        assert snap.raw_keys == tuple(sorted(snap.raw_keys))


class TestReadIconViewDefault:
    def test_view_mode_is_icon(self) -> None:
        snap = read_dsstore(fixture("icon_view_default.DS_Store"))
        assert snap.view is not None
        assert snap.view.mode == ViewMode.ICON

    def test_icon_view_present(self) -> None:
        snap = read_dsstore(fixture("icon_view_default.DS_Store"))
        assert snap.icon_view is not None

    def test_icon_view_size(self) -> None:
        snap = read_dsstore(fixture("icon_view_default.DS_Store"))
        assert snap.icon_view is not None
        assert snap.icon_view.icon_size == 64

    def test_no_list_view(self) -> None:
        snap = read_dsstore(fixture("icon_view_default.DS_Store"))
        assert snap.list_view is None


class TestReadColumnViewPreview:
    def test_view_mode_is_column(self) -> None:
        snap = read_dsstore(fixture("column_view_preview.DS_Store"))
        assert snap.view is not None
        assert snap.view.mode == ViewMode.COLUMN

    def test_column_view_present(self) -> None:
        snap = read_dsstore(fixture("column_view_preview.DS_Store"))
        assert snap.column_view is not None

    def test_column_view_preview_column_true(self) -> None:
        snap = read_dsstore(fixture("column_view_preview.DS_Store"))
        assert snap.column_view is not None
        assert snap.column_view.show_preview_column is True

    def test_window_present(self) -> None:
        snap = read_dsstore(fixture("column_view_preview.DS_Store"))
        assert snap.window is not None

    def test_window_show_status_bar_false(self) -> None:
        snap = read_dsstore(fixture("column_view_preview.DS_Store"))
        assert snap.window is not None
        assert snap.window.show_status_bar is False


class TestReadGalleryViewBasic:
    def test_view_mode_is_gallery(self) -> None:
        snap = read_dsstore(fixture("gallery_view_basic.DS_Store"))
        assert snap.view is not None
        assert snap.view.mode == ViewMode.GALLERY

    def test_gallery_view_present(self) -> None:
        snap = read_dsstore(fixture("gallery_view_basic.DS_Store"))
        assert snap.gallery_view is not None

    def test_gallery_view_icon_size(self) -> None:
        snap = read_dsstore(fixture("gallery_view_basic.DS_Store"))
        assert snap.gallery_view is not None
        assert snap.gallery_view.icon_size == 128


class TestReadMixedSettings:
    def test_view_mode_is_list(self) -> None:
        snap = read_dsstore(fixture("mixed_settings.DS_Store"))
        assert snap.view is not None
        assert snap.view.mode == ViewMode.LIST

    def test_list_view_present(self) -> None:
        snap = read_dsstore(fixture("mixed_settings.DS_Store"))
        assert snap.list_view is not None

    def test_icon_view_present(self) -> None:
        snap = read_dsstore(fixture("mixed_settings.DS_Store"))
        assert snap.icon_view is not None

    def test_gallery_view_present(self) -> None:
        snap = read_dsstore(fixture("mixed_settings.DS_Store"))
        assert snap.gallery_view is not None

    def test_window_present(self) -> None:
        snap = read_dsstore(fixture("mixed_settings.DS_Store"))
        assert snap.window is not None

    def test_list_view_columns(self) -> None:
        snap = read_dsstore(fixture("mixed_settings.DS_Store"))
        assert snap.list_view is not None
        assert len(snap.list_view.columns) == 2


class TestReadLegacyLsvpArray:
    def test_view_mode_is_list(self) -> None:
        snap = read_dsstore(fixture("legacy_lsvp_array.DS_Store"))
        assert snap.view is not None
        assert snap.view.mode == ViewMode.LIST

    def test_list_view_present(self) -> None:
        snap = read_dsstore(fixture("legacy_lsvp_array.DS_Store"))
        assert snap.list_view is not None

    def test_list_view_column_count(self) -> None:
        snap = read_dsstore(fixture("legacy_lsvp_array.DS_Store"))
        assert snap.list_view is not None
        assert len(snap.list_view.columns) == 3

    def test_first_column_is_name(self) -> None:
        snap = read_dsstore(fixture("legacy_lsvp_array.DS_Store"))
        assert snap.list_view is not None
        assert snap.list_view.columns[0].id == ColumnId.NAME

    def test_raw_keys_contains_lsvp(self) -> None:
        snap = read_dsstore(fixture("legacy_lsvp_array.DS_Store"))
        assert "lsvp" in snap.raw_keys


class TestReaderErrors:
    def test_missing_file_raises_reader_error(self) -> None:
        path = FIXTURES / "nonexistent.DS_Store"
        with pytest.raises(ReaderError) as exc_info:
            read_dsstore(path)
        assert str(path) in str(exc_info.value)

    def test_mangled_file_raises_reader_error(self, tmp_path: Path) -> None:
        bad = tmp_path / ".DS_Store"
        bad.write_bytes(b"\x00" * 32)  # not a valid DS_Store
        with pytest.raises(ReaderError):
            read_dsstore(bad)


class TestSnapshotToProfile:
    def test_snapshot_to_profile(self) -> None:
        from datetime import UTC, datetime

        from finderconf.core.profile import Meta
        from finderconf.dsstore.reader import snapshot_to_profile

        snap = read_dsstore(fixture("list_view_standard.DS_Store"))
        meta = Meta(
            name="test",
            created_at=datetime(2026, 4, 19, 12, 0, 0, tzinfo=UTC),
            updated_at=datetime(2026, 4, 19, 12, 0, 0, tzinfo=UTC),
        )
        profile = snapshot_to_profile(snap, meta)
        assert profile.meta.name == "test"
        assert profile.view is not None
        assert profile.view.mode == ViewMode.LIST
        assert profile.list_view is not None
