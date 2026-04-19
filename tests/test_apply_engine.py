"""Tests for finderconf.core.apply_engine — recursive apply with backup/dry-run/lock."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import pytest

from finderconf.core.apply_engine import (
    ApplyEngineError,
    ApplyPlan,
    execute_apply,
    plan_apply,
)
from finderconf.core.paths import PathSafetyError
from finderconf.core.profile import (
    ColumnId,
    ListView,
    ListViewColumn,
    Meta,
    Profile,
    View,
    ViewMode,
    Window,
)
from finderconf.storage.backup_store import BackupStore

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def _meta(name: str = "test") -> Meta:
    now = datetime(2026, 4, 19, 12, 0, 0, tzinfo=UTC)
    return Meta(name=name, created_at=now, updated_at=now)


def _simple_profile() -> Profile:
    return Profile(
        meta=_meta(),
        view=View(mode=ViewMode.LIST),
        list_view=ListView(
            sort_column=ColumnId.NAME,
            sort_ascending=True,
            columns=[ListViewColumn(id=ColumnId.NAME, visible=True, width=200)],
        ),
        window=Window(sidebar_width=200),
    )


def _make_tree(root: Path, structure: dict) -> None:
    """Recursively create directories from a nested dict of {name: {children}}."""
    for name, children in structure.items():
        child = root / name
        child.mkdir(parents=True, exist_ok=True)
        if children:
            _make_tree(child, children)


# ---------------------------------------------------------------------------
# plan_apply: depth
# ---------------------------------------------------------------------------


class TestPlanApplyDepth:
    def test_depth_none_unlimited(self, tmp_path: Path) -> None:
        _make_tree(tmp_path, {"a": {"b": {"c": {}}}, "d": {}})
        with patch.object(Path, "home", return_value=tmp_path):
            plan = ApplyPlan(target=tmp_path, include_target=False, depth=None)
            actions = plan_apply(plan)
        write_actions = [a for a in actions if a.action == "write"]
        paths = {a.path.name for a in write_actions}
        assert "a" in paths
        assert "b" in paths
        assert "c" in paths
        assert "d" in paths

    def test_depth_1_only_direct_children(self, tmp_path: Path) -> None:
        _make_tree(tmp_path, {"a": {"b": {}}, "c": {}})
        with patch.object(Path, "home", return_value=tmp_path):
            plan = ApplyPlan(target=tmp_path, include_target=False, depth=1)
            actions = plan_apply(plan)
        write_paths = {a.path.name for a in actions if a.action == "write"}
        assert "a" in write_paths
        assert "c" in write_paths
        assert "b" not in write_paths  # depth exceeded

    def test_depth_0_no_children(self, tmp_path: Path) -> None:
        _make_tree(tmp_path, {"a": {}, "b": {}})
        with patch.object(Path, "home", return_value=tmp_path):
            plan = ApplyPlan(target=tmp_path, include_target=False, depth=0)
            actions = plan_apply(plan)
        write_paths = [a.path for a in actions if a.action == "write"]
        assert write_paths == []

    def test_depth_0_with_include_target(self, tmp_path: Path) -> None:
        _make_tree(tmp_path, {"a": {}})
        with patch.object(Path, "home", return_value=tmp_path):
            plan = ApplyPlan(target=tmp_path, include_target=True, depth=0)
            actions = plan_apply(plan)
        write_paths = {a.path for a in actions if a.action == "write"}
        assert tmp_path.resolve() in write_paths
        # "a" should NOT appear (depth=0 means no BFS children)
        child_paths = {a.path.name for a in actions if a.action == "write"}
        assert "a" not in child_paths


# ---------------------------------------------------------------------------
# plan_apply: filter_glob
# ---------------------------------------------------------------------------


class TestPlanApplyFilter:
    def test_filter_glob_matches_names(self, tmp_path: Path) -> None:
        _make_tree(tmp_path, {"src": {}, "tests": {}, "docs": {}})
        with patch.object(Path, "home", return_value=tmp_path):
            plan = ApplyPlan(target=tmp_path, include_target=False, depth=1, filter_glob="s*")
            actions = plan_apply(plan)
        write_names = {a.path.name for a in actions if a.action == "write"}
        assert "src" in write_names
        assert "docs" not in write_names

    def test_filter_glob_star_matches_all(self, tmp_path: Path) -> None:
        _make_tree(tmp_path, {"a": {}, "b": {}, "c": {}})
        with patch.object(Path, "home", return_value=tmp_path):
            plan = ApplyPlan(target=tmp_path, include_target=False, depth=1, filter_glob="*")
            actions = plan_apply(plan)
        write_names = {a.path.name for a in actions if a.action == "write"}
        assert write_names == {"a", "b", "c"}

    def test_filter_glob_no_match_gives_skip(self, tmp_path: Path) -> None:
        _make_tree(tmp_path, {"alpha": {}})
        with patch.object(Path, "home", return_value=tmp_path):
            plan = ApplyPlan(target=tmp_path, include_target=False, depth=1, filter_glob="zzz*")
            actions = plan_apply(plan)
        skip_actions = [a for a in actions if a.action == "skip"]
        assert any(a.path.name == "alpha" for a in skip_actions)


# ---------------------------------------------------------------------------
# plan_apply: include_target
# ---------------------------------------------------------------------------


class TestPlanApplyIncludeTarget:
    def test_include_target_false(self, tmp_path: Path) -> None:
        with patch.object(Path, "home", return_value=tmp_path):
            plan = ApplyPlan(target=tmp_path, include_target=False, depth=0)
            actions = plan_apply(plan)
        assert not any(a.path == tmp_path.resolve() for a in actions)

    def test_include_target_true(self, tmp_path: Path) -> None:
        with patch.object(Path, "home", return_value=tmp_path):
            plan = ApplyPlan(target=tmp_path, include_target=True, depth=0)
            actions = plan_apply(plan)
        write_paths = [a.path for a in actions if a.action == "write"]
        assert tmp_path.resolve() in write_paths


# ---------------------------------------------------------------------------
# plan_apply: hidden directory skipping
# ---------------------------------------------------------------------------


class TestPlanApplyHiddenDirs:
    def test_hidden_dirs_skipped(self, tmp_path: Path) -> None:
        _make_tree(tmp_path, {".hidden": {}, "visible": {}})
        with patch.object(Path, "home", return_value=tmp_path):
            plan = ApplyPlan(target=tmp_path, include_target=False, depth=1)
            actions = plan_apply(plan)
        action_names = {a.path.name for a in actions}
        assert ".hidden" not in action_names
        assert "visible" in action_names


# ---------------------------------------------------------------------------
# execute_apply: dry_run
# ---------------------------------------------------------------------------


class TestExecuteApplyDryRun:
    def test_dry_run_writes_no_files(self, tmp_path: Path) -> None:
        _make_tree(tmp_path, {"a": {}, "b": {}})
        profile = _simple_profile()
        backup_store = BackupStore(root=tmp_path / "backups")

        with patch.object(Path, "home", return_value=tmp_path):
            plan = ApplyPlan(target=tmp_path, include_target=False, depth=1, dry_run=True)
            report = execute_apply(
                profile, plan, restart=False, backup_store=backup_store, state_dir=tmp_path
            )

        # No .DS_Store files created
        assert not (tmp_path / "a" / ".DS_Store").exists()
        assert not (tmp_path / "b" / ".DS_Store").exists()
        # No backups
        assert report.backups == ()
        # Actions are still reported
        write_actions = [a for a in report.actions if a.action == "write"]
        assert len(write_actions) >= 2

    def test_dry_run_no_restart(self, tmp_path: Path) -> None:
        _make_tree(tmp_path, {"a": {}})
        profile = _simple_profile()

        with patch.object(Path, "home", return_value=tmp_path):
            plan = ApplyPlan(target=tmp_path, include_target=False, depth=1, dry_run=True)
            with patch("finderconf.core.apply_engine.restart_finder") as mock_restart:
                execute_apply(profile, plan, restart=True, state_dir=tmp_path)
                mock_restart.assert_not_called()


# ---------------------------------------------------------------------------
# execute_apply: real writes + backup
# ---------------------------------------------------------------------------


class TestExecuteApplyWrites:
    def test_writes_dsstore_files(self, tmp_path: Path) -> None:
        # Finder stores per-child view settings in the PARENT's .DS_Store
        # keyed by the child's name; the apply engine writes there.
        _make_tree(tmp_path, {"a": {}, "b": {}})
        profile = _simple_profile()
        backup_root = tmp_path / "backups"
        backup_store = BackupStore(root=backup_root)

        with patch.object(Path, "home", return_value=tmp_path):
            plan = ApplyPlan(target=tmp_path, include_target=False, depth=1)
            report = execute_apply(
                profile, plan, restart=False, backup_store=backup_store, state_dir=tmp_path
            )

        # Both child writes target the same parent .DS_Store.
        parent_store = tmp_path / ".DS_Store"
        assert parent_store.exists()
        assert report.errors == ()

        # Verify the parent store contains records for both children.
        from ds_store import DSStore as _DSStore  # noqa: PLC0415  test-local

        with _DSStore.open(str(parent_store), "r") as s:
            filenames = {e.filename for e in s}
        assert {"a", "b"}.issubset(filenames)

    def test_backup_created_for_existing_dsstore(self, tmp_path: Path) -> None:
        # The parent's .DS_Store is what the engine mutates, so that's what
        # gets backed up before the first write.
        (tmp_path / "child").mkdir()
        (tmp_path / ".DS_Store").write_bytes(b"dummy")

        profile = _simple_profile()
        backup_root = tmp_path / "backups"
        backup_store = BackupStore(root=backup_root)

        with patch.object(Path, "home", return_value=tmp_path):
            plan = ApplyPlan(target=tmp_path, include_target=False, depth=1)
            report = execute_apply(
                profile, plan, restart=False, backup_store=backup_store, state_dir=tmp_path
            )

        assert len(report.backups) == 1
        assert report.backups[0].exists()

    def test_no_backup_flag(self, tmp_path: Path) -> None:
        child = tmp_path / "child"
        child.mkdir()
        (child / ".DS_Store").write_bytes(b"dummy")

        profile = _simple_profile()
        backup_root = tmp_path / "backups"
        backup_store = BackupStore(root=backup_root)

        with patch.object(Path, "home", return_value=tmp_path):
            plan = ApplyPlan(target=tmp_path, include_target=False, depth=1, no_backup=True)
            report = execute_apply(
                profile, plan, restart=False, backup_store=backup_store, state_dir=tmp_path
            )

        assert report.backups == ()


# ---------------------------------------------------------------------------
# execute_apply: system-path rejection
# ---------------------------------------------------------------------------


class TestSystemPathRejection:
    def test_system_path_raises(self) -> None:
        with pytest.raises(PathSafetyError):
            plan = ApplyPlan(target=Path("/usr/local"), allow_outside_home=True)
            plan_apply(plan)

    def test_root_path_raises(self) -> None:
        with pytest.raises(PathSafetyError):
            plan = ApplyPlan(target=Path("/"), allow_outside_home=True)
            plan_apply(plan)


# ---------------------------------------------------------------------------
# execute_apply: file lock
# ---------------------------------------------------------------------------


class TestFileLock:
    def test_second_apply_raises_when_locked(self, tmp_path: Path) -> None:
        """Verify that execute_apply raises when flock returns EAGAIN (lock busy)."""
        import errno as _errno

        profile = _simple_profile()

        def _flock_eagain(fd: int, operation: int) -> None:
            raise OSError(_errno.EAGAIN, "Resource temporarily unavailable")

        with patch.object(Path, "home", return_value=tmp_path):
            plan = ApplyPlan(target=tmp_path, include_target=False, depth=0)
            with (
                patch("finderconf.core.apply_engine.fcntl.flock", side_effect=_flock_eagain),
                pytest.raises(ApplyEngineError, match="another finderconf apply is running"),
            ):
                execute_apply(profile, plan, restart=False, state_dir=tmp_path)


# ---------------------------------------------------------------------------
# execute_apply: volume warning
# ---------------------------------------------------------------------------


class TestVolumeWarning:
    def test_icloud_path_warns_without_force(self, tmp_path: Path) -> None:
        """Path under ~/Library/Mobile Documents should produce warn-volume and skip write."""
        icloud_root = tmp_path / "Library" / "Mobile Documents"
        icloud_dir = icloud_root / "com~apple~CloudDocs" / "project"
        icloud_dir.mkdir(parents=True)

        with patch.object(Path, "home", return_value=tmp_path):
            plan = ApplyPlan(
                target=icloud_dir,
                include_target=True,
                depth=0,
                allow_outside_home=True,
                force=False,
            )
            actions = plan_apply(plan)

        warn_actions = [a for a in actions if a.action == "warn-volume"]
        write_actions = [a for a in actions if a.action == "write"]
        assert len(warn_actions) >= 1
        assert len(write_actions) == 0  # no write without force

    def test_icloud_path_writes_with_force(self, tmp_path: Path) -> None:
        """With force=True, warn-volume is emitted AND a write action is added."""
        icloud_root = tmp_path / "Library" / "Mobile Documents"
        icloud_dir = icloud_root / "project"
        icloud_dir.mkdir(parents=True)

        with patch.object(Path, "home", return_value=tmp_path):
            plan = ApplyPlan(
                target=icloud_dir,
                include_target=True,
                depth=0,
                allow_outside_home=True,
                force=True,
            )
            actions = plan_apply(plan)

        warn_actions = [a for a in actions if a.action == "warn-volume"]
        write_actions = [a for a in actions if a.action == "write"]
        assert len(warn_actions) >= 1
        assert len(write_actions) >= 1  # write despite warning


# ---------------------------------------------------------------------------
# execute_apply: per-directory error isolation
# ---------------------------------------------------------------------------


class TestPerDirectoryErrorIsolation:
    def test_one_write_failure_does_not_stop_others(self, tmp_path: Path) -> None:
        """If write_view_for raises for one dir, the engine continues with others."""
        dirs = ["a", "b", "c"]
        for d in dirs:
            (tmp_path / d).mkdir()

        profile = _simple_profile()
        fail_dir = (tmp_path / "b").resolve()

        call_log: list[Path] = []

        def _patched_write(directory: Path, _profile: Profile) -> Path:
            call_log.append(directory.resolve())
            if directory.resolve() == fail_dir:
                raise OSError("simulated write failure")
            return directory.parent / ".DS_Store"

        with patch.object(Path, "home", return_value=tmp_path):
            plan = ApplyPlan(target=tmp_path, include_target=False, depth=1)
            with patch("finderconf.core.apply_engine.write_view_for", side_effect=_patched_write):
                report = execute_apply(profile, plan, restart=False, state_dir=tmp_path)

        # Error captured for "b"
        error_paths = {e[0].resolve() for e in report.errors}
        assert fail_dir in error_paths

        # All three dirs attempted
        assert len(call_log) == 3
        # Only one error
        assert len(report.errors) == 1


# ---------------------------------------------------------------------------
# execute_apply: Finder restart
# ---------------------------------------------------------------------------


class TestFinderRestart:
    def test_restart_called_when_enabled(self, tmp_path: Path) -> None:
        child = tmp_path / "child"
        child.mkdir()
        profile = _simple_profile()

        with patch.object(Path, "home", return_value=tmp_path):
            plan = ApplyPlan(target=tmp_path, include_target=False, depth=1)
            with patch("finderconf.core.apply_engine.restart_finder") as mock_restart:
                execute_apply(profile, plan, restart=True, state_dir=tmp_path)
                mock_restart.assert_called_once()

    def test_restart_not_called_when_disabled(self, tmp_path: Path) -> None:
        child = tmp_path / "child"
        child.mkdir()
        profile = _simple_profile()

        with patch.object(Path, "home", return_value=tmp_path):
            plan = ApplyPlan(target=tmp_path, include_target=False, depth=1)
            with patch("finderconf.core.apply_engine.restart_finder") as mock_restart:
                execute_apply(profile, plan, restart=False, state_dir=tmp_path)
                mock_restart.assert_not_called()

    def test_restart_not_called_on_dry_run(self, tmp_path: Path) -> None:
        child = tmp_path / "child"
        child.mkdir()
        profile = _simple_profile()

        with patch.object(Path, "home", return_value=tmp_path):
            plan = ApplyPlan(target=tmp_path, include_target=False, depth=1, dry_run=True)
            with patch("finderconf.core.apply_engine.restart_finder") as mock_restart:
                execute_apply(profile, plan, restart=True, state_dir=tmp_path)
                mock_restart.assert_not_called()
