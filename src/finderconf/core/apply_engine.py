"""Recursive .DS_Store apply engine.

Implements the core logic for walking a directory tree, applying profile
settings to each candidate directory, handling backup, dry-run, volume
detection, and concurrency locking.

Volume detection (v1 heuristics):
- iCloud: path is under ~/Library/Mobile Documents/ or ~/Library/CloudStorage/
- Time Machine: path contains Backups.backupdb or .com.apple.TimeMachine.supported
- Network mount: path starts with /Volumes/ (conservative; warns for ALL /Volumes/
  entries since we cannot reliably distinguish local vs. network without calling
  diskutil or parsing mount output on every directory). Documented limitation.

Lock file: ~/.local/state/finderconf/.lock (respects $XDG_STATE_HOME).
"""

from __future__ import annotations

import contextlib
import errno
import fcntl
import fnmatch
import os
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from finderconf.core.paths import assert_safe_target, resolve_target
from finderconf.core.profile import Profile
from finderconf.dsstore.writer import write_view_for
from finderconf.finder.restart import restart_finder
from finderconf.storage.backup_store import BackupStore

__all__ = [
    "ApplyAction",
    "ApplyEngineError",
    "ApplyPlan",
    "ApplyReport",
    "execute_apply",
    "plan_apply",
]


class ApplyEngineError(Exception):
    """Raised when the apply engine encounters a fatal error."""


@dataclass(frozen=True)
class ApplyPlan:
    """Configuration for a recursive apply operation."""

    target: Path
    include_target: bool = False
    depth: int | None = None  # None = unlimited
    filter_glob: str = "*"
    dry_run: bool = False
    no_backup: bool = False
    allow_outside_home: bool = False
    force: bool = False  # overrides volume warnings


@dataclass(frozen=True)
class ApplyAction:
    """Describes a planned or executed action for a single directory."""

    path: Path
    action: str  # "write" | "skip" | "warn-volume"
    reason: str = ""


@dataclass(frozen=True)
class ApplyReport:
    """Summary of a completed (or dry-run) apply operation."""

    actions: tuple[ApplyAction, ...]
    backups: tuple[Path, ...]
    errors: tuple[tuple[Path, str], ...]


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _lock_path(state_dir: Path | None = None) -> Path:
    """Return the exclusive lock file path, honouring an explicit override or $XDG_STATE_HOME."""
    if state_dir is None:
        xdg = os.environ.get("XDG_STATE_HOME", "")
        state_dir = Path(xdg) if xdg else Path.home() / ".local" / "state"
    lock_dir = state_dir / "finderconf"
    lock_dir.mkdir(parents=True, exist_ok=True)
    return lock_dir / ".lock"


def _icloud_roots() -> tuple[Path, Path]:
    """Return the two iCloud root paths relative to home."""
    home = Path.home()
    return (
        home / "Library" / "Mobile Documents",
        home / "Library" / "CloudStorage",
    )


def _is_icloud(resolved: Path) -> bool:
    """Return True if *resolved* is under an iCloud sync root."""
    for root in _icloud_roots():
        try:
            resolved.relative_to(root)
            return True
        except ValueError:
            pass
    return False


def _is_time_machine(resolved: Path) -> bool:
    """Return True if *resolved* appears to be on a Time Machine volume."""
    parts = resolved.parts
    if "Backups.backupdb" in parts:
        return True
    # Check for Time Machine marker file in the path's ancestors
    for parent in resolved.parents:
        if (parent / ".com.apple.TimeMachine.supported").exists():
            return True
    return False


def _is_network_mount(resolved: Path) -> bool:
    """Return True if *resolved* is under /Volumes/ (conservative heuristic).

    v1 limitation: we warn for ALL /Volumes/ paths, including locally-attached
    external drives. A future version could call diskutil or parse mount output
    to distinguish SMB/NFS/WebDAV from local HFS+/APFS volumes.
    """
    volumes_root = Path("/Volumes")
    try:
        resolved.relative_to(volumes_root)
        return True
    except ValueError:
        return False


def _volume_warning(resolved: Path) -> str | None:
    """Return a warning reason string if *resolved* is on a special volume, else None."""
    if _is_icloud(resolved):
        return "iCloud Drive path — .DS_Store behaviour may be inconsistent"
    if _is_time_machine(resolved):
        return "Time Machine volume — writing .DS_Store here is unsafe"
    if _is_network_mount(resolved):
        return "Network/external volume under /Volumes/ — .DS_Store may not sync correctly"
    return None


