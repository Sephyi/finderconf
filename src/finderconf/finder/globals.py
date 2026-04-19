"""Read and write global Finder preferences via plistlib and defaults CLI."""

from __future__ import annotations

import plistlib
import subprocess
from pathlib import Path

from finderconf.core.profile import GlobalSection, NewWindowTarget, SearchScope, ViewMode

__all__ = [
    "GlobalsError",
    "apply_global_section",
    "dry_run_commands",
    "read_global_section",
]

_FINDER_PLIST = Path.home() / "Library" / "Preferences" / "com.apple.finder.plist"
_GLOBAL_PLIST = Path.home() / "Library" / "Preferences" / ".GlobalPreferences.plist"

# ViewMode -> Finder plist view-style code
_VIEW_MODE_TO_CODE: dict[ViewMode, str] = {
    ViewMode.LIST: "Nlsv",
    ViewMode.ICON: "icnv",
    ViewMode.COLUMN: "clmv",
    ViewMode.GALLERY: "Flwv",
}

_CODE_TO_VIEW_MODE: dict[str, ViewMode] = {v: k for k, v in _VIEW_MODE_TO_CODE.items()}

# NewWindowTarget -> (domain key, plist value)
_NWT_TO_PLIST: dict[NewWindowTarget, str] = {
    NewWindowTarget.HOME: "PfHm",
    NewWindowTarget.DESKTOP: "PfDe",
    NewWindowTarget.DOCUMENTS: "PfDo",
    NewWindowTarget.ICLOUD: "PfID",
    NewWindowTarget.RECENTS: "PfAF",
    NewWindowTarget.CUSTOM: "PfLo",
}

_PLIST_TO_NWT: dict[str, NewWindowTarget] = {v: k for k, v in _NWT_TO_PLIST.items()}

# SearchScope -> plist value
_SCOPE_TO_PLIST: dict[SearchScope, str] = {
    SearchScope.CURRENT: "SCcf",
    SearchScope.THIS_MAC: "SCev",
    SearchScope.PREVIOUS: "SCsp",
}

_PLIST_TO_SCOPE: dict[str, SearchScope] = {v: k for k, v in _SCOPE_TO_PLIST.items()}


class GlobalsError(Exception):
    """Raised when global Finder preference operations fail."""


def _read_plist(path: Path) -> dict:
    """Read a binary or XML plist file; return empty dict if missing."""
    if not path.exists():
        return {}
    try:
        return plistlib.loads(path.read_bytes())
    except Exception:
        return {}


def read_global_section() -> GlobalSection:
    """Read com.apple.finder.plist and .GlobalPreferences.plist into a GlobalSection."""
    finder = _read_plist(_FINDER_PLIST)
    global_prefs = _read_plist(_GLOBAL_PLIST)

    # show_hidden_files lives in finder plist
    show_hidden = finder.get("AppleShowAllFiles")
    # show_all_extensions lives in NSGlobalDomain
    show_all_ext = global_prefs.get("AppleShowAllExtensions")

    view_code = finder.get("FXPreferredViewStyle")
    default_view = _CODE_TO_VIEW_MODE.get(view_code) if view_code else None

    nwt_code = finder.get("NewWindowTarget")
    new_window_target = _PLIST_TO_NWT.get(nwt_code) if nwt_code else None
    new_window_target_path = finder.get("NewWindowTargetPath")

    scope_code = finder.get("FXDefaultSearchScope")
    search_scope = _PLIST_TO_SCOPE.get(scope_code) if scope_code else None

    # Trash: FXRemoveOldTrashItems (bool) + FXRemoveOldTrashItemsDays (int)
    remove_trash_enabled = finder.get("FXRemoveOldTrashItems", False)
    remove_trash_days_raw = finder.get("FXRemoveOldTrashItemsDays")
    if remove_trash_enabled and remove_trash_days_raw is not None:
        remove_trash_days: int | None = int(remove_trash_days_raw)
    elif remove_trash_enabled:
        remove_trash_days = 30  # default
    else:
        remove_trash_days = 0

    warn_trash = finder.get("WarnOnEmptyTrash")
    warn_icloud = finder.get("FXEnableRemoveFromICloudDriveWarning")
    folders_first_windows = finder.get("_FXSortFoldersFirst")
    folders_first_desktop = finder.get("_FXSortFoldersFirstOnDesktop")

    return GlobalSection(
        show_hidden_files=bool(show_hidden) if show_hidden is not None else None,
        show_all_extensions=bool(show_all_ext) if show_all_ext is not None else None,
        default_view_style=default_view,
        new_window_target=new_window_target,
        new_window_target_path=new_window_target_path,
        default_search_scope=search_scope,
        remove_trash_items_after_days=remove_trash_days,
        show_warning_before_emptying_trash=bool(warn_trash) if warn_trash is not None else None,
        show_warning_before_removing_from_icloud=(
            bool(warn_icloud) if warn_icloud is not None else None
        ),
        keep_folders_on_top_in_windows=bool(folders_first_windows)
        if folders_first_windows is not None
        else None,
        keep_folders_on_top_when_sorting=bool(folders_first_desktop)
        if folders_first_desktop is not None
        else None,
    )


