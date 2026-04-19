"""Tests for finderconf.core.diff — pure profile diff logic."""

from __future__ import annotations

from datetime import UTC, datetime

from finderconf.core.diff import (
    ChangeKind,
    changes_by_section,
    diff_profiles,
)
from finderconf.core.profile import (
    ColumnId,
    IconView,
    ListView,
    ListViewColumn,
    Meta,
    Profile,
    View,
    ViewMode,
    Window,
)


def _meta(name: str = "test") -> Meta:
    return Meta(
        name=name,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
        updated_at=datetime(2026, 1, 2, tzinfo=UTC),
    )


def _profile(**kwargs) -> Profile:
    return Profile(meta=_meta(), **kwargs)


# ---------------------------------------------------------------------------
# Identical profiles → empty diff
# ---------------------------------------------------------------------------


def test_identical_profiles_empty() -> None:
    a = _profile(view=View(mode=ViewMode.LIST))
    b = _profile(view=View(mode=ViewMode.LIST))
    result = diff_profiles(a, b)
    assert result.is_empty
    assert result.changes == ()


def test_minimal_profiles_equal() -> None:
    a = _profile()
    b = _profile()
    result = diff_profiles(a, b)
    assert result.is_empty


# ---------------------------------------------------------------------------
# Meta timestamps are ignored
# ---------------------------------------------------------------------------


def test_meta_timestamps_ignored() -> None:
    a = _profile()
    b = Profile(
        meta=Meta(
            name="test",
            created_at=datetime(2020, 5, 5, tzinfo=UTC),
            updated_at=datetime(2025, 12, 31, tzinfo=UTC),
        )
    )
    result = diff_profiles(a, b)
    assert result.is_empty


def test_meta_name_not_ignored() -> None:
    a = _profile()
    b = Profile(meta=_meta(name="other"))
    result = diff_profiles(a, b)
    paths = {c.path for c in result.changes}
    assert "meta.name" in paths


# ---------------------------------------------------------------------------
# Missing section on one side
# ---------------------------------------------------------------------------


def test_section_added() -> None:
    a = _profile()
    b = _profile(view=View(mode=ViewMode.ICON))
    result = diff_profiles(a, b)
    assert not result.is_empty
    added = [c for c in result.changes if c.kind == ChangeKind.ADDED]
    assert any(c.path == "view" for c in added)


def test_section_removed() -> None:
    a = _profile(view=View(mode=ViewMode.LIST))
    b = _profile()
    result = diff_profiles(a, b)
    removed = [c for c in result.changes if c.kind == ChangeKind.REMOVED]
    assert any(c.path == "view" for c in removed)


# ---------------------------------------------------------------------------
# Single field modified
# ---------------------------------------------------------------------------


def test_single_field_modified() -> None:
    a = _profile(view=View(mode=ViewMode.LIST))
    b = _profile(view=View(mode=ViewMode.ICON))
    result = diff_profiles(a, b)
    assert len(result.changes) == 1
    change = result.changes[0]
    assert change.path == "view.mode"
    assert change.kind == ChangeKind.MODIFIED
    assert change.before == ViewMode.LIST
    assert change.after == ViewMode.ICON


def test_window_field_modified() -> None:
    a = _profile(window=Window(sidebar_width=200))
    b = _profile(window=Window(sidebar_width=300))
    result = diff_profiles(a, b)
    modified = [c for c in result.changes if c.path == "window.sidebar_width"]
    assert len(modified) == 1
    assert modified[0].before == 200
    assert modified[0].after == 300


# ---------------------------------------------------------------------------
# list_view columns diff
# ---------------------------------------------------------------------------


def _lv_with_cols(*cols: tuple[ColumnId, bool, int]) -> ListView:
    return ListView(columns=[ListViewColumn(id=cid, visible=vis, width=w) for cid, vis, w in cols])


def test_columns_added() -> None:
    a = _profile(list_view=_lv_with_cols((ColumnId.NAME, True, 300)))
    b = _profile(
        list_view=_lv_with_cols(
            (ColumnId.NAME, True, 300),
            (ColumnId.SIZE, True, 100),
        )
    )
    result = diff_profiles(a, b)
    added = [c for c in result.changes if c.kind == ChangeKind.ADDED]
    assert any("columns[size]" in c.path for c in added)


