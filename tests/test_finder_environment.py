"""Tests for finderconf.finder.environment."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from finderconf.finder.environment import (
    CheckResult,
    Status,
    check_backup_dir_writable,
    check_ds_store_version,
    check_dsstore_network_stores_disabled,
    check_finder_running,
    check_platform,
    check_profile_store_readable,
    run_all_checks,
)

# ---------------------------------------------------------------------------
# check_platform
# ---------------------------------------------------------------------------


def test_check_platform_darwin(monkeypatch) -> None:
    monkeypatch.setattr("sys.platform", "darwin")
    result = check_platform()
    assert result.status == Status.OK
    assert result.name == "platform"


def test_check_platform_non_darwin(monkeypatch) -> None:
    monkeypatch.setattr("sys.platform", "linux")
    result = check_platform()
    assert result.status == Status.FAIL
    assert "macOS" in result.detail or "platform" in result.detail


def test_check_platform_windows(monkeypatch) -> None:
    monkeypatch.setattr("sys.platform", "win32")
    result = check_platform()
    assert result.status == Status.FAIL


# ---------------------------------------------------------------------------
# check_finder_running
# ---------------------------------------------------------------------------


def test_check_finder_running_ok() -> None:
    with patch("finderconf.finder.environment.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0)
        result = check_finder_running()
    assert result.status == Status.OK
    assert result.name == "finder_running"


def test_check_finder_running_warn() -> None:
    with patch("finderconf.finder.environment.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=1)
        result = check_finder_running()
    assert result.status == Status.WARN
    assert "immediately" in result.detail


def test_check_finder_running_correct_argv() -> None:
    with patch("finderconf.finder.environment.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0)
        check_finder_running()
    mock_run.assert_called_once_with(
        ["pgrep", "-xq", "Finder"],
        check=False,
        capture_output=True,
        text=True,
    )


# ---------------------------------------------------------------------------
# check_dsstore_network_stores_disabled
# ---------------------------------------------------------------------------


def test_dsstore_network_stores_not_set() -> None:
    with patch("finderconf.finder.environment.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=1, stdout="", stderr="")
        result = check_dsstore_network_stores_disabled()
    assert result.status == Status.OK


@pytest.mark.parametrize("value", ["1", "true", "TRUE", "True", "yes", "YES"])
def test_dsstore_network_stores_set_warns(value: str) -> None:
    with patch("finderconf.finder.environment.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0, stdout=value, stderr="")
        result = check_dsstore_network_stores_disabled()
    assert result.status == Status.WARN
    assert "silently dropped" in result.detail


def test_dsstore_network_stores_false_ok() -> None:
    with patch("finderconf.finder.environment.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0, stdout="0", stderr="")
        result = check_dsstore_network_stores_disabled()
    assert result.status == Status.OK


# ---------------------------------------------------------------------------
# check_backup_dir_writable
# ---------------------------------------------------------------------------


def test_backup_dir_writable_ok(tmp_path: Path) -> None:
    backup_root = tmp_path / "backups"
    result = check_backup_dir_writable(backup_root)
    assert result.status == Status.OK
    assert result.name == "backup_dir_writable"


def test_backup_dir_writable_fail() -> None:
    # Use a path under a non-existent read-only location
    with patch("finderconf.finder.environment.Path.mkdir", side_effect=PermissionError("denied")):
        result = check_backup_dir_writable(Path("/root/impossible/path"))
    assert result.status == Status.FAIL


# ---------------------------------------------------------------------------
# check_profile_store_readable
# ---------------------------------------------------------------------------


def test_profile_store_readable_ok(tmp_path: Path) -> None:
    profiles = tmp_path / "profiles"
    result = check_profile_store_readable(profiles)
    assert result.status == Status.OK
    assert result.name == "profile_store_readable"
    assert profiles.exists()


def test_profile_store_readable_fail() -> None:
    with patch("finderconf.finder.environment.Path.mkdir", side_effect=PermissionError("denied")):
        result = check_profile_store_readable(Path("/root/impossible/profiles"))
    assert result.status == Status.FAIL


# ---------------------------------------------------------------------------
# check_ds_store_version
# ---------------------------------------------------------------------------


def test_ds_store_version_ok() -> None:
    result = check_ds_store_version()
    # ds_store and mac_alias must be installed in the project
    assert result.name == "ds_store_version"
    assert result.status in (Status.OK, Status.FAIL)


def test_ds_store_version_import_error() -> None:
    import builtins

    real_import = builtins.__import__

    def mock_import(name, *args, **kwargs):
        if name in ("ds_store", "mac_alias"):
            raise ImportError(f"No module named '{name}'")
        return real_import(name, *args, **kwargs)

    with patch("builtins.__import__", side_effect=mock_import):
        result = check_ds_store_version()
    assert result.status == Status.FAIL
    assert "not importable" in result.detail


# ---------------------------------------------------------------------------
# run_all_checks
# ---------------------------------------------------------------------------


def test_run_all_checks_returns_list(tmp_path: Path) -> None:
    results = run_all_checks(
        profiles_root=tmp_path / "profiles",
        backup_root=tmp_path / "backups",
    )
    assert isinstance(results, list)
    assert len(results) >= 5
    for r in results:
        assert isinstance(r, CheckResult)
        assert isinstance(r.status, Status)


def test_run_all_checks_default_paths() -> None:
    """run_all_checks with no args must not raise."""
    results = run_all_checks()
    assert len(results) >= 5


def test_run_all_checks_all_names_unique(tmp_path: Path) -> None:
    results = run_all_checks(
        profiles_root=tmp_path / "profiles",
        backup_root=tmp_path / "backups",
    )
    names = [r.name for r in results]
    assert len(names) == len(set(names)), "Check names must be unique"
