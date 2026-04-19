"""Tests for storage.profile_store."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from finderconf.core.profile import Meta, Profile, View, ViewMode
from finderconf.storage.profile_store import (
    ProfileExistsError,
    ProfileNotFoundError,
    ProfileStore,
    ProfileSummary,
)


def _make_profile(name: str, description: str = "") -> Profile:
    now = datetime(2026, 4, 19, 12, 0, 0, tzinfo=UTC)
    return Profile(
        meta=Meta(name=name, description=description, created_at=now, updated_at=now),
        view=View(mode=ViewMode.LIST),
    )


@pytest.fixture
def store(tmp_path: Path) -> ProfileStore:
    """Return a ProfileStore backed by a temp directory."""
    return ProfileStore(root=tmp_path / "profiles")


def test_path_for_valid(store: ProfileStore) -> None:
    path = store.path_for("my-profile")
    assert path.name == "my-profile.toml"
    assert path.parent == store.root


def test_path_for_invalid_names(store: ProfileStore) -> None:
    for bad in ("../evil", "has space", "has.dot", "has/slash", ""):
        with pytest.raises(ValueError, match="invalid profile name"):
            store.path_for(bad)


def test_exists_false_initially(store: ProfileStore) -> None:
    assert not store.exists("nonexistent")


def test_save_and_load(store: ProfileStore) -> None:
    profile = _make_profile("test-profile", "A test profile")
    saved_path = store.save("test-profile", profile)
    assert saved_path.exists()
    loaded = store.load("test-profile")
    assert loaded.meta.name == "test-profile"
    assert loaded.meta.description == "A test profile"
    assert loaded.view is not None
    assert loaded.view.mode == ViewMode.LIST


def test_exists_after_save(store: ProfileStore) -> None:
    store.save("alpha", _make_profile("alpha"))
    assert store.exists("alpha")


def test_save_no_overwrite_raises(store: ProfileStore) -> None:
    profile = _make_profile("dup")
    store.save("dup", profile)
    with pytest.raises(ProfileExistsError):
        store.save("dup", profile, overwrite=False)


def test_save_overwrite(store: ProfileStore) -> None:
    store.save("p", _make_profile("p", "original"))
    store.save("p", _make_profile("p", "updated"), overwrite=True)
    loaded = store.load("p")
    assert loaded.meta.description == "updated"


def test_load_not_found(store: ProfileStore) -> None:
    with pytest.raises(ProfileNotFoundError):
        store.load("missing")


def test_delete(store: ProfileStore) -> None:
    store.save("to-delete", _make_profile("to-delete"))
    assert store.exists("to-delete")
    store.delete("to-delete")
    assert not store.exists("to-delete")


def test_delete_not_found(store: ProfileStore) -> None:
    with pytest.raises(ProfileNotFoundError):
        store.delete("ghost")


def test_list_profiles_empty(store: ProfileStore) -> None:
    assert store.list_profiles() == []


def test_list_profiles_sorted(store: ProfileStore) -> None:
    store.save("zebra", _make_profile("zebra"))
    store.save("alpha", _make_profile("alpha"))
    store.save("middle", _make_profile("middle"))
    names = [s.name for s in store.list_profiles()]
    assert names == ["alpha", "middle", "zebra"]


def test_list_profiles_summary_fields(store: ProfileStore) -> None:
    store.save("prof", _make_profile("prof", "my desc"))
    summaries = store.list_profiles()
    assert len(summaries) == 1
    s = summaries[0]
    assert isinstance(s, ProfileSummary)
    assert s.name == "prof"
    assert s.description == "my desc"
    assert s.view_mode == ViewMode.LIST
    assert s.column_count == 0
    assert s.size_bytes > 0


def test_load_document_roundtrip(store: ProfileStore) -> None:
    store.save("doc-profile", _make_profile("doc-profile"))
    doc = store.load_document("doc-profile")
    assert "meta" in doc


def test_load_document_not_found(store: ProfileStore) -> None:
    with pytest.raises(ProfileNotFoundError):
        store.load_document("nope")


def test_save_document_roundtrip(store: ProfileStore) -> None:
    store.save("editable", _make_profile("editable"))
    doc = store.load_document("editable")
    doc["meta"]["description"] = "edited"  # type: ignore[index]
    store.save_document("editable", doc)
    loaded = store.load("editable")
    assert loaded.meta.description == "edited"


def test_path_traversal_rejected(store: ProfileStore) -> None:
    with pytest.raises(ValueError):
        store.path_for("../etc/passwd")


def test_path_for_allows_hyphens_and_underscores(store: ProfileStore) -> None:
    path = store.path_for("my_profile-v2")
    assert path.name == "my_profile-v2.toml"
