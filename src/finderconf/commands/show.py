"""finderconf show — inspect the live .DS_Store of a folder."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

import typer

from finderconf.core.profile import Meta, Profile
from finderconf.dsstore.reader import read_view_for, snapshot_to_profile
from finderconf.finder.globals import read_global_section
from finderconf.storage.toml_io import dump_profile
from finderconf.ui import console
from finderconf.ui.diff_view import render_profile_table

__all__ = ["register"]


class OutputFormat(StrEnum):
    """Output format choices for show."""

    TOML = "toml"
    JSON = "json"
    TABLE = "table"


def register(app: typer.Typer) -> None:
    """Register the show command on app."""

    @app.command("show")
    def cmd(
        path: Path = typer.Argument(..., help="Folder whose .DS_Store to inspect."),
        fmt: OutputFormat = typer.Option(
            OutputFormat.TABLE, "--format", "-f", help="Output format."
        ),
        include_global: bool = typer.Option(
            False, "--include-global", help="Also show global Finder preferences."
        ),
    ) -> None:
        """Show the current Finder view settings for a folder."""
        snapshot, source = read_view_for(path)
        if source is None or snapshot.is_empty:
            console.fail(
                f"No Finder view settings found for {path}. "
                "Finder stores these in the parent's .DS_Store keyed by folder name — "
                "open the folder in Finder and change any view option to create them."
            )

        now = datetime.now(UTC)
        meta = Meta(
            name=path.name or "live",
            description=f"Live snapshot of {path}",
            created_at=now,
            updated_at=now,
        )
        profile = snapshot_to_profile(snapshot, meta)

        if include_global:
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

        if fmt == OutputFormat.TOML:
            typer.echo(dump_profile(profile))
        elif fmt == OutputFormat.JSON:
            typer.echo(profile.model_dump_json(by_alias=True, indent=2))
        else:
            console.console.print(render_profile_table(profile))
