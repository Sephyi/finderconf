"""Tests for finderconf.core.paths — path safety helpers."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from finderconf.core.paths import (
    SYSTEM_PATH_PREFIXES,
    PathSafetyError,
    assert_safe_target,
    is_system_path,
    is_under_home,
    resolve_target,
)

# ---------------------------------------------------------------------------
# is_system_path
# ---------------------------------------------------------------------------


class TestIsSystemPath:
    def test_root_is_system(self) -> None:
        assert is_system_path(Path("/")) is True

    def test_system_dir_exact(self) -> None:
        assert is_system_path(Path("/System")) is True

    def test_system_dir_child(self) -> None:
        assert is_system_path(Path("/System/Library")) is True

    def test_library_exact(self) -> None:
        assert is_system_path(Path("/Library")) is True

    def test_library_child(self) -> None:
        assert is_system_path(Path("/Library/Frameworks")) is True

    def test_usr_exact(self) -> None:
        assert is_system_path(Path("/usr")) is True

    def test_usr_child(self) -> None:
        assert is_system_path(Path("/usr/local/bin")) is True

    def test_bin(self) -> None:
        assert is_system_path(Path("/bin")) is True

    def test_sbin(self) -> None:
        assert is_system_path(Path("/sbin")) is True

    def test_etc(self) -> None:
        assert is_system_path(Path("/etc")) is True

    def test_var(self) -> None:
        assert is_system_path(Path("/var")) is True

    def test_private(self) -> None:
        assert is_system_path(Path("/private")) is True

    def test_private_child(self) -> None:
        assert is_system_path(Path("/private/var")) is True

    def test_applications(self) -> None:
        assert is_system_path(Path("/Applications")) is True

    def test_applications_child(self) -> None:
        assert is_system_path(Path("/Applications/Xcode.app")) is True

    def test_home_is_not_system(self, tmp_path: Path) -> None:
        with patch.object(Path, "home", return_value=tmp_path):
            assert is_system_path(tmp_path) is False

    def test_tmp_is_not_system(self, tmp_path: Path) -> None:
        # tmp_path is typically /private/var/... which IS a system path on macOS.
        # Use a path that is genuinely not in SYSTEM_PATH_PREFIXES.
        fake_path = Path("/Users/testuser/projects/myproject")
        assert is_system_path(fake_path) is False

    def test_volumes_is_not_system(self) -> None:
        # /Volumes is not in our blocked list (we only warn, not hard-block)
        assert is_system_path(Path("/Volumes/MyDisk")) is False


# ---------------------------------------------------------------------------
# is_under_home
# ---------------------------------------------------------------------------


class TestIsUnderHome:
    def test_home_itself(self, tmp_path: Path) -> None:
        with patch.object(Path, "home", return_value=tmp_path):
            assert is_under_home(tmp_path) is True

    def test_child_of_home(self, tmp_path: Path) -> None:
        child = tmp_path / "Documents" / "project"
        child.mkdir(parents=True)
        with patch.object(Path, "home", return_value=tmp_path):
            assert is_under_home(child) is True

    def test_outside_home(self, tmp_path: Path) -> None:
        other = tmp_path.parent / "other_user"
        fake_home = tmp_path / "home"
        fake_home.mkdir()
        with patch.object(Path, "home", return_value=fake_home):
            assert is_under_home(other) is False


# ---------------------------------------------------------------------------
# resolve_target
# ---------------------------------------------------------------------------


class TestResolveTarget:
    def test_existing_dir_resolves(self, tmp_path: Path) -> None:
        result = resolve_target(tmp_path)
        assert result.is_dir()

    def test_nonexistent_raises(self) -> None:
        with pytest.raises(PathSafetyError, match="does not exist"):
            resolve_target(Path("/nonexistent/path/that/does/not/exist"))

    def test_file_raises(self, tmp_path: Path) -> None:
        f = tmp_path / "file.txt"
        f.write_text("hello")
        with pytest.raises(PathSafetyError, match="not a directory"):
            resolve_target(f)

    def test_symlink_resolved(self, tmp_path: Path) -> None:
        real_dir = tmp_path / "real"
        real_dir.mkdir()
        link = tmp_path / "link"
        link.symlink_to(real_dir)
        result = resolve_target(link)
        assert result == real_dir.resolve()

    def test_symlink_to_nonexistent_raises(self, tmp_path: Path) -> None:
        link = tmp_path / "dangling"
        link.symlink_to(tmp_path / "nonexistent")
        with pytest.raises(PathSafetyError, match="does not exist"):
            resolve_target(link)


# ---------------------------------------------------------------------------
# assert_safe_target
# ---------------------------------------------------------------------------


class TestAssertSafeTarget:
    def test_home_path_is_safe(self, tmp_path: Path) -> None:
        child = tmp_path / "safe"
        child.mkdir()
        with patch.object(Path, "home", return_value=tmp_path):
            # Should not raise
            assert_safe_target(child)

    def test_system_path_always_blocked(self) -> None:
        with pytest.raises(PathSafetyError, match="system path"):
            assert_safe_target(Path("/usr/local"))

    def test_outside_home_raises_by_default(self, tmp_path: Path) -> None:
        # Build a path that is outside the fake home
        other = tmp_path / "outside"
        other.mkdir()
        fake_home = tmp_path / "home"
        fake_home.mkdir()
        with (
            patch.object(Path, "home", return_value=fake_home),
            pytest.raises(PathSafetyError, match="outside \\$HOME"),
        ):
            assert_safe_target(other)

    def test_outside_home_allowed_with_flag(self, tmp_path: Path) -> None:
        other = tmp_path / "outside"
        other.mkdir()
        fake_home = tmp_path / "home"
        fake_home.mkdir()
        with patch.object(Path, "home", return_value=fake_home):
            # Should not raise
            assert_safe_target(other, allow_outside_home=True)

    def test_system_path_blocked_even_with_allow_outside_home(self) -> None:
        with pytest.raises(PathSafetyError, match="system path"):
            assert_safe_target(Path("/usr/local"), allow_outside_home=True)

    def test_nested_system_path_blocked(self) -> None:
        with pytest.raises(PathSafetyError, match="system path"):
            assert_safe_target(Path("/System/Library/Frameworks"))

    def test_applications_child_blocked(self) -> None:
        with pytest.raises(PathSafetyError, match="system path"):
            assert_safe_target(Path("/Applications/MyApp.app"))

    def test_symlink_to_system_path_blocked(self, tmp_path: Path) -> None:
        # Simulate a resolved path that is in a system prefix
        with pytest.raises(PathSafetyError, match="system path"):
            assert_safe_target(Path("/Library/Developer"))

    def test_all_system_prefixes_blocked(self) -> None:
        for prefix in SYSTEM_PATH_PREFIXES:
            p = Path(prefix)
            with pytest.raises(PathSafetyError, match="system path"):
                assert_safe_target(p)
