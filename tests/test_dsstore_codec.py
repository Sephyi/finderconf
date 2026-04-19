"""Round-trip tests for finderconf.dsstore.codec."""

from __future__ import annotations

import plistlib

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
    View,
    ViewMode,
    Window,
)
from finderconf.dsstore.codec import (
    CodecError,
    decode_bwsp,
    decode_clmv,
    decode_flwv,
    decode_icvp,
    decode_lsvp_legacy,
    decode_lsvp_modern,
    decode_vstl,
    encode_bwsp,
    encode_clmv,
    encode_flwv,
    encode_icvp,
    encode_lsvp_modern,
    encode_vstl,
)
from finderconf.dsstore.constants import VSTL_CODE_GALLERY, VSTL_CODE_LIST


class TestVstlCodec:
    def test_roundtrip_list(self) -> None:
        view = View(mode=ViewMode.LIST)
        assert decode_vstl(encode_vstl(view)) == view

    def test_roundtrip_icon(self) -> None:
        view = View(mode=ViewMode.ICON)
        assert decode_vstl(encode_vstl(view)) == view

    def test_roundtrip_column(self) -> None:
        view = View(mode=ViewMode.COLUMN)
        assert decode_vstl(encode_vstl(view)) == view

    def test_roundtrip_gallery(self) -> None:
        view = View(mode=ViewMode.GALLERY)
        assert decode_vstl(encode_vstl(view)) == view

    def test_all_modes_roundtrip(self) -> None:
        for mode in ViewMode:
            view = View(mode=mode)
            assert decode_vstl(encode_vstl(view)).mode == mode

    def test_encode_list_is_nlsv(self) -> None:
        assert encode_vstl(View(mode=ViewMode.LIST)) == VSTL_CODE_LIST

    def test_encode_gallery_is_flwv(self) -> None:
        assert encode_vstl(View(mode=ViewMode.GALLERY)) == VSTL_CODE_GALLERY

    def test_decode_unknown_raises(self) -> None:
        with pytest.raises(CodecError):
            decode_vstl(b"????")


class TestIcvpCodec:
    def test_roundtrip_default_background(self) -> None:
        icon_view = IconView()
        decoded = decode_icvp(encode_icvp(icon_view))
        assert decoded == icon_view

    def test_roundtrip_color_background(self) -> None:
        icon_view = IconView(
            background=BackgroundType.COLOR,
            background_color=(0.5, 0.25, 0.75),
        )
        decoded = decode_icvp(encode_icvp(icon_view))
        assert decoded.background == BackgroundType.COLOR
        assert decoded.background_color is not None
        r, g, b = decoded.background_color
        assert abs(r - 0.5) < 1e-6
        assert abs(g - 0.25) < 1e-6
        assert abs(b - 0.75) < 1e-6

    def test_default_background_omits_color_keys(self) -> None:
        blob = encode_icvp(IconView(background=BackgroundType.DEFAULT))
        data = plistlib.loads(blob)
        assert "backgroundColorRed" not in data
        assert "backgroundColorGreen" not in data
        assert "backgroundColorBlue" not in data

    def test_color_background_includes_color_keys(self) -> None:
        icon_view = IconView(
            background=BackgroundType.COLOR,
            background_color=(1.0, 0.0, 0.5),
        )
        blob = encode_icvp(icon_view)
        data = plistlib.loads(blob)
        assert "backgroundColorRed" in data
        assert data["backgroundType"] == 1

    def test_picture_background_roundtrip(self) -> None:
        icon_view = IconView(background=BackgroundType.PICTURE)
        decoded = decode_icvp(encode_icvp(icon_view))
        assert decoded.background == BackgroundType.PICTURE
        assert decoded.background_color is None

    def test_roundtrip_arrange_by_name(self) -> None:
        icon_view = IconView(arrange_by=ArrangeBy.NAME)
        decoded = decode_icvp(encode_icvp(icon_view))
        assert decoded.arrange_by == ArrangeBy.NAME

    def test_roundtrip_all_fields(self) -> None:
        icon_view = IconView(
            icon_size=96,
            text_size=14,
            label_on_bottom=False,
            show_icon_preview=False,
            show_item_info=True,
            arrange_by=ArrangeBy.KIND,
            calculate_all_sizes=True,
            background=BackgroundType.DEFAULT,
        )
        assert decode_icvp(encode_icvp(icon_view)) == icon_view

    def test_decode_tolerates_missing_optional_keys(self) -> None:
        # Minimal plist with only version
        blob = plistlib.dumps({"viewOptionsVersion": 1}, fmt=plistlib.FMT_BINARY)
        decoded = decode_icvp(blob)
        assert decoded.icon_size == 64  # default
        assert decoded.background == BackgroundType.DEFAULT

    def test_decode_unknown_arrange_by_falls_back(self) -> None:
        blob = plistlib.dumps(
            {"viewOptionsVersion": 1, "arrangeBy": "unknownValue"},
            fmt=plistlib.FMT_BINARY,
        )
        decoded = decode_icvp(blob)
        assert decoded.arrange_by == ArrangeBy.NONE


