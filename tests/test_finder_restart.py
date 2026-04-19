"""Tests for finderconf.finder.restart."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from finderconf.finder.restart import NotSupportedError, is_finder_running, restart_finder

# ---------------------------------------------------------------------------
# restart_finder
# ---------------------------------------------------------------------------


def test_restart_finder_calls_killall(monkeypatch) -> None:
    calls: list[list[str]] = []

    def fake_run(argv, **kwargs):
        calls.append(argv)
        return MagicMock(returncode=0)

    monkeypatch.setattr("sys.platform", "darwin")
    with patch("finderconf.finder.restart.subprocess.run", side_effect=fake_run):
        restart_finder()

    assert any(argv == ["killall", "Finder"] for argv in calls)


def test_restart_finder_no_qlmanage_by_default(monkeypatch) -> None:
    calls: list[list[str]] = []

    def fake_run(argv, **kwargs):
        calls.append(argv)
        return MagicMock(returncode=0)

    monkeypatch.setattr("sys.platform", "darwin")
    with patch("finderconf.finder.restart.subprocess.run", side_effect=fake_run):
        restart_finder(clear_quicklook_cache=False)

    assert not any("qlmanage" in str(argv) for argv in calls)


def test_restart_finder_clears_quicklook_cache(monkeypatch) -> None:
    calls: list[list[str]] = []

    def fake_run(argv, **kwargs):
        calls.append(argv)
        return MagicMock(returncode=0)

    monkeypatch.setattr("sys.platform", "darwin")
    with patch("finderconf.finder.restart.subprocess.run", side_effect=fake_run):
        restart_finder(clear_quicklook_cache=True)

    assert any(argv == ["qlmanage", "-r", "cache"] for argv in calls)
    assert any(argv == ["killall", "Finder"] for argv in calls)


def test_restart_finder_not_darwin_raises(monkeypatch) -> None:
    monkeypatch.setattr("sys.platform", "linux")
    with pytest.raises(NotSupportedError, match="macOS"):
        restart_finder()


def test_restart_finder_not_darwin_no_subprocess(monkeypatch) -> None:
    monkeypatch.setattr("sys.platform", "win32")
    with patch("finderconf.finder.restart.subprocess.run") as mock_run:
        with pytest.raises(NotSupportedError):
            restart_finder()
        mock_run.assert_not_called()


# ---------------------------------------------------------------------------
# is_finder_running
# ---------------------------------------------------------------------------


def test_is_finder_running_true() -> None:
    with patch("finderconf.finder.restart.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0)
        result = is_finder_running()
    assert result is True
    mock_run.assert_called_once_with(
        ["pgrep", "-xq", "Finder"],
        check=False,
        capture_output=True,
        text=True,
    )


def test_is_finder_running_false() -> None:
    with patch("finderconf.finder.restart.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=1)
        result = is_finder_running()
    assert result is False


def test_is_finder_running_nonzero_returncode() -> None:
    with patch("finderconf.finder.restart.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=2)
        result = is_finder_running()
    assert result is False
