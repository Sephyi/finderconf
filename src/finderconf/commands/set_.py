"""finderconf set — update a single field in a profile via dot-path."""

from __future__ import annotations

import typer

from finderconf.storage.profile_store import ProfileNotFoundError, ProfileStore
from finderconf.storage.toml_io import ProfileValidationError, set_by_dotted_path
from finderconf.ui import console

__all__ = ["register"]


def register(app: typer.Typer) -> None:
    """Register the set command on app."""

    @app.command("set")
    def cmd(
        name: str = typer.Argument(..., help="Profile name."),
        key: str = typer.Argument(..., help="Dotted key path (e.g. list_view.icon_size)."),
        value: str = typer.Argument(..., help="New value (auto-parsed to int/bool/float/str)."),
    ) -> None:
        """Set a single field value in a stored profile."""
        store = ProfileStore()
        try:
            doc = store.load_document(name)
        except ProfileNotFoundError as exc:
            console.fail(str(exc))

        try:
            set_by_dotted_path(doc, key, value)
        except KeyError as exc:
            console.fail(str(exc))
        except ProfileValidationError as exc:
            console.fail(str(exc))

        try:
            store.save_document(name, doc)
        except ProfileNotFoundError as exc:
            console.fail(str(exc))

        console.success(f"Set {key} = {value!r} in profile {name!r}.")
