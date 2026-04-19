"""Environment / doctor checks for finderconf."""

from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

__all__ = [
    "CheckResult",
    "Status",
    "check_backup_dir_writable",
    "check_ds_store_version",
    "check_dsstore_network_stores_disabled",
    "check_finder_running",
    "check_platform",
    "check_profile_store_readable",
    "run_all_checks",
]


class Status(StrEnum):
    """Result status for an environment check."""

    OK = "ok"
    WARN = "warn"
    FAIL = "fail"


@dataclass(frozen=True)
class CheckResult:
    """Result of a single environment check."""

    name: str
    status: Status
    detail: str


def check_platform() -> CheckResult:
    """Check that the current platform is macOS (Darwin)."""
    if sys.platform == "darwin":
        return CheckResult(name="platform", status=Status.OK, detail="macOS detected")
    return CheckResult(
        name="platform",
        status=Status.FAIL,
        detail=f"finderconf requires macOS; detected platform={sys.platform!r}",
    )


def check_finder_running() -> CheckResult:
    """Check whether Finder is currently running."""
    result = subprocess.run(
        ["pgrep", "-xq", "Finder"],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        return CheckResult(name="finder_running", status=Status.OK, detail="Finder is running")
    return CheckResult(
        name="finder_running",
        status=Status.WARN,
        detail="Finder must be running for apply to take effect immediately",
    )


def check_dsstore_network_stores_disabled() -> CheckResult:
    """Check whether DSDontWriteNetworkStores is set (suppresses .DS_Store on network volumes)."""
    result = subprocess.run(
        ["defaults", "read", "com.apple.desktopservices", "DSDontWriteNetworkStores"],
        check=False,
        capture_output=True,
        text=True,
    )
    value = result.stdout.strip().lower()
    if value in ("1", "true", "yes"):
        return CheckResult(
            name="dsstore_network_stores",
            status=Status.WARN,
            detail="network .DS_Store writes will be silently dropped",
        )
    return CheckResult(
        name="dsstore_network_stores",
        status=Status.OK,
        detail="DSDontWriteNetworkStores is not set",
    )


def check_backup_dir_writable(root: Path) -> CheckResult:
    """Check that the backup directory is writable (or can be created)."""
    try:
        root.mkdir(parents=True, exist_ok=True)
        probe = root / ".write_probe"
        probe.write_text("probe", encoding="utf-8")
        probe.unlink()
        return CheckResult(
            name="backup_dir_writable",
            status=Status.OK,
            detail=f"Backup directory is writable: {root}",
        )
    except Exception as exc:
        return CheckResult(
            name="backup_dir_writable",
            status=Status.FAIL,
            detail=f"Backup directory not writable ({root}): {exc}",
        )


def check_profile_store_readable(profiles_root: Path) -> CheckResult:
    """Check that the profile store directory exists or can be created."""
    try:
        profiles_root.mkdir(parents=True, exist_ok=True)
        return CheckResult(
            name="profile_store_readable",
            status=Status.OK,
            detail=f"Profile store accessible: {profiles_root}",
        )
    except Exception as exc:
        return CheckResult(
            name="profile_store_readable",
            status=Status.FAIL,
            detail=f"Profile store not accessible ({profiles_root}): {exc}",
        )


def check_ds_store_version() -> CheckResult:
    """Check that ds_store and mac_alias packages are importable and report versions."""
    try:
        import ds_store
        import mac_alias

        ds_ver = getattr(ds_store, "__version__", "unknown")
        ma_ver = getattr(mac_alias, "__version__", "unknown")
        return CheckResult(
            name="ds_store_version",
            status=Status.OK,
            detail=f"ds_store={ds_ver}, mac_alias={ma_ver}",
        )
    except ImportError as exc:
        return CheckResult(
            name="ds_store_version",
            status=Status.FAIL,
            detail=f"Required package not importable: {exc}",
        )


def run_all_checks(
    profiles_root: Path | None = None,
    backup_root: Path | None = None,
) -> list[CheckResult]:
    """Run all environment checks and return results."""
    if profiles_root is None:
        profiles_root = Path.home() / ".config" / "finderconf" / "profiles"
    if backup_root is None:
        backup_root = Path.home() / ".local" / "state" / "finderconf" / "backups"

    return [
        check_platform(),
        check_finder_running(),
        check_dsstore_network_stores_disabled(),
        check_backup_dir_writable(backup_root),
        check_profile_store_readable(profiles_root),
        check_ds_store_version(),
    ]
