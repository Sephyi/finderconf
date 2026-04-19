"""finderconf global — manage global Finder preferences via profiles."""

from __future__ import annotations

from datetime import UTC, datetime

import typer

from finderconf.core.profile import GlobalSection, Meta, Profile
from finderconf.finder.globals import (
    GlobalsError,
    apply_global_section,
    dry_run_commands,
    read_global_section,
)
from finderconf.storage.profile_store import ProfileNotFoundError, ProfileStore
from finderconf.storage.toml_io import ProfileValidationError
from finderconf.ui import console

__all__ = ["register"]

_global_app = typer.Typer(
    name="global",
    help="Manage global Finder preferences.",
    no_args_is_help=True,
)


def register(app: typer.Typer) -> None:
    """Register the global sub-app on app."""
    app.add_typer(_global_app)


@_global_app.command("export")
def global_export(
    name: str = typer.Argument(..., help="Profile name to store global settings into."),
) -> None:
    """Snapshot com.apple.finder.plist into a profile's [global] section."""
    try:
        global_section: GlobalSection = read_global_section()
    except GlobalsError as exc:
        console.fail(f"Could not read global Finder preferences: {exc}")
        return  # unreachable; silences type checkers

    store = ProfileStore()

    if store.exists(name):
        try:
            profile = store.load(name)
        except (ProfileNotFoundError, ProfileValidationError) as exc:
            console.fail(str(exc))
            return  # unreachable
        updated = profile.model_copy(update={"global_": global_section})
        store.save(name, updated, overwrite=True)
    else:
        now = datetime.now(UTC)
        meta = Meta(name=name, description="", created_at=now, updated_at=now)
        new_profile = Profile(meta=meta, global_=global_section)
        try:
            store.save(name, new_profile)
        except Exception as exc:
            console.fail(str(exc))
            return  # unreachable

    console.success(f"Global Finder preferences saved into profile {name!r}.")


@_global_app.command("apply")
def global_apply(
    name: str = typer.Argument(..., help="Profile name containing [global] section."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show commands without executing."),
) -> None:
    """Write [global] section to com.apple.finder.plist."""
    store = ProfileStore()
    try:
        profile = store.load(name)
    except ProfileNotFoundError as exc:
        console.fail(str(exc))
        return  # unreachable

    if profile.global_ is None:
        console.fail(f"Profile {name!r} has no [global] section.")
        return  # unreachable

    if dry_run:
        cmds = dry_run_commands(profile.global_)
        console.console.print("[info]Commands that would be run:[/info]")
        for cmd in cmds:
            console.console.print(f"  {' '.join(cmd)}")
        console.warn("Dry run — no changes made.")
    else:
        apply_global_section(profile.global_, restart=True)
        console.success(f"Global Finder preferences from profile {name!r} applied.")