def _bfs_dirs(root: Path, depth: int | None) -> Iterator[Path]:
    """BFS-walk directories under *root* up to *depth* levels deep.

    Skips hidden directories (basename starts with '.').
    Yields only directories (not root itself).

    depth=None → unlimited; depth=0 → no children.
    """
    # Queue entries: (directory, current_depth)
    queue: list[tuple[Path, int]] = [(root, 0)]

    while queue:
        current, current_depth = queue.pop(0)

        # Decide whether to descend into children
        if depth is not None and current_depth >= depth:
            continue

        try:
            children = sorted(current.iterdir())
        except PermissionError:
            continue

        for child in children:
            if not child.is_dir():
                continue
            if child.name.startswith("."):
                continue  # skip hidden directories
            yield child
            queue.append((child, current_depth + 1))


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def plan_apply(plan: ApplyPlan) -> list[ApplyAction]:
    """Compute the list of actions for *plan* without performing any writes.

    Resolves the target, applies filter/depth/volume rules, and returns an
    action list.  Raises ApplyEngineError or PathSafetyError on invalid input.
    """
    resolved = resolve_target(plan.target)
    assert_safe_target(resolved, allow_outside_home=plan.allow_outside_home)

    # Collect candidate directories
    candidates: list[Path] = []

    if plan.include_target:
        candidates.append(resolved)

    for child in _bfs_dirs(resolved, plan.depth):
        candidates.append(child)

    # Build actions
    actions: list[ApplyAction] = []

    for candidate in candidates:
        # Apply filter_glob against the basename
        if not fnmatch.fnmatch(candidate.name, plan.filter_glob):
            actions.append(
                ApplyAction(path=candidate, action="skip", reason="filter_glob mismatch")
            )
            continue

        warn = _volume_warning(candidate)
        if warn:
            actions.append(ApplyAction(path=candidate, action="warn-volume", reason=warn))
            if not plan.force:
                continue  # skip write unless forced

        actions.append(ApplyAction(path=candidate, action="write"))

    return actions


def execute_apply(
    profile: Profile,
    plan: ApplyPlan,
    *,
    restart: bool = True,
    backup_store: BackupStore | None = None,
    state_dir: Path | None = None,
) -> ApplyReport:
    """Execute *plan* against *profile*, writing .DS_Store files.

    Takes an exclusive file lock for the duration of the operation.
    Returns an ApplyReport summarising what was done.

    If plan.dry_run is True: returns a report with planned actions but performs
    no writes and creates no backups.

    state_dir overrides the lock-file location (defaults to $XDG_STATE_HOME or
    ~/.local/state); useful for tests and isolated environments.
    """
    actions = plan_apply(plan)

    if plan.dry_run:
        return ApplyReport(
            actions=tuple(actions),
            backups=(),
            errors=(),
        )

    # Acquire exclusive lock
    lock_file = _lock_path(state_dir)
    try:
        lock_fd = open(lock_file, "w")  # noqa: SIM115 — manual close in finally
    except OSError as exc:
        raise ApplyEngineError(f"Cannot open lock file {lock_file}: {exc}") from exc

    try:
        try:
            fcntl.flock(lock_fd.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            if exc.errno in (errno.EACCES, errno.EAGAIN):
                raise ApplyEngineError("another finderconf apply is running") from exc
            raise ApplyEngineError(f"Failed to acquire lock: {exc}") from exc

        return _run_apply(profile, plan, actions, backup_store=backup_store, restart=restart)

    finally:
        with contextlib.suppress(Exception):
            fcntl.flock(lock_fd.fileno(), fcntl.LOCK_UN)
        lock_fd.close()


def _run_apply(
    profile: Profile,
    plan: ApplyPlan,
    actions: list[ApplyAction],
    *,
    backup_store: BackupStore | None,
    restart: bool,
) -> ApplyReport:
    """Internal: execute write actions under an already-held lock."""
    collected_backups: list[Path] = []
    collected_errors: list[tuple[Path, str]] = []

    # Track which parent .DS_Stores we've already backed up this run, so a
    # parent containing many sibling targets is only snapshotted once.
    backed_up_parents: set[Path] = set()

    for action in actions:
        if action.action != "write":
            continue

        candidate = action.path

        # Finder reads view settings from the parent's .DS_Store — that's the
        # file `write_view_for` mutates, so that's what we back up.
        backup_dir = candidate.parent
        if (
            not plan.no_backup
            and backup_store is not None
            and backup_dir not in backed_up_parents
        ):
            try:
                backup_path = backup_store.backup(backup_dir)
                if backup_path is not None:
                    collected_backups.append(backup_path)
            except Exception as exc:
                collected_errors.append((candidate, f"backup failed: {exc}"))
                continue
            backed_up_parents.add(backup_dir)

        try:
            write_view_for(candidate, profile)
        except Exception as exc:
            collected_errors.append((candidate, f"write failed: {exc}"))
            continue

    # Restart Finder after all writes; best-effort, don't fail the report on errors.
    if restart and any(a.action == "write" for a in actions):
        with contextlib.suppress(Exception):
            restart_finder()

    return ApplyReport(
        actions=tuple(actions),
        backups=tuple(collected_backups),
        errors=tuple(collected_errors),
    )
