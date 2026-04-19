"""XDG-compliant profile store for finderconf profiles."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import tomlkit

from finderconf.core.profile import Profile, ViewMode
from finderconf.storage.toml_io import (
    load_document,
    load_profile,
    save_document,
    save_profile,
)

__all__ = [
    "ProfileExistsError",
    "ProfileNotFoundError",
    "ProfileStore",
    "ProfileSummary",
]

_NAME_RE = re.compile(r"^[a-zA-Z0-9_-]+$")


class ProfileNotFoundError(Exception):
    """Raised when a named profile does not exist in the store."""


class ProfileExistsError(Exception):
    """Raised when save() is called with overwrite=False and the profile exists."""


@dataclass(frozen=True)
class ProfileSummary:
    """Metadata summary for a stored profile."""

    name: str
    description: str
    sections: tuple[str, ...]
    view_mode: ViewMode | None
    column_count: int
    created_at: datetime
    updated_at: datetime
    size_bytes: int


def _config_dir() -> Path:
    """Return XDG_CONFIG_HOME or ~/.config."""
    xdg = os.environ.get("XDG_CONFIG_HOME", "")
    return Path(xdg) if xdg else Path.home() / ".config"


def _validate_name(name: str) -> None:
    """Raise ValueError if name is not a safe profile identifier."""
    if not _NAME_RE.match(name):
        raise ValueError(
            f"invalid profile name: {name!r} — "
            "only letters, digits, hyphens, and underscores are allowed"
        )


def _sections_present(profile: Profile) -> tuple[str, ...]:
    """Return a sorted tuple of section names present (not None) in profile."""
    section_names = [
        "view",
        "icon_view",
        "list_view",
        "column_view",
        "gallery_view",
        "window",
        "global",
    ]
    present: list[str] = []
    for name in section_names:
        attr = "global_" if name == "global" else name
        if getattr(profile, attr, None) is not None:
            present.append(name)
    return tuple(present)


class ProfileStore:
    """Manages named profile TOML files in an XDG-compliant directory."""

    def __init__(self, root: Path | None = None) -> None:
        if root is None:
            root = _config_dir() / "finderconf" / "profiles"
        self._root = root

    @property
    def root(self) -> Path:
        """Return the profile store root directory."""
        return self._root

    def path_for(self, name: str) -> Path:
        """Return the path for a named profile TOML file.

        Raises ValueError on invalid names, preventing path traversal.
        """
        _validate_name(name)
        return self._root / f"{name}.toml"

    def exists(self, name: str) -> bool:
        """Return True if a profile with this name exists in the store."""
        try:
            return self.path_for(name).exists()
        except ValueError:
            return False

    def load(self, name: str) -> Profile:
        """Load and validate a profile by name.

        Raises ProfileNotFoundError if the profile does not exist.
        Raises ProfileValidationError if validation fails.
        """
        path = self.path_for(name)
        if not path.exists():
            raise ProfileNotFoundError(f"Profile {name!r} not found at {path}")
        return load_profile(path)

    def save(self, name: str, profile: Profile, *, overwrite: bool = False) -> Path:
        """Save a profile under name.

        Returns the path where the profile was saved.
        Raises ProfileExistsError if overwrite=False and the file exists.
        """
        path = self.path_for(name)
        self._root.mkdir(parents=True, exist_ok=True)
        if path.exists() and not overwrite:
            raise ProfileExistsError(
                f"Profile {name!r} already exists. "
                "Pass overwrite=True or --overwrite to replace it."
            )
        save_profile(path, profile)
        return path

    def list_profiles(self) -> list[ProfileSummary]:
        """Return a list of ProfileSummary for all profiles, sorted alphabetically."""
        if not self._root.exists():
            return []

        summaries: list[ProfileSummary] = []
        for toml_file in sorted(self._root.glob("*.toml")):
            name = toml_file.stem
            try:
                profile = load_profile(toml_file)
            except Exception:
                continue
            stat = toml_file.stat()
            summaries.append(
                ProfileSummary(
                    name=name,
                    description=profile.meta.description,
                    sections=_sections_present(profile),
                    view_mode=profile.view.mode if profile.view is not None else None,
                    column_count=(
                        len(profile.list_view.columns) if profile.list_view is not None else 0
                    ),
                    created_at=profile.meta.created_at,
                    updated_at=profile.meta.updated_at,
                    size_bytes=stat.st_size,
                )
            )

        summaries.sort(key=lambda s: s.name)
        return summaries

    def delete(self, name: str) -> None:
        """Delete a profile by name.

        Raises ProfileNotFoundError if it does not exist.
        """
        path = self.path_for(name)
        if not path.exists():
            raise ProfileNotFoundError(f"Profile {name!r} not found at {path}")
        path.unlink()

    def load_document(self, name: str) -> tomlkit.TOMLDocument:
        """Load a raw tomlkit document by name (comment-preserving).

        Raises ProfileNotFoundError if the profile does not exist.
        """
        path = self.path_for(name)
        if not path.exists():
            raise ProfileNotFoundError(f"Profile {name!r} not found at {path}")
        return load_document(path)

    def save_document(self, name: str, doc: tomlkit.TOMLDocument) -> None:
        """Write a tomlkit document back to the store.

        The profile must already exist.
        Raises ProfileNotFoundError if it does not.
        """
        path = self.path_for(name)
        if not path.exists():
            raise ProfileNotFoundError(f"Profile {name!r} not found at {path}")
        save_document(path, doc)
