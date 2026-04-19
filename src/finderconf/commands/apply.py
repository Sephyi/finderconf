"""finderconf apply — write a profile's settings to a directory tree."""

from __future__ import annotations

from pathlib import Path

import typer

from finderconf.core.apply_engine import ApplyEngineError, ApplyPlan, execute_apply
from finderconf.core.paths import PathSafetyError
from finderconf.finder.globals import apply_global_section
from finderconf.storage.backup_store import BackupStore
from finderconf.storage.profile_store import ProfileNotFoundError, ProfileStore
from finderconf.ui import console
from finderconf.ui.diff_view import render_actions

__all__ = ["register"]


def register(app: typer.Typer) -> None:
    """Register the apply command on app."""

    @app.command("apply")
    def cmd(
        name: str = typer.Argument(..., help="Profile name to apply."),
        target: Path = typer.Argument(..., help="Root directory to apply profile to."),
        depth: int | None = typer.Option(
            None, "--depth", "-d", help="Maximum recursion depth (default: unlimited)."
        ),
        include_target: bool = typer.Option(
            False, "--include-target", help="Also apply to the target directory itself."
        ),
        dry_run: bool = typer.Option(False, "--dry-run", help="Print plan without writing."),
        no_restart: bool = typer.Option(False, "--no-restart", help="Skip Finder restart."),
        no_backup: bool = typer.Option(
            False, "--no-backup", help="Skip backing up .DS_Store files."
        ),
        filter_glob: str = typer.Option(
            "*", "--filter", help="Glob filter for subdirectory names."
        ),
        allow_outside_home: bool = typer.Option(
            False, "--allow-outside-home", help="Allow targets outside $HOME."
        ),
        force: bool = typer.Option(
            False, "--force", help="Proceed even on special volume warnings."
        ),
        as_default: bool = typer.Option(
            False,
            "--as-default",
            help="Also apply [global] section if present.",
        ),
    ) -> None:
        """Apply a profile's view settings to a directory tree."""
        store = ProfileStore()
        try:
            profile = store.load(name)
        except ProfileNotFoundError as exc:
            console.fail(str(exc))

        plan = ApplyPlan(
            target=target,
            include_target=include_target,
            depth=depth,
            filter_glob=filter_glob,
            dry_run=dry_run,
            no_backup=no_backup,
            allow_outside_home=allow_outside_home,
            force=force,
        )

        backup_store = BackupStore() if not no_backup else None

        try:
            report = execute_apply(
                profile,
                plan,
                restart=not no_restart,
                backup_store=backup_store,
            )
        except (ApplyEngineError, PathSafetyError) as exc:
            console.fail(str(exc))

        console.console.print(render_actions(report.actions))

        writes = sum(1 for a in report.actions if a.action == "write")
        console.console.print(
            f"[ok]{writes} write(s)[/ok], "
            f"[info]{len(report.backups)} backup(s)[/info], "
            f"[fail]{len(report.errors)} error(s)[/fail]"
        )

        if dry_run:
            console.warn("Dry run — no changes made.")

        if as_default and profile.global_ is not None and not dry_run:
            apply_global_section(profile.global_, restart=not no_restart)
            console.success("Global Finder preferences applied.")

        if report.errors:
            raise typer.Exit(1)
