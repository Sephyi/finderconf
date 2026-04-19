"""finderconf delete — remove a stored profile."""

from __future__ import annotations

import typer

from finderconf.storage.profile_store import ProfileNotFoundError, ProfileStore
from finderconf.ui import console, prompts

__all__ = ["register"]


def register(app: typer.Typer) -> None:
    """Register the delete command on app."""

    @app.command("delete")
    def cmd(
        name: str = typer.Argument(..., help="Profile name to delete."),
        force: bool = typer.Option(False, "--force", help="Skip confirmation prompt."),
    ) -> None:
        """Delete a stored profile."""
        store = ProfileStore()
        if not store.exists(name):
            console.fail(f"Profile {name!r} does not exist.")

        if not force:
            confirmed = prompts.confirm(f"Delete profile {name!r}?", default=False)
            if not confirmed:
                console.warn("Aborted.")
                raise typer.Exit(0)

        try:
            store.delete(name)
        except ProfileNotFoundError as exc:
            console.fail(str(exc))

        console.success(f"Profile {name!r} deleted.")
