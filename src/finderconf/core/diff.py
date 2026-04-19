"""Pure profile diff logic — no I/O, no rendering."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from finderconf.core.profile import (
    ListView,
    Profile,
)

__all__ = [
    "IGNORED_META_FIELDS",
    "Change",
    "ChangeKind",
    "DiffResult",
    "changes_by_section",
    "diff_profiles",
]

IGNORED_META_FIELDS: frozenset[str] = frozenset({"created_at", "updated_at"})

# Fixed section traversal order
_SECTION_ORDER = (
    "meta",
    "view",
    "icon_view",
    "list_view",
    "column_view",
    "gallery_view",
    "window",
    "global",
)


class ChangeKind(StrEnum):
    """Kind of change in a diff."""

    ADDED = "added"
    REMOVED = "removed"
    MODIFIED = "modified"


@dataclass(frozen=True)
class Change:
    """A single field-level change between two profiles."""

    path: str
    kind: ChangeKind
    before: object | None
    after: object | None


@dataclass(frozen=True)
class DiffResult:
    """Result of diffing two profiles."""

    changes: tuple[Change, ...]

    @property
    def is_empty(self) -> bool:
        """Return True if no changes were found."""
        return len(self.changes) == 0


def _section_dict(section: Any, ignored_fields: frozenset[str] | None = None) -> dict[str, Any]:
    """Flatten a Pydantic model to a plain dict, excluding ignored fields."""
    raw = section.model_dump(by_alias=False)
    if ignored_fields:
        for f in ignored_fields:
            raw.pop(f, None)
    return raw


def _diff_flat(
    prefix: str,
    a_dict: dict[str, Any],
    b_dict: dict[str, Any],
    changes: list[Change],
) -> None:
    """Emit field-level changes between two flat dicts under a dotted prefix."""
    all_keys = sorted(set(a_dict) | set(b_dict))
    for key in all_keys:
        path = f"{prefix}.{key}"
        in_a = key in a_dict
        in_b = key in b_dict
        if in_a and not in_b:
            changes.append(
                Change(path=path, kind=ChangeKind.REMOVED, before=a_dict[key], after=None)
            )
        elif in_b and not in_a:
            changes.append(Change(path=path, kind=ChangeKind.ADDED, before=None, after=b_dict[key]))
        elif a_dict[key] != b_dict[key]:
            changes.append(
                Change(path=path, kind=ChangeKind.MODIFIED, before=a_dict[key], after=b_dict[key])
            )


def _diff_list_view_columns(
    prefix: str,
    a_lv: ListView,
    b_lv: ListView,
    changes: list[Change],
) -> None:
    """Diff list_view.columns keyed by ColumnId."""
    a_by_id = {col.id: col for col in a_lv.columns}
    b_by_id = {col.id: col for col in b_lv.columns}
    all_ids = sorted(set(a_by_id) | set(b_by_id), key=lambda c: c.value)

    for col_id in all_ids:
        col_prefix = f"{prefix}.columns[{col_id}]"
        in_a = col_id in a_by_id
        in_b = col_id in b_by_id
        if in_a and not in_b:
            changes.append(
                Change(path=col_prefix, kind=ChangeKind.REMOVED, before=a_by_id[col_id], after=None)
            )
        elif in_b and not in_a:
            changes.append(
                Change(path=col_prefix, kind=ChangeKind.ADDED, before=None, after=b_by_id[col_id])
            )
        else:
            a_col = a_by_id[col_id]
            b_col = b_by_id[col_id]
            for field in ("visible", "width"):
                a_val = getattr(a_col, field)
                b_val = getattr(b_col, field)
                if a_val != b_val:
                    changes.append(
                        Change(
                            path=f"{col_prefix}.{field}",
                            kind=ChangeKind.MODIFIED,
                            before=a_val,
                            after=b_val,
                        )
                    )


def _get_section(profile: Profile, section_name: str) -> Any:
    """Return the section object for a given name."""
    if section_name == "global":
        return profile.global_
    return getattr(profile, section_name, None)


def diff_profiles(a: Profile, b: Profile) -> DiffResult:
    """Deep-diff two profiles, returning a DiffResult with all field-level changes.

    Sections are walked in a fixed order. meta.created_at and meta.updated_at
    are excluded from comparison. list_view.columns are keyed by ColumnId.
    """
    changes: list[Change] = []

    for section_name in _SECTION_ORDER:
        a_section = _get_section(a, section_name)
        b_section = _get_section(b, section_name)

        if a_section is None and b_section is None:
            continue
        if a_section is not None and b_section is None:
            changes.append(
                Change(
                    path=section_name,
                    kind=ChangeKind.REMOVED,
                    before=a_section,
                    after=None,
                )
            )
            continue
        if a_section is None and b_section is not None:
            changes.append(
                Change(
                    path=section_name,
                    kind=ChangeKind.ADDED,
                    before=None,
                    after=b_section,
                )
            )
            continue

        # Both present — recurse into fields
        ignored = IGNORED_META_FIELDS if section_name == "meta" else None

        if section_name == "list_view":
            # Diff scalar fields separately from columns
            a_dict = _section_dict(a_section, ignored)
            b_dict = _section_dict(b_section, ignored)
            a_no_cols = {k: v for k, v in a_dict.items() if k != "columns"}
            b_no_cols = {k: v for k, v in b_dict.items() if k != "columns"}
            _diff_flat(section_name, a_no_cols, b_no_cols, changes)
            _diff_list_view_columns(section_name, a_section, b_section, changes)
        else:
            a_dict = _section_dict(a_section, ignored)
            b_dict = _section_dict(b_section, ignored)
            _diff_flat(section_name, a_dict, b_dict, changes)

    return DiffResult(changes=tuple(changes))


def changes_by_section(result: DiffResult) -> dict[str, tuple[Change, ...]]:
    """Group changes by top-level section name."""
    grouped: dict[str, list[Change]] = {}
    for change in result.changes:
        section = change.path.split(".")[0]
        # Handle bracket notation like "list_view.columns[name]"
        section = section.split("[")[0]
        grouped.setdefault(section, []).append(change)
    return {k: tuple(v) for k, v in grouped.items()}