class TestLsvpModernCodec:
    def test_roundtrip_empty_columns(self) -> None:
        lv = ListView(columns=[])
        decoded = decode_lsvp_modern(encode_lsvp_modern(lv))
        assert decoded.columns == []

    def test_roundtrip_with_columns(self) -> None:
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
            ],
        )
        decoded = decode_lsvp_modern(encode_lsvp_modern(lv))
        assert decoded == lv

    def test_roundtrip_all_ten_column_ids(self) -> None:
        columns = [ListViewColumn(id=col_id, visible=True, width=120) for col_id in ColumnId]
        lv = ListView(columns=columns)
        decoded = decode_lsvp_modern(encode_lsvp_modern(lv))
        decoded_ids = [c.id for c in decoded.columns]
        original_ids = [c.id for c in columns]
        assert decoded_ids == original_ids

    def test_column_order_preserved(self) -> None:
        lv = ListView(
            columns=[
                ListViewColumn(id=ColumnId.SIZE, visible=True, width=80),
                ListViewColumn(id=ColumnId.KIND, visible=True, width=90),
                ListViewColumn(id=ColumnId.NAME, visible=True, width=200),
            ]
        )
        decoded = decode_lsvp_modern(encode_lsvp_modern(lv))
        assert [c.id for c in decoded.columns] == [ColumnId.SIZE, ColumnId.KIND, ColumnId.NAME]

    def test_roundtrip_sort_ascending_false(self) -> None:
        lv = ListView(sort_column=ColumnId.SIZE, sort_ascending=False)
        decoded = decode_lsvp_modern(encode_lsvp_modern(lv))
        assert decoded.sort_ascending is False
        assert decoded.sort_column == ColumnId.SIZE