def test_columns_removed() -> None:
    a = _profile(
        list_view=_lv_with_cols(
            (ColumnId.NAME, True, 300),
            (ColumnId.KIND, True, 120),
        )
    )
    b = _profile(list_view=_lv_with_cols((ColumnId.NAME, True, 300)))
    result = diff_profiles(a, b)
    removed = [c for c in result.changes if c.kind == ChangeKind.REMOVED]
    assert any("columns[kind]" in c.path for c in removed)


def test_columns_modified_width() -> None:
    a = _profile(list_view=_lv_with_cols((ColumnId.NAME, True, 300)))
    b = _profile(list_view=_lv_with_cols((ColumnId.NAME, True, 400)))
    result = diff_profiles(a, b)
    modified = [c for c in result.changes if "columns[name].width" in c.path]
    assert len(modified) == 1
    assert modified[0].before == 300
    assert modified[0].after == 400


def test_columns_modified_visible() -> None:
    a = _profile(list_view=_lv_with_cols((ColumnId.SIZE, True, 100)))
    b = _profile(list_view=_lv_with_cols((ColumnId.SIZE, False, 100)))
    result = diff_profiles(a, b)
    modified = [c for c in result.changes if "columns[size].visible" in c.path]
    assert len(modified) == 1


# ---------------------------------------------------------------------------
# changes_by_section grouping
# ---------------------------------------------------------------------------


def test_changes_by_section_grouping() -> None:
    a = _profile(
        view=View(mode=ViewMode.LIST),
        window=Window(sidebar_width=200),
    )
    b = _profile(
        view=View(mode=ViewMode.ICON),
        window=Window(sidebar_width=300),
    )
    result = diff_profiles(a, b)
    by_section = changes_by_section(result)
    assert "view" in by_section
    assert "window" in by_section
    assert all(c.path.startswith("view") for c in by_section["view"])
    assert all(c.path.startswith("window") for c in by_section["window"])


def test_changes_by_section_columns() -> None:
    a = _profile(list_view=_lv_with_cols((ColumnId.NAME, True, 300)))
    b = _profile(list_view=_lv_with_cols((ColumnId.NAME, True, 400)))
    result = diff_profiles(a, b)
    by_section = changes_by_section(result)
    assert "list_view" in by_section


# ---------------------------------------------------------------------------
# Determinism
# ---------------------------------------------------------------------------


def test_diff_is_deterministic() -> None:
    a = _profile(
        view=View(mode=ViewMode.LIST),
        icon_view=IconView(),
        list_view=_lv_with_cols(
            (ColumnId.NAME, True, 300),
            (ColumnId.SIZE, True, 100),
        ),
        window=Window(sidebar_width=200),
    )
    b = _profile(
        view=View(mode=ViewMode.ICON),
        icon_view=IconView(icon_size=96),
        list_view=_lv_with_cols(
            (ColumnId.NAME, True, 400),
            (ColumnId.KIND, True, 120),
        ),
        window=Window(sidebar_width=300),
    )
    r1 = diff_profiles(a, b)
    r2 = diff_profiles(a, b)
    assert r1.changes == r2.changes


# ---------------------------------------------------------------------------
# DiffResult helpers
# ---------------------------------------------------------------------------


def test_diff_result_is_empty_false() -> None:
    a = _profile(view=View(mode=ViewMode.LIST))
    b = _profile(view=View(mode=ViewMode.ICON))
    result = diff_profiles(a, b)
    assert not result.is_empty


def test_diff_result_is_empty_true() -> None:
    a = _profile()
    result = diff_profiles(a, a)
    assert result.is_empty


# ---------------------------------------------------------------------------
# Full-section ordering is stable
# ---------------------------------------------------------------------------


def test_section_order_in_changes() -> None:
    """Changes from meta section should appear before window section changes."""
    ts = datetime(2026, 1, 1, tzinfo=UTC)
    a = Profile(
        meta=Meta(name="a", created_at=ts, updated_at=ts),
        window=Window(sidebar_width=200),
    )
    b = Profile(
        meta=Meta(name="b", created_at=ts, updated_at=ts),
        window=Window(sidebar_width=300),
    )
    result = diff_profiles(a, b)
    paths = [c.path for c in result.changes]
    meta_idx = next(i for i, p in enumerate(paths) if p.startswith("meta"))
    window_idx = next(i for i, p in enumerate(paths) if p.startswith("window"))
    assert meta_idx < window_idx
