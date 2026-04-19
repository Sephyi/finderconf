"""Tests for ui.diff_view rendering."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from rich.console import Console

from finderconf.core.apply_engine import ApplyAction
from finderconf.core.diff import diff_profiles
from finderconf.core.profile import (
    ColumnId,
    ListView,
    ListViewColumn,
    Meta,
    Profile,
    View,
    ViewMode,
)
from finderconf.finder.environment import CheckResult, Status
from finderconf.storage.profile_store import ProfileSummary
from finderconf.ui.console import theme as _app_theme
from finderconf.ui.diff_view import (
    render_actions,
    render_check_results,
    render_diff,
    render_profile_summaries,
    render_profile_table,
)


def _make_profile(name: str, mode: ViewMode = ViewMode.LIST) -> Profile:
    now = datetime(2026, 4, 19, 12, 0, 0, tzinfo=UTC)
    return Profile(
        meta=Meta(name=name, description="test", created_at=now, updated_at=now),
        view=View(mode=mode),
    )


def _render(renderable: object) -> str:
    """Render a Rich object to a plain string, reusing the app theme."""
    con = Console(
        record=True,
        width=120,
        highlight=False,
        markup=False,
        theme=_app_theme,
    )
    con.print(renderable)
    return con.export_text()


def test_render_diff_no_changes() -> None:
    a = _make_profile("a")
    b = _make_profile("a")
    result = diff_profiles(a, b)
    text = _render(render_diff(result, title="test diff"))
    assert "no differences" in text


def test_render_diff_with_changes() -> None:
    a = _make_profile("a", ViewMode.LIST)
    b = _make_profile("b", ViewMode.ICON)
    result = diff_profiles(a, b)
    text = _render(render_diff(result))
    # Should show view mode change and meta name change
    assert "view" in text or "meta" in text


def test_render_diff_added_section() -> None:
    a = _make_profile("a")
    b = Profile(
        meta=a.meta,
        view=View(mode=ViewMode.LIST),
        list_view=ListView(columns=[]),
    )
    result = diff_profiles(a, b)
    assert not result.is_empty
    text = _render(render_diff(result))
    assert len(text) > 0


def test_render_actions_table() -> None:
    actions: list[ApplyAction] = [
        ApplyAction(path=Path("/tmp/a"), action="write"),
        ApplyAction(path=Path("/tmp/b"), action="skip", reason="filter_glob mismatch"),
        ApplyAction(path=Path("/tmp/c"), action="warn-volume", reason="iCloud path"),
    ]
    text = _render(render_actions(actions))
    assert "write" in text
    assert "skip" in text
    assert "warn-volume" in text
    assert "filter_glob" in text


def test_render_profile_table() -> None:
    profile = _make_profile("my-profile", ViewMode.COLUMN)
    text = _render(render_profile_table(profile))
    assert "my-profile" in text
    assert "column" in text


def test_render_profile_table_with_list_view() -> None:
    now = datetime(2026, 4, 19, 12, 0, 0, tzinfo=UTC)
    profile = Profile(
        meta=Meta(name="lv", description="", created_at=now, updated_at=now),
        view=View(mode=ViewMode.LIST),
        list_view=ListView(
            columns=[
                ListViewColumn(id=ColumnId.NAME, visible=True, width=300),
                ListViewColumn(id=ColumnId.SIZE, visible=True, width=100),
            ]
        ),
    )
    text = _render(render_profile_table(profile))
    assert "name" in text
    assert "size" in text


def test_render_profile_summaries() -> None:
    now = datetime(2026, 4, 19, 12, 0, 0, tzinfo=UTC)
    summaries: list[ProfileSummary] = [
        ProfileSummary(
            name="alpha",
            description="first profile",
            sections=("view",),
            view_mode=ViewMode.LIST,
            column_count=3,
            created_at=now,
            updated_at=now,
            size_bytes=512,
        ),
        ProfileSummary(
            name="beta",
            description="second profile",
            sections=("view", "icon_view"),
            view_mode=ViewMode.ICON,
            column_count=0,
            created_at=now,
            updated_at=now,
            size_bytes=256,
        ),
    ]
    text = _render(render_profile_summaries(summaries))
    assert "alpha" in text
    assert "beta" in text
    assert "list" in text
    assert "icon" in text


def test_render_profile_summaries_verbose() -> None:
    now = datetime(2026, 4, 19, 12, 0, 0, tzinfo=UTC)
    summaries: list[ProfileSummary] = [
        ProfileSummary(
            name="verbose-test",
            description="verbose",
            sections=(),
            view_mode=None,
            column_count=0,
            created_at=now,
            updated_at=now,
            size_bytes=1024,
        )
    ]
    text = _render(render_profile_summaries(summaries, verbose=True))
    assert "verbose-test" in text
    assert "2026" in text
    assert "1,024" in text


def test_render_check_results() -> None:
    results: list[CheckResult] = [
        CheckResult(name="platform", status=Status.OK, detail="macOS detected"),
        CheckResult(name="finder_running", status=Status.WARN, detail="Finder not running"),
        CheckResult(name="backup_dir", status=Status.FAIL, detail="Not writable"),
    ]
    text = _render(render_check_results(results))
    assert "platform" in text
    assert "ok" in text
    assert "warn" in text
    assert "fail" in text
    assert "macOS detected" in text