class TestLsvpLegacyDecode:
    """Tests for the legacy lsvp array form (read-only)."""

    def _make_legacy_blob(self, columns: list[dict]) -> bytes:
        """Build a legacy lsvp blob from a list of column dicts."""
        return plistlib.dumps(columns, fmt=plistlib.FMT_BINARY)

    def test_decode_simple_legacy(self) -> None:
        data = [
            {"name": {"visible": True, "width": 200, "ascending": True}},
            {"dateModified": {"visible": True, "width": 150}},
        ]
        blob = self._make_legacy_blob(data)
        decoded = decode_lsvp_legacy(blob)
        assert len(decoded.columns) == 2
        assert decoded.columns[0].id == ColumnId.NAME
        assert decoded.columns[0].width == 200
        assert decoded.columns[1].id == ColumnId.DATE_MODIFIED

    def test_legacy_sort_column_from_ascending_key(self) -> None:
        data = [
            {"name": {"visible": True, "width": 200, "ascending": False}},
            {"size": {"visible": True, "width": 80}},
        ]
        blob = self._make_legacy_blob(data)
        decoded = decode_lsvp_legacy(blob)
        assert decoded.sort_column == ColumnId.NAME
        assert decoded.sort_ascending is False

    def test_legacy_and_modern_same_logical_data(self) -> None:
        """Legacy and modern decode should produce equivalent ListViews for same data."""
        # Build matching logical data
        legacy_data = [
            {"name": {"visible": True, "width": 200, "ascending": True}},
            {"size": {"visible": True, "width": 80}},
        ]
        legacy_blob = self._make_legacy_blob(legacy_data)
        legacy_decoded = decode_lsvp_legacy(legacy_blob)

        modern_lv = ListView(
            sort_column=ColumnId.NAME,
            sort_ascending=True,
            columns=[
                ListViewColumn(id=ColumnId.NAME, visible=True, width=200),
                ListViewColumn(id=ColumnId.SIZE, visible=True, width=80),
            ],
        )
        modern_blob = encode_lsvp_modern(modern_lv)
        modern_decoded = decode_lsvp_modern(modern_blob)

        assert legacy_decoded.sort_column == modern_decoded.sort_column
        assert legacy_decoded.sort_ascending == modern_decoded.sort_ascending
        assert len(legacy_decoded.columns) == len(modern_decoded.columns)
        for lc, mc in zip(legacy_decoded.columns, modern_decoded.columns, strict=True):
            assert lc.id == mc.id
            assert lc.visible == mc.visible
            assert lc.width == mc.width

    def test_legacy_skips_unknown_column_ids(self) -> None:
        data = [
            {"name": {"visible": True, "width": 200}},
            {"unknownColumn": {"visible": True, "width": 80}},
        ]
        blob = self._make_legacy_blob(data)
        decoded = decode_lsvp_legacy(blob)
        assert len(decoded.columns) == 1
        assert decoded.columns[0].id == ColumnId.NAME

    def test_legacy_non_list_input_returns_default(self) -> None:
        blob = plistlib.dumps({"foo": "bar"}, fmt=plistlib.FMT_BINARY)
        decoded = decode_lsvp_legacy(blob)
        assert decoded.columns == []


class TestClmvCodec:
    def test_roundtrip_defaults(self) -> None:
        cv = ColumnView()
        assert decode_clmv(encode_clmv(cv)) == cv

    def test_roundtrip_all_fields(self) -> None:
        cv = ColumnView(
            font_size=14,
            show_icons=False,
            show_icon_preview=False,
            show_preview_column=False,
        )
        assert decode_clmv(encode_clmv(cv)) == cv

    def test_decode_tolerates_missing_keys(self) -> None:
        blob = plistlib.dumps({}, fmt=plistlib.FMT_BINARY)
        decoded = decode_clmv(blob)
        assert decoded.font_size == 12  # default
        assert decoded.show_icons is True


class TestFlwvCodec:
    def test_roundtrip_defaults(self) -> None:
        gv = GalleryView()
        assert decode_flwv(encode_flwv(gv)) == gv

    def test_roundtrip_custom_size(self) -> None:
        gv = GalleryView(icon_size=200, show_icon_preview=False)
        assert decode_flwv(encode_flwv(gv)) == gv

    def test_decode_tolerates_missing_keys(self) -> None:
        blob = plistlib.dumps({}, fmt=plistlib.FMT_BINARY)
        decoded = decode_flwv(blob)
        assert decoded.icon_size == 96  # default
        assert decoded.show_icon_preview is True


class TestBwspCodec:
    def test_roundtrip_defaults(self) -> None:
        w = Window()
        assert decode_bwsp(encode_bwsp(w)) == w

    def test_roundtrip_all_fields(self) -> None:
        w = Window(
            sidebar_width=150,
            show_sidebar=False,
            show_toolbar=False,
            show_path_bar=False,
            show_status_bar=False,
        )
        assert decode_bwsp(encode_bwsp(w)) == w

    def test_decode_tolerates_missing_keys(self) -> None:
        blob = plistlib.dumps({}, fmt=plistlib.FMT_BINARY)
        decoded = decode_bwsp(blob)
        assert decoded.sidebar_width == 200  # default
        assert decoded.show_sidebar is True
