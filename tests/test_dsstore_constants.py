"""Tests for finderconf.dsstore.constants — bidirectional maps and enum coverage."""

from __future__ import annotations

from finderconf.core.profile import ArrangeBy, ColumnId, ViewMode
from finderconf.dsstore.constants import (
    ARRANGE_BY_TO_PLIST,
    COLUMN_ID_TO_PLIST,
    PLIST_TO_ARRANGE_BY,
    PLIST_TO_COLUMN_ID,
    VIEW_MODE_TO_VSTL_CODE,
    VSTL_CODE_COLUMN,
    VSTL_CODE_GALLERY,
    VSTL_CODE_ICON,
    VSTL_CODE_LIST,
    VSTL_CODE_TO_VIEW_MODE,
)


class TestVstlMaps:
    def test_vstl_code_to_view_mode_has_all_modes(self) -> None:
        for mode in ViewMode:
            assert mode in VIEW_MODE_TO_VSTL_CODE, f"Missing vstl code for {mode!r}"

    def test_vstl_code_to_view_mode_inverse(self) -> None:
        for code, mode in VSTL_CODE_TO_VIEW_MODE.items():
            assert VIEW_MODE_TO_VSTL_CODE[mode] == code, f"Inverse mapping broken for {mode!r}"

    def test_view_mode_to_vstl_code_inverse(self) -> None:
        for mode, code in VIEW_MODE_TO_VSTL_CODE.items():
            assert VSTL_CODE_TO_VIEW_MODE[code] == mode, f"Inverse mapping broken for {code!r}"

    def test_no_duplicate_vstl_codes(self) -> None:
        codes = list(VSTL_CODE_TO_VIEW_MODE.keys())
        assert len(codes) == len(set(codes)), "Duplicate vstl codes"

    def test_no_duplicate_view_modes_in_vstl_map(self) -> None:
        modes = list(VSTL_CODE_TO_VIEW_MODE.values())
        assert len(modes) == len(set(modes)), "Duplicate view modes in vstl map"

    def test_known_codes(self) -> None:
        assert VSTL_CODE_TO_VIEW_MODE[VSTL_CODE_LIST] == ViewMode.LIST
        assert VSTL_CODE_TO_VIEW_MODE[VSTL_CODE_ICON] == ViewMode.ICON
        assert VSTL_CODE_TO_VIEW_MODE[VSTL_CODE_COLUMN] == ViewMode.COLUMN
        assert VSTL_CODE_TO_VIEW_MODE[VSTL_CODE_GALLERY] == ViewMode.GALLERY

    def test_vstl_code_gallery_is_flwv(self) -> None:
        # Spec: gallery code is Flwv (NOT glyv — that was the old incorrect value)
        assert VSTL_CODE_GALLERY == b"Flwv"

    def test_vstl_code_list_is_nlsv(self) -> None:
        assert VSTL_CODE_LIST == b"Nlsv"

    def test_vstl_code_icon_is_icnv(self) -> None:
        assert VSTL_CODE_ICON == b"icnv"

    def test_vstl_code_column_is_clmv(self) -> None:
        assert VSTL_CODE_COLUMN == b"clmv"


class TestColumnIdMaps:
    def test_all_column_ids_have_plist_strings(self) -> None:
        for col_id in ColumnId:
            assert col_id in COLUMN_ID_TO_PLIST, f"Missing plist string for {col_id!r}"

    def test_column_id_to_plist_inverse(self) -> None:
        for col_id, plist_str in COLUMN_ID_TO_PLIST.items():
            assert PLIST_TO_COLUMN_ID[plist_str] == col_id, f"Inverse broken for {col_id!r}"

    def test_plist_to_column_id_inverse(self) -> None:
        for plist_str, col_id in PLIST_TO_COLUMN_ID.items():
            assert COLUMN_ID_TO_PLIST[col_id] == plist_str, f"Inverse broken for {plist_str!r}"

    def test_no_duplicate_plist_strings(self) -> None:
        values = list(COLUMN_ID_TO_PLIST.values())
        assert len(values) == len(set(values)), "Duplicate plist strings in COLUMN_ID_TO_PLIST"

    def test_coverage_count(self) -> None:
        assert len(COLUMN_ID_TO_PLIST) == len(list(ColumnId))


class TestArrangeByMaps:
    def test_all_arrange_by_values_have_plist_strings(self) -> None:
        for val in ArrangeBy:
            assert val in ARRANGE_BY_TO_PLIST, f"Missing plist string for {val!r}"

    def test_arrange_by_to_plist_inverse(self) -> None:
        for val, plist_str in ARRANGE_BY_TO_PLIST.items():
            assert PLIST_TO_ARRANGE_BY[plist_str] == val, f"Inverse broken for {val!r}"

    def test_no_duplicate_plist_arrange_strings(self) -> None:
        values = list(ARRANGE_BY_TO_PLIST.values())
        assert len(values) == len(set(values)), "Duplicate plist strings in ARRANGE_BY_TO_PLIST"
