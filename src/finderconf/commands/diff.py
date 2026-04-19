"""finderconf diff — compare a stored profile against a live folder."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import typer

from finderconf.core.diff import diff_profiles
from finderconf.core.profile import Meta
from finderconf.dsstore.reader import read_view_for, snapshot_to_profile
from finderconf.storage.profile_store import ProfileNotFoundError, ProfileStore
from finderconf.ui import console
from finderconf.ui.diff_view import render_diff

__all__ = ["register"]


def register(app: typer.Typer) -> None:
    """Register the diff command on app."""

    @app.command("diff")
    def cmd(
        name: str = typer.Argument(..., help="Stored profile name."),
        path: Path = typer.Argument(..., help="Folder whose .DS_Store to compare."),
        reverse: bool = typer.Option(
            False, "--reverse", help="Flip diff direction (live vs profile)."
        ),
    ) -> None:
        """Show differences between a stored profile and a live folder's .DS_Store."""
        store = ProfileStore()
        try:
            profile = store.load(name)
        except ProfileNotFoundError as exc:
            console.fail(str(exc))

        snapshot, source = read_view_for(path)
        if source is None:
            console.fail(
                f"No Finder view settings found for {path}. "
                "Open the folder in Finder and change any view option to create them."
            )

        now = datetime.now(UTC)
        live_meta = Meta(
            name=f"{path.name}-live",
            description="",
            created_at=now,
            updated_at=now,
        )
        live_profile = snapshot_to_profile(snapshot, live_meta)

        if reverse:
            result = diff_profiles(live_profile, profile)
            title = f"live/{path.name} → {name}"
        else:
            result = diff_profiles(profile, live_profile)
            title = f"{name} → live/{path.name}"

        renderable = render_diff(result, title=title)
        console.console.print(renderable)
