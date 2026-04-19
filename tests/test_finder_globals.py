"""Tests for finderconf.finder.globals."""

from __future__ import annotations

import plistlib
from unittest.mock import MagicMock, patch

import pytest

from finderconf.core.profile import GlobalSection, NewWindowTarget, SearchScope, ViewMode
from finderconf.finder.globals import (
    _NWT_TO_PLIST,
    _SCOPE_TO_PLIST,
    _VIEW_MODE_TO_CODE,
    apply_global_section,
    dry_run_commands,
    read_global_section,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_plist(data: dict) -> bytes:
    return plistlib.dumps(data)


# ---------------------------------------------------------------------------
# dry_run_commands — command list correctness
# ---------------------------------------------------------------------------


def test_dry_run_no_commands_for_none_fields() -> None:
    section = GlobalSection()
    cmds = dry_run_commands(section)
    assert cmds == []


def test_dry_run_show_hidden_files_true() -> None:
    section = GlobalSection(show_hidden_files=True)
    cmds = dry_run_commands(section)
    assert ["defaults", "write", "com.apple.finder", "AppleShowAllFiles", "-bool", "TRUE"] in cmds


def test_dry_run_show_hidden_files_false() -> None:
    section = GlobalSection(show_hidden_files=False)
    cmds = dry_run_commands(section)
    assert ["defaults", "write", "com.apple.finder", "AppleShowAllFiles", "-bool", "FALSE"] in cmds


def test_dry_run_show_all_extensions_uses_global_domain() -> None:
    section = GlobalSection(show_all_extensions=True)
    cmds = dry_run_commands(section)
    assert any(
        argv[:3] == ["defaults", "write", "-g"] and "AppleShowAllExtensions" in argv
        for argv in cmds
    )


@pytest.mark.parametrize("mode", list(ViewMode))
def test_dry_run_view_style_encoding(mode: ViewMode) -> None:
    section = GlobalSection(default_view_style=mode)
    cmds = dry_run_commands(section)
    expected_code = _VIEW_MODE_TO_CODE[mode]
    assert any("FXPreferredViewStyle" in argv and expected_code in argv for argv in cmds)


@pytest.mark.parametrize(
    "target",
    [
        NewWindowTarget.HOME,
        NewWindowTarget.DESKTOP,
        NewWindowTarget.DOCUMENTS,
        NewWindowTarget.ICLOUD,
        NewWindowTarget.RECENTS,
    ],
)
def test_dry_run_new_window_target_encoding(target: NewWindowTarget) -> None:
    section = GlobalSection(new_window_target=target)
    cmds = dry_run_commands(section)
    expected = _NWT_TO_PLIST[target]
    assert any("NewWindowTarget" in argv and expected in argv for argv in cmds)


def test_dry_run_custom_target_adds_path() -> None:
    section = GlobalSection(
        new_window_target=NewWindowTarget.CUSTOM,
        new_window_target_path="file:///Users/test/custom/",
    )
    cmds = dry_run_commands(section)
    # Should have NewWindowTarget command
    assert any("NewWindowTarget" in argv and "PfLo" in argv for argv in cmds)
    # Should have NewWindowTargetPath command
    custom_url = "file:///Users/test/custom/"
    assert any("NewWindowTargetPath" in argv and custom_url in argv for argv in cmds)


def test_dry_run_home_target_no_extra_path_command() -> None:
    section = GlobalSection(new_window_target=NewWindowTarget.HOME)
    cmds = dry_run_commands(section)
    # Should not inject NewWindowTargetPath commands when no path is set
    assert len([c for c in cmds if "NewWindowTargetPath" in " ".join(c)]) == 0


@pytest.mark.parametrize("scope,code", list(_SCOPE_TO_PLIST.items()))
def test_dry_run_search_scope_encoding(scope: SearchScope, code: str) -> None:
    section = GlobalSection(default_search_scope=scope)
    cmds = dry_run_commands(section)
    assert any("FXDefaultSearchScope" in argv and code in argv for argv in cmds)


def test_dry_run_remove_trash_zero_days_disables() -> None:
    section = GlobalSection(remove_trash_items_after_days=0)
    cmds = dry_run_commands(section)
    bool_cmd = next(c for c in cmds if "FXRemoveOldTrashItems" in " ".join(c) and "-bool" in c)
    assert "FALSE" in bool_cmd
    # No days command when disabled
    assert not any("FXRemoveOldTrashItemsDays" in " ".join(c) for c in cmds)


def test_dry_run_remove_trash_n_days_enables() -> None:
    section = GlobalSection(remove_trash_items_after_days=30)
    cmds = dry_run_commands(section)
    bool_cmd = next(c for c in cmds if "FXRemoveOldTrashItems" in " ".join(c) and "-bool" in c)
    assert "TRUE" in bool_cmd
    days_cmd = next(c for c in cmds if "FXRemoveOldTrashItemsDays" in " ".join(c))
    assert "30" in days_cmd


def test_dry_run_warn_on_empty_trash() -> None:
    section = GlobalSection(show_warning_before_emptying_trash=True)
    cmds = dry_run_commands(section)
    assert any("WarnOnEmptyTrash" in " ".join(c) and "TRUE" in c for c in cmds)


def test_dry_run_warn_icloud() -> None:
    section = GlobalSection(show_warning_before_removing_from_icloud=False)
    cmds = dry_run_commands(section)
    assert any("FXEnableRemoveFromICloudDriveWarning" in " ".join(c) and "FALSE" in c for c in cmds)


def test_dry_run_folders_first_windows() -> None:
    section = GlobalSection(keep_folders_on_top_in_windows=True)
    cmds = dry_run_commands(section)
    assert any("_FXSortFoldersFirst" in " ".join(c) and "TRUE" in c for c in cmds)


def test_dry_run_folders_first_sorting() -> None:
    section = GlobalSection(keep_folders_on_top_when_sorting=False)
    cmds = dry_run_commands(section)
    assert any("_FXSortFoldersFirstOnDesktop" in " ".join(c) and "FALSE" in c for c in cmds)


def test_dry_run_does_not_execute(monkeypatch) -> None:
    """dry_run_commands must never call subprocess.run."""
    with patch("finderconf.finder.globals.subprocess.run") as mock_run:
        dry_run_commands(GlobalSection(show_hidden_files=True))
        mock_run.assert_not_called()


# ---------------------------------------------------------------------------
# apply_global_section — execution
# ---------------------------------------------------------------------------


def test_apply_executes_commands() -> None:
    section = GlobalSection(show_hidden_files=True, show_all_extensions=False)
    with patch("finderconf.finder.globals.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0)
        result = apply_global_section(section, restart=False)

    # Should have executed commands equal to dry_run
    expected = dry_run_commands(section)
    assert result == expected
    assert mock_run.call_count == len(expected)


def test_apply_with_restart_kills_cfprefsd_and_finder() -> None:
    section = GlobalSection(show_hidden_files=True)
    with patch("finderconf.finder.globals.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0)
        apply_global_section(section, restart=True)

    calls = [c.args[0] for c in mock_run.call_args_list]
    assert ["killall", "cfprefsd"] in calls
    assert ["killall", "Finder"] in calls


def test_apply_without_restart_no_killall() -> None:
    section = GlobalSection(show_hidden_files=True)
    with patch("finderconf.finder.globals.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0)
        apply_global_section(section, restart=False)

    calls = [c.args[0] for c in mock_run.call_args_list]
    assert ["killall", "Finder"] not in calls
    assert ["killall", "cfprefsd"] not in calls


def test_apply_empty_section_no_commands() -> None:
    section = GlobalSection()
    with patch("finderconf.finder.globals.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0)
        result = apply_global_section(section, restart=False)
    assert result == []
    mock_run.assert_not_called()


# ---------------------------------------------------------------------------
# read_global_section — plist parsing
# ---------------------------------------------------------------------------


def _patch_plist(finder_data: dict, global_data: dict | None = None):
    """Context manager that patches _read_plist to return test data."""
    global_data = global_data or {}

    def fake_read_plist(path):
        name = path.name if hasattr(path, "name") else str(path)
        if "GlobalPreferences" in name or name == ".GlobalPreferences.plist":
            return global_data
        return finder_data

    return patch("finderconf.finder.globals._read_plist", side_effect=fake_read_plist)


def test_read_global_section_view_mode() -> None:
    with _patch_plist({"FXPreferredViewStyle": "Nlsv"}):
        result = read_global_section()
    assert result.default_view_style == ViewMode.LIST


def test_read_global_section_gallery_view() -> None:
    with _patch_plist({"FXPreferredViewStyle": "Flwv"}):
        result = read_global_section()
    assert result.default_view_style == ViewMode.GALLERY


def test_read_global_section_show_hidden() -> None:
    with _patch_plist({"AppleShowAllFiles": True}):
        result = read_global_section()
    assert result.show_hidden_files is True


def test_read_global_section_show_all_extensions_from_global_prefs() -> None:
    with _patch_plist({}, {"AppleShowAllExtensions": True}):
        result = read_global_section()
    assert result.show_all_extensions is True


def test_read_global_section_new_window_home() -> None:
    with _patch_plist({"NewWindowTarget": "PfHm"}):
        result = read_global_section()
    assert result.new_window_target == NewWindowTarget.HOME


def test_read_global_section_new_window_custom() -> None:
    with _patch_plist(
        {
            "NewWindowTarget": "PfLo",
            "NewWindowTargetPath": "file:///Users/test/folder/",
        }
    ):
        result = read_global_section()
    assert result.new_window_target == NewWindowTarget.CUSTOM
    assert result.new_window_target_path == "file:///Users/test/folder/"


def test_read_global_section_search_scope() -> None:
    with _patch_plist({"FXDefaultSearchScope": "SCev"}):
        result = read_global_section()
    assert result.default_search_scope == SearchScope.THIS_MAC


def test_read_global_section_trash_enabled() -> None:
    with _patch_plist(
        {
            "FXRemoveOldTrashItems": True,
            "FXRemoveOldTrashItemsDays": 30,
        }
    ):
        result = read_global_section()
    assert result.remove_trash_items_after_days == 30


def test_read_global_section_trash_disabled() -> None:
    with _patch_plist({"FXRemoveOldTrashItems": False}):
        result = read_global_section()
    assert result.remove_trash_items_after_days == 0


def test_read_global_section_empty_plist() -> None:
    with _patch_plist({}):
        result = read_global_section()
    assert isinstance(result, GlobalSection)
    assert result.default_view_style is None
    assert result.new_window_target is None


def test_read_global_section_unknown_view_code() -> None:
    with _patch_plist({"FXPreferredViewStyle": "????"}):
        result = read_global_section()
    assert result.default_view_style is None