def dry_run_commands(section: GlobalSection) -> list[list[str]]:
    """Return the list of defaults write argv lists that would be run for section.

    Does NOT execute any commands.
    """
    cmds: list[list[str]] = []

    if section.show_hidden_files is not None:
        cmds.append(
            [
                "defaults",
                "write",
                "com.apple.finder",
                "AppleShowAllFiles",
                "-bool",
                str(section.show_hidden_files).upper(),
            ]
        )

    if section.show_all_extensions is not None:
        cmds.append(
            [
                "defaults",
                "write",
                "-g",
                "AppleShowAllExtensions",
                "-bool",
                str(section.show_all_extensions).upper(),
            ]
        )

    if section.default_view_style is not None:
        code = _VIEW_MODE_TO_CODE[section.default_view_style]
        cmds.append(
            ["defaults", "write", "com.apple.finder", "FXPreferredViewStyle", "-string", code]
        )

    if section.new_window_target is not None:
        plist_val = _NWT_TO_PLIST[section.new_window_target]
        cmds.append(
            ["defaults", "write", "com.apple.finder", "NewWindowTarget", "-string", plist_val]
        )
        if section.new_window_target == NewWindowTarget.CUSTOM and section.new_window_target_path:
            cmds.append(
                [
                    "defaults",
                    "write",
                    "com.apple.finder",
                    "NewWindowTargetPath",
                    "-string",
                    section.new_window_target_path,
                ]
            )

    nwt_not_custom = section.new_window_target != NewWindowTarget.CUSTOM
    if section.new_window_target_path is not None and nwt_not_custom:
        cmds.append(
            [
                "defaults",
                "write",
                "com.apple.finder",
                "NewWindowTargetPath",
                "-string",
                section.new_window_target_path,
            ]
        )

    if section.default_search_scope is not None:
        code = _SCOPE_TO_PLIST[section.default_search_scope]
        cmds.append(
            ["defaults", "write", "com.apple.finder", "FXDefaultSearchScope", "-string", code]
        )

    if section.remove_trash_items_after_days is not None:
        enabled = section.remove_trash_items_after_days > 0
        cmds.append(
            [
                "defaults",
                "write",
                "com.apple.finder",
                "FXRemoveOldTrashItems",
                "-bool",
                str(enabled).upper(),
            ]
        )
        if enabled:
            cmds.append(
                [
                    "defaults",
                    "write",
                    "com.apple.finder",
                    "FXRemoveOldTrashItemsDays",
                    "-int",
                    str(section.remove_trash_items_after_days),
                ]
            )

    if section.show_warning_before_emptying_trash is not None:
        cmds.append(
            [
                "defaults",
                "write",
                "com.apple.finder",
                "WarnOnEmptyTrash",
                "-bool",
                str(section.show_warning_before_emptying_trash).upper(),
            ]
        )

    if section.show_warning_before_removing_from_icloud is not None:
        cmds.append(
            [
                "defaults",
                "write",
                "com.apple.finder",
                "FXEnableRemoveFromICloudDriveWarning",
                "-bool",
                str(section.show_warning_before_removing_from_icloud).upper(),
            ]
        )

    if section.keep_folders_on_top_in_windows is not None:
        cmds.append(
            [
                "defaults",
                "write",
                "com.apple.finder",
                "_FXSortFoldersFirst",
                "-bool",
                str(section.keep_folders_on_top_in_windows).upper(),
            ]
        )

    if section.keep_folders_on_top_when_sorting is not None:
        cmds.append(
            [
                "defaults",
                "write",
                "com.apple.finder",
                "_FXSortFoldersFirstOnDesktop",
                "-bool",
                str(section.keep_folders_on_top_when_sorting).upper(),
            ]
        )

    return cmds


def apply_global_section(section: GlobalSection, *, restart: bool = True) -> list[list[str]]:
    """Execute defaults write commands for every set field in section.

    Returns the list of argv lists that were executed.
    If restart=True, kills cfprefsd and Finder after writing.
    """
    cmds = dry_run_commands(section)
    for argv in cmds:
        subprocess.run(argv, check=False, capture_output=True, text=True)

    if restart:
        subprocess.run(["killall", "cfprefsd"], check=False, capture_output=True, text=True)
        subprocess.run(["killall", "Finder"], check=False, capture_output=True, text=True)

    return cmds
