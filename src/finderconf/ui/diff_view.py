"""Rich-rendered diff and profile views."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from rich.console import Group, RenderableType
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from finderconf.core.apply_engine import ApplyAction
from finderconf.core.diff import Change, ChangeKind, DiffResult, changes_by_section
from finderconf.core.profile import Profile
from finderconf.finder.environment import CheckResult, Status
from finderconf.storage.profile_store import ProfileSummary

__all__ = [
    "render_actions",
    "render_check_results",
    "render_diff",
    "render_profile_summaries",
    "render_profile_table",
]


def _format_value(v: Any) -> str:
    """Format a field value as a short string."""
    if v is None:
        return "[muted](none)[/muted]"
    if isinstance(v, bool):
        return str(v).lower()
    if hasattr(v, "value"):
        return str(v.value)
    return str(v)


def _change_line(change: Change) -> Text:
    """Render a single Change as a Rich Text line."""
    path = change.path
    if change.kind == ChangeKind.ADDED:
        return Text.from_markup(f"[added]+ {path}: {_format_value(change.after)}[/added]")
    if change.kind == ChangeKind.REMOVED:
        return Text.from_markup(f"[removed]- {path}: {_format_value(change.before)}[/removed]")
    # MODIFIED
    before = _format_value(change.before)
    after = _format_value(change.after)
    return Text.from_markup(f"[modified]~ {path}: {before} → {after}[/modified]")


def render_diff(result: DiffResult, *, title: str | None = None) -> RenderableType:
    """Render a DiffResult as a Rich Panel with color-coded change lines."""
    if result.is_empty:
        return Panel(
            Text.from_markup("[muted](no differences)[/muted]"),
            title=title or "diff",
        )

    by_section = changes_by_section(result)
    lines: list[Text] = []
    for section_name, changes in by_section.items():
        lines.append(Text.from_markup(f"[info][{section_name}][/info]"))
        for change in changes:
            lines.append(_change_line(change))

    group = Group(*lines)
    return Panel(group, title=title or "diff")


def render_actions(actions: Sequence[ApplyAction]) -> Table:
    """Render a sequence of ApplyActions as a Rich Table."""
    table = Table(title="Apply Plan", show_header=True, header_style="bold")
    table.add_column("Action", style="bold", no_wrap=True)
    table.add_column("Path")
    table.add_column("Reason", style="muted")

    action_styles = {
        "write": "ok",
        "skip": "muted",
        "warn-volume": "warn",
    }

    for action in actions:
        style = action_styles.get(action.action, "")
        table.add_row(
            Text.from_markup(f"[{style}]{action.action}[/{style}]") if style else action.action,
            str(action.path),
            action.reason,
        )

    return table


def render_profile_table(profile: Profile) -> RenderableType:
    """Render a Profile as a Rich table showing all sections."""
    table = Table(title=f"Profile: {profile.meta.name}", show_header=True, header_style="bold")
    table.add_column("Section / Key", style="info")
    table.add_column("Value")

    def add_section(section_name: str, obj: Any) -> None:
        if obj is None:
            return
        table.add_row(f"[{section_name}]", "", style="bold")
        data = obj.model_dump(by_alias=False)
        for k, v in data.items():
            if k in ("columns",) and isinstance(v, list):
                for col in v:
                    col_id = col.get("id", "?")
                    col_str = ", ".join(f"{ck}={cv}" for ck, cv in col.items() if ck != "id")
                    table.add_row(f"  {k}[{col_id}]", col_str)
            else:
                table.add_row(f"  {k}", _format_value(v))

    add_section("meta", profile.meta)
    add_section("view", profile.view)
    add_section("icon_view", profile.icon_view)
    add_section("list_view", profile.list_view)
    add_section("column_view", profile.column_view)
    add_section("gallery_view", profile.gallery_view)
    add_section("window", profile.window)
    if profile.global_ is not None:
        add_section("global", profile.global_)

    return table


def render_profile_summaries(
    summaries: Sequence[ProfileSummary], *, verbose: bool = False
) -> Table:
    """Render a list of ProfileSummary objects as a Rich Table."""
    table = Table(title="Profiles", show_header=True, header_style="bold")
    table.add_column("Name", style="path", no_wrap=True)
    table.add_column("Mode")
    table.add_column("Cols", justify="right")
    table.add_column("Description")
    if verbose:
        table.add_column("Updated")
        table.add_column("Size")

    for s in summaries:
        mode_str = s.view_mode.value if s.view_mode is not None else "[muted]-[/muted]"
        cols_str = str(s.column_count) if s.column_count else "[muted]-[/muted]"
        row: list[str | Text] = [
            s.name,
            mode_str,
            cols_str,
            s.description or "[muted](none)[/muted]",
        ]
        if verbose:
            row.append(s.updated_at.strftime("%Y-%m-%d %H:%M"))
            row.append(f"{s.size_bytes:,}B")
        table.add_row(*row)

    return table


def render_check_results(results: Sequence[CheckResult]) -> Table:
    """Render environment check results as a Rich Table."""
    table = Table(title="Doctor Checks", show_header=True, header_style="bold")
    table.add_column("Check", style="info")
    table.add_column("Status", no_wrap=True)
    table.add_column("Detail")

    status_style = {
        Status.OK: "ok",
        Status.WARN: "warn",
        Status.FAIL: "fail",
    }

    for result in results:
        style = status_style.get(result.status, "")
        if style:
            status_cell: str | Text = Text.from_markup(f"[{style}]{result.status.value}[/{style}]")
        else:
            status_cell = result.status.value
        table.add_row(result.name, status_cell, result.detail)

    return table
