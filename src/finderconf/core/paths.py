"""Path safety helpers for apply_engine.

Pure helpers — no I/O beyond Path.resolve().
"""

from __future__ import annotations

from pathlib import Path

__all__ = [
    "PathSafetyError",
    "assert_safe_target",
    "is_system_path",
    "is_under_home",
    "resolve_target",
]

# Exact top-level system path prefixes to block. We reject these paths AND any
# path whose parent chain passes through any of them.
SYSTEM_PATH_PREFIXES: frozenset[str] = frozenset(
    {
        "/",
        "/System",
        "/Library",
        "/usr",
        "/bin",
        "/sbin",
        "/etc",
        "/var",
        "/private",
        "/Applications",
    }
)


class PathSafetyError(Exception):
    """Raised when a target path fails safety checks."""


def is_system_path(resolved: Path) -> bool:
    """Return True if *resolved* is or descends from a known system path prefix."""
    resolved_str = str(resolved)

    # macOS symlinks /tmp and /var/folders into /private; those are user-writable
    # scratch spaces even though their real paths start with /private.
    if resolved_str == "/private/tmp" or resolved_str.startswith("/private/tmp/"):
        return False
    if resolved_str.startswith("/private/var/folders/"):
        return False

    # A user's home may resolve anywhere (CI runners, custom $HOME, patched tests);
    # never treat it or its descendants as system even when under /private.
    try:
        home = Path.home()
    except RuntimeError, OSError:
        home = None
    if home is not None:
        try:
            if resolved == home or resolved.is_relative_to(home):
                return False
        except ValueError, OSError:
            pass

    for prefix in SYSTEM_PATH_PREFIXES:
        if resolved_str == prefix:
            return True
        if resolved_str.startswith(prefix + "/"):
            return True
    return False


def is_under_home(resolved: Path) -> bool:
    """Return True if *resolved* is Path.home() or any descendant."""
    home = Path.home()
    try:
        resolved.relative_to(home)
        return True
    except ValueError:
        return False


def resolve_target(path: Path) -> Path:
    """Resolve symlinks and normalize *path*.

    Raises PathSafetyError if the path does not exist or is not a directory.
    Uses strict=True so non-existent paths raise immediately.
    """
    try:
        resolved = path.resolve(strict=True)
    except (FileNotFoundError, RuntimeError) as exc:
        raise PathSafetyError(f"Path does not exist: {path}") from exc

    if not resolved.is_dir():
        raise PathSafetyError(f"Path is not a directory: {resolved}")

    return resolved


def assert_safe_target(resolved: Path, allow_outside_home: bool = False) -> None:
    """Raise PathSafetyError if *resolved* is a system path or outside $HOME.

    Args:
        resolved: An already-resolved (real) path.
        allow_outside_home: If False (default), also raise when the path is
            outside the user's home directory.
    """
    if is_system_path(resolved):
        raise PathSafetyError(
            f"Refusing to write to system path: {resolved}. "
            "Use --allow-outside-home to override for non-home paths, "
            "but system paths are always blocked."
        )

    if not allow_outside_home and not is_under_home(resolved):
        raise PathSafetyError(
            f"Path {resolved} is outside $HOME. "
            "Pass allow_outside_home=True (or --allow-outside-home flag) to proceed."
        )
