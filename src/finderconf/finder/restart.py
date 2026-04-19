"""Finder restart and status helpers."""

from __future__ import annotations

import subprocess
import sys

__all__ = [
    "NotSupportedError",
    "is_finder_running",
    "restart_finder",
]


class NotSupportedError(Exception):
    """Raised when an operation requires macOS but is run on another platform."""


def restart_finder(clear_quicklook_cache: bool = False) -> None:
    """Restart Finder to apply new .DS_Store / global preference changes.

    Raises NotSupportedError on non-Darwin platforms.
    Finder respawns automatically after killall.
    """
    if sys.platform != "darwin":
        raise NotSupportedError("Finder restart requires macOS")
    subprocess.run(["killall", "Finder"], check=False, capture_output=True, text=True)
    if clear_quicklook_cache:
        subprocess.run(["qlmanage", "-r", "cache"], check=False, capture_output=True, text=True)


def is_finder_running() -> bool:
    """Return True if Finder is currently running."""
    result = subprocess.run(
        ["pgrep", "-xq", "Finder"],
        check=False,
        capture_output=True,
        text=True,
    )
    return result.returncode == 0
