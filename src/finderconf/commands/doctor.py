"""finderconf doctor — check the environment."""

from __future__ import annotations

import typer

from finderconf.finder.environment import Status, run_all_checks
from finderconf.storage.backup_store import BackupStore
from finderconf.storage.profile_store import ProfileStore
from finderconf.ui import console
from finderconf.ui.diff_view import render_check_results

__all__ = ["register"]


def register(app: typer.Typer) -> None:
    """Register the doctor command on app."""

    @app.command("doctor")
    def cmd() -> None:
        """Run environment checks and report status."""
        profile_store = ProfileStore()
        backup_store = BackupStore()

        results = run_all_checks(
            profiles_root=profile_store.root,
            backup_root=backup_store.root,
        )

        table = render_check_results(results)
        console.console.print(table)

        failed = any(r.status == Status.FAIL for r in results)
        if failed:
            raise typer.Exit(1)
