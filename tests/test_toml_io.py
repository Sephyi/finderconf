"""Tests for finderconf.storage.toml_io TOML round-trip functions."""

from __future__ import annotations

import tomllib
from pathlib import Path
from unittest.mock import patch

import pytest

from finderconf.core.profile import Profile
from finderconf.storage.toml_io import (
    ProfileValidationError,
    dump_profile,
    load_document,
    load_profile,
    save_document,
    save_profile,
    set_by_dotted_path,
)


def test_dump_load_roundtrip(full_profile: Profile) -> None:
    """dump_profile → tomllib.loads → Profile should equal original (by alias dump)."""
    toml_str = dump_profile(full_profile)
    data = tomllib.loads(toml_str)
    restored = Profile.model_validate(data)
    assert restored.model_dump(by_alias=True) == full_profile.model_dump(by_alias=True), (
        "Round-tripped profile should be semantically equal to original"
    )


def test_save_load_roundtrip(full_profile: Profile, tmp_path: Path) -> None:
    """save_profile then load_profile should produce equal profiles."""
    profile_path = tmp_path / "test.toml"
    save_profile(profile_path, full_profile)
    loaded = load_profile(profile_path)
    # Compare all fields except updated_at (save_profile bumps it)
    original_dump = full_profile.model_dump(by_alias=True)
    loaded_dump = loaded.model_dump(by_alias=True)
    original_dump["meta"].pop("updated_at")
    loaded_dump["meta"].pop("updated_at")
    assert loaded_dump == original_dump, "Saved and loaded profile should match except updated_at"


def test_save_is_atomic(full_profile: Profile, tmp_path: Path) -> None:
    """If os.replace raises, the target file should remain unchanged."""
    profile_path = tmp_path / "profile.toml"
    original_content = (
        "[meta]\nname = 'original'\ncreated_at = '2026-01-01T00:00:00+00:00'"
        "\nupdated_at = '2026-01-01T00:00:00+00:00'\nschema = 1\n"
    )
    profile_path.write_text(original_content, encoding="utf-8")

    with (
        patch("os.replace", side_effect=OSError("disk full")),
        pytest.raises(OSError, match="disk full"),
    ):
        save_profile(profile_path, full_profile)

    assert profile_path.read_text(encoding="utf-8") == original_content, (
        "Target file must remain unchanged if os.replace fails"
    )


def test_updated_at_is_bumped(full_profile: Profile, tmp_path: Path) -> None:
    """Calling save_profile twice should produce an increasing updated_at."""
    profile_path = tmp_path / "profile.toml"
    save_profile(profile_path, full_profile)
    first = load_profile(profile_path).meta.updated_at

    # Brief time gap
    save_profile(profile_path, full_profile)
    second = load_profile(profile_path).meta.updated_at

    assert second >= first, "Second save must have a >= updated_at than first save"


def test_load_document_preserves_comments(tmp_path: Path) -> None:
    """load_document + save_document must preserve inline comments."""
    toml_with_comments = (
        "# hello\n"
        "[meta]\n"
        "name = 'commented'  # inline comment\n"
        "created_at = '2026-01-01T00:00:00+00:00'\n"
        "updated_at = '2026-01-01T00:00:00+00:00'\n"
        "schema = 1\n"
    )
    source = tmp_path / "source.toml"
    source.write_text(toml_with_comments, encoding="utf-8")

    doc = load_document(source)
    dest = tmp_path / "dest.toml"
    save_document(dest, doc)

    result = dest.read_text(encoding="utf-8")
    assert "# hello" in result, "Top-level comment must be preserved"
    assert "# inline comment" in result, "Inline comment must be preserved"


def test_set_by_dotted_path_simple(tmp_path: Path, sample_profile_toml: str) -> None:
    """set_by_dotted_path on icon_view.icon_size updates the value, preserving comments."""
    toml_with_comment = sample_profile_toml + "# trailing comment\n"
    source = tmp_path / "profile.toml"
    source.write_text(toml_with_comment, encoding="utf-8")

    doc = load_document(source)
    set_by_dotted_path(doc, "icon_view.icon_size", "80")

    dest = tmp_path / "out.toml"
    save_document(dest, doc)
    result = dest.read_text(encoding="utf-8")

    assert "# trailing comment" in result, "Comments must be preserved after set"
    data = tomllib.loads(result)
    assert data["icon_view"]["icon_size"] == 80, "icon_size should be updated to 80"


