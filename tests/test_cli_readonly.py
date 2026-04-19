"""Tests for read-only CLI subcommands: list, show, diff, doctor, global export, delete."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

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


def _make_profile(name: str, description: str = "A test profile") -> Profile:
    now = datetime(2026, 4, 19, 12, 0, 0, tzinfo=UTC)
    return Profile(
        meta=Meta(name=name, description=description, created_at=now, updated_at=now),
        view=View(mode=ViewMode.LIST),
        list_view=ListView(
            columns=[
                ListViewColumn(id=ColumnId.NAME, visible=True, width=300),
                ListViewColumn(id=ColumnId.DATE_MODIFIED, visible=True, width=180),
            ]
        ),
    )


@pytest.fixture
def profile_store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ProfileStore:
    """Fixture that patches ProfileStore to use a tmp dir."""
    store = ProfileStore(root=tmp_path / "profiles")
    monkeypatch.setattr(
        "finderconf.commands.list_.ProfileStore",
        lambda: store,
    )
    monkeypatch.setattr(
        "finderconf.commands.delete.ProfileStore",
        lambda: store,
    )
    monkeypatch.setattr(
        "finderconf.commands.diff.ProfileStore",
        lambda: store,
    )
    monkeypatch.setattr(
        "finderconf.commands.global_.ProfileStore",
        lambda: store,
    )
    monkeypatch.setattr(
        "finderconf.commands.doctor.ProfileStore",
        lambda: store,
    )
    return store


class TestList:
    def test_list_empty(self, profile_store: ProfileStore) -> None:
        result = runner.invoke(app, ["list"])
        assert result.exit_code == 0
        assert "No profiles found" in result.output

    def test_list_with_profiles(self, profile_store: ProfileStore) -> None:
        profile_store.save("alpha", _make_profile("alpha", "first"))
        profile_store.save("beta", _make_profile("beta", "second"))
        result = runner.invoke(app, ["list"])
        assert result.exit_code == 0
        assert "alpha" in result.output
        assert "beta" in result.output

    def test_list_verbose(self, profile_store: ProfileStore) -> None:
        profile_store.save("verbose-p", _make_profile("verbose-p"))
        result = runner.invoke(app, ["list", "--verbose"])
        assert result.exit_code == 0
        assert "verbose-p" in result.output
        assert "2026" in result.output


class TestDelete:
    def test_delete_force(self, profile_store: ProfileStore) -> None:
        profile_store.save("to-delete", _make_profile("to-delete"))
        result = runner.invoke(app, ["delete", "to-delete", "--force"])
        assert result.exit_code == 0
        assert "deleted" in result.output.lower()
        assert not profile_store.exists("to-delete")

    def test_delete_nonexistent_fails(self, profile_store: ProfileStore) -> None:
        result = runner.invoke(app, ["delete", "nonexistent", "--force"])
        assert result.exit_code == 1

    def test_delete_no_force_abort(self, profile_store: ProfileStore) -> None:
        profile_store.save("keep-me", _make_profile("keep-me"))
        with patch("finderconf.commands.delete.prompts.confirm", return_value=False):
            result = runner.invoke(app, ["delete", "keep-me"])
        assert result.exit_code == 0
        assert profile_store.exists("keep-me")

    def test_delete_no_force_confirm(self, profile_store: ProfileStore) -> None:
        profile_store.save("bye", _make_profile("bye"))
        with patch("finderconf.commands.delete.prompts.confirm", return_value=True):
            result = runner.invoke(app, ["delete", "bye"])
        assert result.exit_code == 0
        assert not profile_store.exists("bye")


class TestDiff:
    def test_diff_no_dsstore_fails(self, tmp_path: Path, profile_store: ProfileStore) -> None:
        profile_store.save("p", _make_profile("p"))
        folder = tmp_path / "empty-folder"
        folder.mkdir()
        result = runner.invoke(app, ["diff", "p", str(folder)])
        assert result.exit_code == 1

    def test_diff_unknown_profile_fails(self, tmp_path: Path, profile_store: ProfileStore) -> None:
        folder = tmp_path / "f"
        folder.mkdir()
        result = runner.invoke(app, ["diff", "unknown-profile", str(folder)])
        assert result.exit_code == 1

    def test_diff_with_dsstore(self, tmp_path: Path, profile_store: ProfileStore) -> None:
        profile = _make_profile("my-profile")
        profile_store.save("my-profile", profile)
        folder = tmp_path / "test-folder"
        folder.mkdir()

        # Use a minimal valid DS_Store fixture
        fixtures_dir = Path(__file__).parent / "fixtures" / "DS_Stores"
        fixture_files = list(fixtures_dir.glob("*.DS_Store")) if fixtures_dir.exists() else []
        if not fixture_files:
            pytest.skip("No DS_Store fixtures available")

        import shutil

        shutil.copy(fixture_files[0], folder / ".DS_Store")

        result = runner.invoke(app, ["diff", "my-profile", str(folder)])
        assert result.exit_code == 0


class TestDoctor:
    def test_doctor_runs(self, profile_store: ProfileStore) -> None:
        with patch("finderconf.commands.doctor.BackupStore") as mock_bs:
            mock_bs.return_value.root = Path("/tmp/fake-backups")
            with patch("finderconf.commands.doctor.run_all_checks") as mock_checks:
                from finderconf.finder.environment import CheckResult, Status

                mock_checks.return_value = [
                    CheckResult(name="platform", status=Status.OK, detail="macOS"),
                ]
                result = runner.invoke(app, ["doctor"])
        assert result.exit_code == 0
        assert "platform" in result.output

    def test_doctor_exits_nonzero_on_fail(self, profile_store: ProfileStore) -> None:
        with patch("finderconf.commands.doctor.BackupStore") as mock_bs:
            mock_bs.return_value.root = Path("/tmp/fake-backups")
            with patch("finderconf.commands.doctor.run_all_checks") as mock_checks:
                from finderconf.finder.environment import CheckResult, Status

                mock_checks.return_value = [
                    CheckResult(name="backup_dir", status=Status.FAIL, detail="not writable"),
                ]
                result = runner.invoke(app, ["doctor"])
        assert result.exit_code == 1


class TestGlobalExport:
    def test_global_export_creates_profile(self, profile_store: ProfileStore) -> None:
        with patch("finderconf.commands.global_.read_global_section") as mock_read:
            from finderconf.core.profile import GlobalSection

            mock_read.return_value = GlobalSection(show_hidden_files=False)
            result = runner.invoke(app, ["global", "export", "my-global"])
        assert result.exit_code == 0
        assert profile_store.exists("my-global")

    def test_global_export_updates_existing(self, profile_store: ProfileStore) -> None:
        profile_store.save("existing", _make_profile("existing"))
        with patch("finderconf.commands.global_.read_global_section") as mock_read:
            from finderconf.core.profile import GlobalSection

            mock_read.return_value = GlobalSection(show_all_extensions=True)
            result = runner.invoke(app, ["global", "export", "existing"])
        assert result.exit_code == 0
        loaded = profile_store.load("existing")
        assert loaded.global_ is not None
        assert loaded.global_.show_all_extensions is True
