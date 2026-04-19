"""finderconf edit — open a profile in $EDITOR."""

from __future__ import annotations

import contextlib
import os
import shutil
import subprocess

import typer

from finderconf.storage.profile_store import ProfileStore
from finderconf.storage.toml_io import load_profile
from finderconf.ui import console

__all__ = ["register"]


def register(app: typer.Typer) -> None:
    """Register the edit command on app."""

    @app.command("edit")
    def cmd(
        name: str = typer.Argument(..., help="Profile name to edit."),
    ) -> None:
        """Open a profile in $EDITOR for manual editing."""
        store = ProfileStore()
        try:
            path = store.path_for(name)
        except ValueError as exc:
            console.fail(str(exc))

        if not path.exists():
            console.fail(f"Profile {name!r} does not exist.")

        # Remember original content for rollback on validation failure
        original_content = path.read_bytes()

        editor = os.environ.get("EDITOR") or os.environ.get("VISUAL") or "nano"
        result = subprocess.run([editor, str(path)], check=False)

        if result.returncode != 0:
            console.warn(f"Editor exited with code {result.returncode}.")

        # Validate the edited file
        try:
            load_profile(path)
        except Exception as exc:
            bak = path.with_suffix(path.suffix + ".bak")
            with contextlib.suppress(Exception):
                shutil.copy2(path, bak)
            # Restore original
            path.write_bytes(original_content)
            console.warn(f"Validation failed — original restored. Edited file saved to {bak}.")
            console.fail(str(exc))

        console.success(f"Profile {name!r} saved.")
