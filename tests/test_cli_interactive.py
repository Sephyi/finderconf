"""Tests for interactive CLI subcommands: edit, init."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from typer.testing import CliRunner

from finderconf.cli import app
from finderconf.core.profile import (
    ColumnId,
    ListView,
    ListViewColumn,
    Meta,
    Profile,
    View,
    ViewMode,
)
from finderconf.storage.profile_store import ProfileStore

runner = CliRunner()


def _make_profile(name: str) -> Profile:
    now = datetime(2026, 4, 19, 12, 0, 0, tzinfo=UTC)
    return Profile(
        meta=Meta(name=name, description="", created_at=now, updated_at=now),
        view=View(mode=ViewMode.LIST),
        list_view=ListView(
            columns=[
                ListViewColumn(id=ColumnId.NAME, visible=True, width=300),
            ]
        ),
    )


@pytest.fixture
def profile_store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ProfileStore:
    """Fixture that patches ProfileStore to use a tmp dir."""
    store = ProfileStore(root=tmp_path / "profiles")
    monkeypatch.setattr("finderconf.commands.edit.ProfileStore", lambda: store)
    monkeypatch.setattr("finderconf.commands.init.ProfileStore", lambda: store)
    return store


class TestEdit:
    def test_edit_unknown_profile_fails(self, tmp_path: Path, profile_store: ProfileStore) -> None:
        result = runner.invoke(app, ["edit", "nonexistent"])
        assert result.exit_code == 1

    def test_edit_launches_editor(self, tmp_path: Path, profile_store: ProfileStore) -> None:
        profile_store.save("editable", _make_profile("editable"))
        with patch("finderconf.commands.edit.subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0)
            result = runner.invoke(app, ["edit", "editable"])
        assert result.exit_code == 0
        mock_run.assert_called_once()
        # Editor should have been called with the profile path
        call_args = mock_run.call_args[0][0]
        assert any("editable.toml" in str(a) for a in call_args)

    def test_edit_validates_on_exit(self, tmp_path: Path, profile_store: ProfileStore) -> None:
        profile_store.save("validate-me", _make_profile("validate-me"))
        path = profile_store.path_for("validate-me")

        def corrupt_file(*args: object, **kwargs: object) -> MagicMock:
            # Write invalid TOML to simulate bad edit
            path.write_text("this is not valid toml !!!", encoding="utf-8")
            return MagicMock(returncode=0)

        with patch("finderconf.commands.edit.subprocess.run", side_effect=corrupt_file):
            result = runner.invoke(app, ["edit", "validate-me"])

        # Should fail with validation error
        assert result.exit_code == 1
        # Should have created .bak
        bak = path.with_suffix(".toml.bak")
        assert bak.exists()
        # Original should be restored (valid TOML)
        loaded = profile_store.load("validate-me")
        assert loaded.meta.name == "validate-me"

    def test_edit_uses_editor_env(
        self,
        tmp_path: Path,
        profile_store: ProfileStore,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        profile_store.save("env-test", _make_profile("env-test"))
        monkeypatch.setenv("EDITOR", "vim")
        with patch("finderconf.commands.edit.subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0)
            runner.invoke(app, ["edit", "env-test"])
        call_args = mock_run.call_args[0][0]
        assert "vim" in call_args


class TestInit:
    def test_init_creates_profile(self, tmp_path: Path, profile_store: ProfileStore) -> None:
        with (
            patch("finderconf.commands.init.prompts.text") as mock_text,
            patch("finderconf.commands.init.prompts.select_enum") as mock_enum,
            patch("finderconf.commands.init.prompts.multiselect") as mock_multi,
            patch("finderconf.commands.init.prompts.integer") as mock_int,
            patch("finderconf.commands.init.prompts.confirm") as mock_confirm,
            patch("finderconf.commands.init.prompts.select") as mock_select,
        ):
            mock_text.side_effect = ["new-profile", "A new profile"]
            mock_enum.return_value = ViewMode.LIST
            mock_multi.return_value = ["name", "size"]
            mock_int.side_effect = [300, 100, 200]  # col widths + sidebar
            mock_confirm.return_value = False  # sort ascending = False
            mock_select.return_value = ColumnId.NAME.value

            result = runner.invoke(app, ["init"])

        assert result.exit_code == 0
        assert profile_store.exists("new-profile")

    def test_init_icon_mode(self, tmp_path: Path, profile_store: ProfileStore) -> None:
        with (
            patch("finderconf.commands.init.prompts.text") as mock_text,
            patch("finderconf.commands.init.prompts.select_enum") as mock_enum,
            patch("finderconf.commands.init.prompts.integer") as mock_int,
            patch("finderconf.commands.init.prompts.confirm") as mock_confirm,
        ):
            mock_text.side_effect = ["icon-profile", ""]
            mock_enum.return_value = ViewMode.ICON
            mock_int.side_effect = [64, 200]  # icon_size + sidebar
            mock_confirm.return_value = False

            result = runner.invoke(app, ["init"])

        assert result.exit_code == 0
        loaded = profile_store.load("icon-profile")
        assert loaded.view is not None
        assert loaded.view.mode == ViewMode.ICON
        assert loaded.icon_view is not None
        assert loaded.icon_view.icon_size == 64

    def test_init_aborts_if_name_exists_no_overwrite(
        self, tmp_path: Path, profile_store: ProfileStore
    ) -> None:
        profile_store.save("existing", _make_profile("existing"))
        with (
            patch("finderconf.commands.init.prompts.text") as mock_text,
            patch("finderconf.commands.init.prompts.select_enum") as mock_enum,
            patch("finderconf.commands.init.prompts.multiselect") as mock_multi,
            patch("finderconf.commands.init.prompts.integer") as mock_int,
            patch("finderconf.commands.init.prompts.confirm") as mock_confirm,
            patch("finderconf.commands.init.prompts.select") as mock_select,
        ):
            mock_text.side_effect = ["existing", ""]
            mock_enum.return_value = ViewMode.LIST
            mock_multi.return_value = ["name"]
            mock_int.side_effect = [300, 200]
            mock_select.return_value = ColumnId.NAME.value
            # First confirm is "overwrite existing?" -> False (abort)
            mock_confirm.return_value = False

            result = runner.invoke(app, ["init"])

        assert result.exit_code == 0
        # Original profile should be unchanged
        loaded = profile_store.load("existing")
        assert loaded.view is not None


class TestPrompts:
    """Test the ui.prompts wrappers directly (monkeypatching questionary)."""

    def test_confirm_passes_through(self) -> None:
        with patch("questionary.confirm") as mock_q:
            mock_q.return_value.ask.return_value = True
            from finderconf.ui.prompts import confirm

            assert confirm("Yes?") is True
            mock_q.assert_called_once_with("Yes?", default=False)

    def test_select_passes_through(self) -> None:
        with patch("questionary.select") as mock_q:
            mock_q.return_value.ask.return_value = "b"
            from finderconf.ui.prompts import select

            result = select("Pick one", ["a", "b", "c"], default="a")
            assert result == "b"
            mock_q.assert_called_once_with("Pick one", choices=["a", "b", "c"], default="a")

    def test_select_enum(self) -> None:
        with patch("questionary.select") as mock_q:
            mock_q.return_value.ask.return_value = "list"
            from finderconf.ui.prompts import select_enum

            result = select_enum("Mode?", ViewMode, default=ViewMode.LIST)
            assert result == ViewMode.LIST

    def test_text_passes_through(self) -> None:
        with patch("questionary.text") as mock_q:
            mock_q.return_value.ask.return_value = "hello"
            from finderconf.ui.prompts import text

            result = text("Enter text:", default="default")
            assert result == "hello"

    def test_integer_validates(self) -> None:
        with patch("questionary.text") as mock_q:
            mock_q.return_value.ask.return_value = "42"
            from finderconf.ui.prompts import integer

            result = integer("Enter number:", default=10, minimum=1, maximum=100)
            assert result == 42

    def test_multiselect_passes_through(self) -> None:
        with patch("questionary.checkbox") as mock_q:
            mock_q.return_value.ask.return_value = ["a", "b"]
            from finderconf.ui.prompts import multiselect

            result = multiselect("Pick", ["a", "b", "c"], defaults=["a"])
            assert result == ["a", "b"]
