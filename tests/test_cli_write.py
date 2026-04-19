"""Tests for write CLI subcommands: export, apply, set, restore."""

from __future__ import annotations

import shutil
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
    monkeypatch.setattr("finderconf.commands.export.ProfileStore", lambda: store)
    monkeypatch.setattr("finderconf.commands.apply.ProfileStore", lambda: store)
    monkeypatch.setattr("finderconf.commands.set_.ProfileStore", lambda: store)
    return store


class TestExport:
    def test_export_no_dsstore_fails(self, tmp_path: Path, profile_store: ProfileStore) -> None:
        folder = tmp_path / "empty"
        folder.mkdir()
        result = runner.invoke(app, ["export", str(folder), "test-export"])
        assert result.exit_code == 1
        combined = (result.stderr or "") + (result.output or "")
        assert "No Finder view settings" in combined

    def test_export_with_dsstore(self, tmp_path: Path, profile_store: ProfileStore) -> None:
        folder = tmp_path / "with-dsstore"
        folder.mkdir()
        fixtures_dir = Path(__file__).parent / "fixtures" / "DS_Stores"
        fixture_files = list(fixtures_dir.glob("*.DS_Store")) if fixtures_dir.exists() else []
        if not fixture_files:
            pytest.skip("No DS_Store fixtures available")

        shutil.copy(fixture_files[0], folder / ".DS_Store")
        result = runner.invoke(app, ["export", str(folder), "exported-profile"])
        assert result.exit_code == 0
        assert profile_store.exists("exported-profile")

    def test_export_overwrite_flag(self, tmp_path: Path, profile_store: ProfileStore) -> None:
        folder = tmp_path / "f2"
        folder.mkdir()
        fixtures_dir = Path(__file__).parent / "fixtures" / "DS_Stores"
        fixture_files = list(fixtures_dir.glob("*.DS_Store")) if fixtures_dir.exists() else []
        if not fixture_files:
            pytest.skip("No DS_Store fixtures available")

        shutil.copy(fixture_files[0], folder / ".DS_Store")
        runner.invoke(app, ["export", str(folder), "my-profile"])
        # Second time without --overwrite should fail
        result = runner.invoke(app, ["export", str(folder), "my-profile"])
        assert result.exit_code == 1

        # With --overwrite should succeed
        result = runner.invoke(app, ["export", str(folder), "my-profile", "--overwrite"])
        assert result.exit_code == 0


class TestApply:
    def test_apply_unknown_profile_fails(self, tmp_path: Path, profile_store: ProfileStore) -> None:
        folder = tmp_path / "target"
        folder.mkdir()
        result = runner.invoke(app, ["apply", "nonexistent", str(folder)])
        assert result.exit_code == 1

    def test_apply_dry_run(self, tmp_path: Path, profile_store: ProfileStore) -> None:
        profile_store.save("my-p", _make_profile("my-p"))
        folder = tmp_path / "target"
        folder.mkdir()
        sub = folder / "sub"
        sub.mkdir()

        with patch("finderconf.commands.apply.execute_apply") as mock_execute:
            from finderconf.core.apply_engine import ApplyAction, ApplyReport

            mock_execute.return_value = ApplyReport(
                actions=(ApplyAction(path=sub, action="write"),),
                backups=(),
                errors=(),
            )
            result = runner.invoke(app, ["apply", "my-p", str(folder), "--dry-run"])

        assert result.exit_code == 0
        assert "Dry run" in result.output or "dry" in result.output.lower()

    def test_apply_no_restart_flag(self, tmp_path: Path, profile_store: ProfileStore) -> None:
        profile_store.save("p", _make_profile("p"))
        folder = tmp_path / "target"
        folder.mkdir()

        with patch("finderconf.commands.apply.execute_apply") as mock_execute:
            from finderconf.core.apply_engine import ApplyReport

            mock_execute.return_value = ApplyReport(actions=(), backups=(), errors=())
            runner.invoke(app, ["apply", "p", str(folder), "--no-restart"])
            call_kwargs = mock_execute.call_args
        # restart kwarg should be False
        assert call_kwargs.kwargs.get("restart") is False

    def test_apply_with_errors_exits_nonzero(
        self, tmp_path: Path, profile_store: ProfileStore
    ) -> None:
        profile_store.save("p2", _make_profile("p2"))
        folder = tmp_path / "t"
        folder.mkdir()

        with patch("finderconf.commands.apply.execute_apply") as mock_execute:
            from finderconf.core.apply_engine import ApplyReport

            mock_execute.return_value = ApplyReport(
                actions=(),
                backups=(),
                errors=((folder, "something went wrong"),),
            )
            result = runner.invoke(app, ["apply", "p2", str(folder)])

        assert result.exit_code == 1


class TestSet:
    def test_set_existing_key(self, tmp_path: Path, profile_store: ProfileStore) -> None:
        profile_store.save("editable", _make_profile("editable"))
        result = runner.invoke(app, ["set", "editable", "view.mode", "icon"])
        assert result.exit_code == 0
        loaded = profile_store.load("editable")
        assert loaded.view is not None
        assert loaded.view.mode == ViewMode.ICON

    def test_set_invalid_key_fails(self, tmp_path: Path, profile_store: ProfileStore) -> None:
        profile_store.save("prof", _make_profile("prof"))
        result = runner.invoke(app, ["set", "prof", "nonexistent.key", "value"])
        assert result.exit_code == 1

    def test_set_unknown_profile_fails(self, tmp_path: Path, profile_store: ProfileStore) -> None:
        result = runner.invoke(app, ["set", "ghost", "view.mode", "icon"])
        assert result.exit_code == 1

    def test_set_column_width(self, tmp_path: Path, profile_store: ProfileStore) -> None:
        profile_store.save("cols", _make_profile("cols"))
        result = runner.invoke(app, ["set", "cols", "list_view.columns.name.width", "400"])
        assert result.exit_code == 0
        loaded = profile_store.load("cols")
        assert loaded.list_view is not None
        col = next(c for c in loaded.list_view.columns if c.id == ColumnId.NAME)
        assert col.width == 400


class TestRestore:
    def test_restore_lists_backups(self, tmp_path: Path) -> None:
        folder = tmp_path / "target"
        folder.mkdir()
        with patch("finderconf.commands.restore.BackupStore") as mock_bs_cls:
            mock_bs = MagicMock()
            mock_bs.list_backups.return_value = []
            mock_bs_cls.return_value = mock_bs
            result = runner.invoke(app, ["restore", str(folder)])
        assert result.exit_code == 0

    def test_restore_last_no_backup(self, tmp_path: Path) -> None:
        folder = tmp_path / "target"
        folder.mkdir()
        with patch("finderconf.commands.restore.BackupStore") as mock_bs_cls:
            mock_bs = MagicMock()
            mock_bs.latest.return_value = None
            mock_bs_cls.return_value = mock_bs
            result = runner.invoke(app, ["restore", str(folder), "--last"])
        assert result.exit_code == 1

    def test_restore_clean_no_dsstore(self, tmp_path: Path) -> None:
        folder = tmp_path / "target"
        folder.mkdir()
        result = runner.invoke(app, ["restore", str(folder), "--clean", "--force"])
        assert result.exit_code == 0

    def test_restore_clean_removes_dsstore(self, tmp_path: Path) -> None:
        folder = tmp_path / "target"
        folder.mkdir()
        ds_path = folder / ".DS_Store"
        ds_path.write_bytes(b"fake ds store")
        result = runner.invoke(app, ["restore", str(folder), "--clean", "--force"])
        assert result.exit_code == 0
        assert not ds_path.exists()
