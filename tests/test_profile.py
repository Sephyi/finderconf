"""Tests for finderconf.core.profile Pydantic models."""

from __future__ import annotations

import tomllib
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from finderconf.core.profile import (
    ColumnId,
    Meta,
    Profile,
    ViewMode,
)


def _make_meta(**kwargs: object) -> dict:
    base = {
        "name": "test",
        "created_at": "2026-04-19T12:00:00+00:00",
        "updated_at": "2026-04-19T12:00:00+00:00",
        "schema": 1,
    }
    base.update(kwargs)
    return base


def test_minimal_profile_parses() -> None:
    """A profile with only [meta] section parses successfully."""
    data = {"meta": _make_meta()}
    profile = Profile.model_validate(data)
    assert profile.meta.name == "test", "name should be 'test'"
    assert profile.view is None, "view should be None for minimal profile"
    assert profile.icon_view is None, "icon_view should be None for minimal profile"


def test_full_profile_parses(sample_profile_toml: str) -> None:
    """A profile with every section populated parses successfully."""
    data = tomllib.loads(sample_profile_toml)
    profile = Profile.model_validate(data)
    assert profile.meta.name == "full-profile"
    assert profile.view is not None and profile.view.mode == ViewMode.LIST
    assert profile.icon_view is not None and profile.icon_view.icon_size == 64
    assert profile.list_view is not None and len(profile.list_view.columns) == 4
    assert profile.column_view is not None and profile.column_view.font_size == 12
    assert profile.gallery_view is not None and profile.gallery_view.icon_size == 96
    assert profile.window is not None and profile.window.sidebar_width == 200
    assert profile.global_ is not None and profile.global_.show_hidden_files is False


def test_unknown_top_level_key_rejected() -> None:
    """extra='forbid' means unknown top-level keys must raise ValidationError."""
    data = {"meta": _make_meta(), "not_a_real_section": True}
    with pytest.raises(ValidationError, match="not_a_real_section"):
        Profile.model_validate(data)


def test_unknown_section_key_rejected() -> None:
    """Unknown keys within a section (e.g. icon_view.foo) must be rejected."""
    data = {
        "meta": _make_meta(),
        "icon_view": {"icon_size": 64, "foo": 1},
    }
    with pytest.raises(ValidationError, match="foo"):
        Profile.model_validate(data)


def test_icon_size_out_of_range_rejected() -> None:
    """icon_size above 128 must be rejected."""
    data = {
        "meta": _make_meta(),
        "icon_view": {"icon_size": 129},
    }
    with pytest.raises(ValidationError, match="icon_size"):
        Profile.model_validate(data)


def test_arrange_by_invalid_value_rejected() -> None:
    """An invalid arrange_by string must be rejected."""
    data = {
        "meta": _make_meta(),
        "icon_view": {"arrange_by": "randomValue"},
    }
    with pytest.raises(ValidationError):
        Profile.model_validate(data)


def test_duplicate_column_ids_rejected() -> None:
    """Duplicate column ids in list_view.columns must be rejected."""
    data = {
        "meta": _make_meta(),
        "list_view": {
            "columns": [
                {"id": "name", "visible": True, "width": 120},
                {"id": "name", "visible": False, "width": 80},
            ]
        },
    }
    with pytest.raises(ValidationError, match="Duplicate column id"):
        Profile.model_validate(data)


def test_background_color_required_when_color_mode() -> None:
    """background_color must be set when background='color'."""
    data = {
        "meta": _make_meta(),
        "icon_view": {"background": "color"},
    }
    with pytest.raises(ValidationError, match="background_color is required"):
        Profile.model_validate(data)


def test_background_color_rejected_when_default_mode() -> None:
    """background_color must not be set when background='default'."""
    data = {
        "meta": _make_meta(),
        "icon_view": {"background": "default", "background_color": [1.0, 1.0, 1.0]},
    }
    with pytest.raises(ValidationError, match="must not be set"):
        Profile.model_validate(data)


def test_global_section_all_optional() -> None:
    """An empty [global] section with no fields should parse successfully."""
    data = {"meta": _make_meta(), "global": {}}
    profile = Profile.model_validate(data)
    assert profile.global_ is not None, "global_ should be present but empty"
    assert profile.global_.show_hidden_files is None
    assert profile.global_.default_view_style is None


def test_schema_alias() -> None:
    """Input uses 'schema' key; access via meta.schema_."""
    data = {"meta": _make_meta(schema=42)}
    profile = Profile.model_validate(data)
    assert profile.meta.schema_ == 42, "schema_ field should reflect aliased 'schema' key"


def test_background_color_set_when_color_mode() -> None:
    """background_color can be set when background='color'."""
    data = {
        "meta": _make_meta(),
        "icon_view": {"background": "color", "background_color": [0.5, 0.5, 0.5]},
    }
    profile = Profile.model_validate(data)
    assert profile.icon_view is not None
    assert profile.icon_view.background_color == (0.5, 0.5, 0.5)


def test_view_mode_enum_values() -> None:
    """All ViewMode values map to expected string values."""
    assert ViewMode.LIST == "list"
    assert ViewMode.ICON == "icon"
    assert ViewMode.COLUMN == "column"
    assert ViewMode.GALLERY == "gallery"


def test_column_id_enum_values() -> None:
    """ColumnId values map to expected camelCase strings."""
    assert ColumnId.DATE_MODIFIED == "dateModified"
    assert ColumnId.DATE_ADDED == "dateAdded"
    assert ColumnId.DATE_LAST_OPENED == "dateLastOpened"


def test_meta_dump_uses_alias() -> None:
    """Meta.model_dump(by_alias=True) should use 'schema' as the key."""
    meta = Meta(
        name="x",
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
        updated_at=datetime(2026, 1, 1, tzinfo=UTC),
    )
    dumped = meta.model_dump(by_alias=True)
    assert "schema" in dumped, "alias 'schema' should appear in dumped output"
    assert "schema_" not in dumped, "'schema_' should not appear when using by_alias=True"


def test_list_view_empty_columns_ok() -> None:
    """list_view with no columns should parse without error."""
    data = {"meta": _make_meta(), "list_view": {}}
    profile = Profile.model_validate(data)
    assert profile.list_view is not None
    assert profile.list_view.columns == []


def test_gallery_view_icon_size_min() -> None:
    """gallery_view icon_size below 48 must be rejected."""
    data = {"meta": _make_meta(), "gallery_view": {"icon_size": 47}}
    with pytest.raises(ValidationError, match="icon_size"):
        Profile.model_validate(data)
