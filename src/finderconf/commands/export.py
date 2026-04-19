"""finderconf export — capture a .DS_Store into a named profile."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import typer

from finderconf.core.profile import Meta, Profile
from finderconf.dsstore.reader import read_view_for, snapshot_to_profile
from finderconf.finder.globals import GlobalsError, read_global_section
from finderconf.storage.profile_store import ProfileExistsError, ProfileStore
from finderconf.ui import console

__all__ = ["register"]


def register(app: typer.Typer) -> None:
    """Register the export command on app."""

    @app.command("export")
    def cmd(
        path: Path = typer.Argument(..., help="Folder whose .DS_Store to capture."),
        name: str = typer.Argument(..., help="Profile name to create."),
        overwrite: bool = typer.Option(False, "--overwrite", help="Overwrite existing profile."),
        description: str = typer.Option("", "--description", help="Profile description."),
        include_global: bool = typer.Option(
            False, "--include-global", help="Also snapshot com.apple.finder.plist into [global]."
        ),
    ) -> None:
        """Capture Finder view settings from a folder into a named profile."""
        snapshot, source = read_view_for(path)
        if source is None or snapshot.is_empty:
            console.fail(
                f"No Finder view settings found for {path}. "
                "Finder stores these in the parent's .DS_Store keyed by folder name — "
                "open the folder in Finder and change any view option to create them."
            )

        now = datetime.now(UTC)
        meta = Meta(name=name, description=description, created_at=now, updated_at=now)
        profile = snapshot_to_profile(snapshot, meta)

        if include_global:
            try:
                global_section = read_global_section()
                profile = Profile(
                    meta=profile.meta,
                    view=profile.view,
                    icon_view=profile.icon_view,
                    list_view=profile.list_view,
                    column_view=profile.column_view,
                    gallery_view=profile.gallery_view,
                    window=profile.window,
                    global_=global_section,
                )
            except GlobalsError as exc:
                console.warn(f"Could not read global Finder preferences: {exc}")

        store = ProfileStore()
        try:
            saved_path = store.save(name, profile, overwrite=overwrite)
        except ProfileExistsError as exc:
            console.fail(f"{exc}\nUse --overwrite to replace the existing profile.")
        except ValueError as exc:
            console.fail(str(exc))

        console.success(f"Profile {name!r} saved to {saved_path}")
