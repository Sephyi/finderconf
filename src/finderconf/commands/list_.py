"""finderconf list — show all stored profiles."""

from __future__ import annotations

import typer

from finderconf.storage.profile_store import ProfileStore
from finderconf.ui import console
from finderconf.ui.diff_view import render_profile_summaries

__all__ = ["register"]


def register(app: typer.Typer) -> None:
    """Register the list command on app."""

    @app.command("list")
    def cmd(
        verbose: bool = typer.Option(False, "--verbose", "-v", help="Show extra columns."),
    ) -> None:
        """List all stored finderconf profiles."""
        store = ProfileStore()
        summaries = store.list_profiles()
        if not summaries:
            console.console.print("[muted]No profiles found.[/muted]")
            return
        table = render_profile_summaries(summaries, verbose=verbose)
        console.console.print(table)
