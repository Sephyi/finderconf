"""finderconf restore — restore a .DS_Store from backup or clean a folder."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.table import Table

from finderconf.storage.backup_store import BackupStore, BackupStoreError
from finderconf.ui import console, prompts

__all__ = ["register"]


def register(app: typer.Typer) -> None:
    """Register the restore command on app."""

    @app.command("restore")
    def cmd(
        path: Path = typer.Argument(..., help="Folder to restore .DS_Store for."),
        last: bool = typer.Option(
            False, "--last", help="Restore the latest backup without prompting."
        ),
        clean: bool = typer.Option(
            False, "--clean", help="Delete .DS_Store so folder reverts to global defaults."
        ),
        force: bool = typer.Option(False, "--force", help="Skip confirmation prompts."),
    ) -> None:
        """Restore a .DS_Store from backup or clean a folder."""
        backup_store = BackupStore()

        if clean:
            ds_path = path / ".DS_Store"
            if not ds_path.exists():
                console.warn(f"No .DS_Store found at {ds_path}.")
                return
            if not force:
                confirmed = prompts.confirm(f"Delete {ds_path}?", default=False)
                if not confirmed:
                    console.warn("Aborted.")
                    raise typer.Exit(0)
            ds_path.unlink()
            console.success(f"Deleted {ds_path} — folder will use global Finder defaults.")
            return

        if last:
            entry = backup_store.latest(path)
            if entry is None:
                console.fail(f"No backups found for {path}.")
            try:
                restored = backup_store.restore(path, entry)
            except BackupStoreError as exc:
                console.fail(str(exc))
            console.success(f"Restored {restored} from {entry.timestamp.isoformat()}.")
            return

        # Default: list available backups
        entries = backup_store.list_backups(path)
        if not entries:
            console.console.print(
                f"[muted]No backups found for {path}.\n"
                "Run 'finderconf apply' to create backups.[/muted]"
            )
            return

        table = Table(title=f"Backups for {path}", show_header=True, header_style="bold")
        table.add_column("#", justify="right")
        table.add_column("Timestamp")
        table.add_column("Size", justify="right")

        for i, entry in enumerate(entries, 1):
            table.add_row(str(i), entry.timestamp.isoformat(), f"{entry.size:,}B")

        console.console.print(table)
        console.console.print(
            "[muted]Use --last to restore the newest backup,"
            " or --clean to remove .DS_Store.[/muted]"
        )