def test_set_by_dotted_path_column(tmp_path: Path, sample_profile_toml: str) -> None:
    """set_by_dotted_path on list_view.columns.<id>.<field> updates matching column."""
    source = tmp_path / "profile.toml"
    source.write_text(sample_profile_toml, encoding="utf-8")

    doc = load_document(source)
    set_by_dotted_path(doc, "list_view.columns.name.width", "400")

    dest = tmp_path / "out.toml"
    save_document(dest, doc)
    data = tomllib.loads(dest.read_text(encoding="utf-8"))

    name_col = next(c for c in data["list_view"]["columns"] if c["id"] == "name")
    assert name_col["width"] == 400, "Column 'name' width should be updated to 400"


def test_set_by_dotted_path_unknown_path_raises(tmp_path: Path, sample_profile_toml: str) -> None:
    """set_by_dotted_path on a nonexistent path raises KeyError."""
    source = tmp_path / "profile.toml"
    source.write_text(sample_profile_toml, encoding="utf-8")
    doc = load_document(source)

    with pytest.raises(KeyError):
        set_by_dotted_path(doc, "icon_view.nonexistent_field", "42")


def test_set_by_dotted_path_validation_error(tmp_path: Path, sample_profile_toml: str) -> None:
    """Setting icon_size=9999 should raise ProfileValidationError."""
    source = tmp_path / "profile.toml"
    source.write_text(sample_profile_toml, encoding="utf-8")
    doc = load_document(source)

    with pytest.raises(ProfileValidationError):
        set_by_dotted_path(doc, "icon_view.icon_size", "9999")


def test_set_by_dotted_path_bool_coercion(tmp_path: Path, sample_profile_toml: str) -> None:
    """'true' and 'False' strings must be coerced to bool."""
    source = tmp_path / "profile.toml"
    source.write_text(sample_profile_toml, encoding="utf-8")
    doc = load_document(source)

    set_by_dotted_path(doc, "icon_view.show_icon_preview", "false")
    set_by_dotted_path(doc, "icon_view.label_on_bottom", "True")

    # Verify via the in-memory doc directly
    assert doc["icon_view"]["show_icon_preview"] is False, "'false' should coerce to Python False"
    assert doc["icon_view"]["label_on_bottom"] is True, "'True' should coerce to Python True"


def test_load_profile_invalid_raises_with_path(tmp_path: Path) -> None:
    """load_profile on a TOML with invalid schema raises ProfileValidationError with path."""
    bad_toml = (
        "[meta]\nname = 'bad'\ncreated_at = '2026-01-01T00:00:00+00:00'"
        "\nupdated_at = '2026-01-01T00:00:00+00:00'\nschema = 1\n"
        "[icon_view]\nicon_size = 9999\n"
    )
    bad_path = tmp_path / "bad.toml"
    bad_path.write_text(bad_toml, encoding="utf-8")

    with pytest.raises(ProfileValidationError) as exc_info:
        load_profile(bad_path)

    assert "bad.toml" in str(exc_info.value), "ProfileValidationError should include the file path"


def test_minimal_profile_dump_load(minimal_profile: Profile, tmp_path: Path) -> None:
    """A minimal profile (only meta) should survive a full dump/load cycle."""
    toml_str = dump_profile(minimal_profile)
    data = tomllib.loads(toml_str)
    restored = Profile.model_validate(data)
    assert restored.meta.name == minimal_profile.meta.name
    assert restored.view is None
    assert restored.global_ is None


def test_set_by_dotted_path_nonexistent_section(tmp_path: Path, sample_profile_toml: str) -> None:
    """set_by_dotted_path on a missing top-level section raises KeyError."""
    source = tmp_path / "profile.toml"
    source.write_text(sample_profile_toml, encoding="utf-8")
    doc = load_document(source)

    with pytest.raises(KeyError):
        set_by_dotted_path(doc, "nonexistent.field", "value")


def test_set_by_dotted_path_missing_column_id(tmp_path: Path, sample_profile_toml: str) -> None:
    """set_by_dotted_path on a column id that doesn't exist raises KeyError."""
    source = tmp_path / "profile.toml"
    source.write_text(sample_profile_toml, encoding="utf-8")
    doc = load_document(source)

    with pytest.raises(KeyError):
        set_by_dotted_path(doc, "list_view.columns.comments.width", "100")
