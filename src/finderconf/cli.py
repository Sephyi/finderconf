"""Typer CLI application for finderconf."""

from __future__ import annotations

import typer

from finderconf import __version__
from finderconf.commands import (
    apply as _apply_mod,
)
from finderconf.commands import (
    delete as _delete_mod,
)
from finderconf.commands import (
    diff as _diff_mod,
)
from finderconf.commands import (
    doctor as _doctor_mod,
)
from finderconf.commands import (
    edit as _edit_mod,
)
from finderconf.commands import (
    export as _export_mod,
)
from finderconf.commands import (
    global_ as _global_mod,
)
from finderconf.commands import (
    init as _init_mod,
)
from finderconf.commands import (
    list_ as _list_mod,
)
from finderconf.commands import (
    restore as _restore_mod,
)
from finderconf.commands import (
    set_ as _set_mod,
)
from finderconf.commands import (
    show as _show_mod,
)

app = typer.Typer(
    name="finderconf",
    help="Profile-based macOS Finder view manager.",
    no_args_is_help=True,
    add_completion=True,
)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"finderconf {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        None,
        "--version",
        callback=_version_callback,
        is_eager=True,
        help="Show version and exit.",
    ),
) -> None:
    """finderconf — macOS Finder view profile manager."""


for _m in (
    _export_mod,
    _apply_mod,
    _list_mod,
    _show_mod,
    _edit_mod,
    _set_mod,
    _diff_mod,
    _delete_mod,
    _init_mod,
    _restore_mod,
    _doctor_mod,
    _global_mod,
):
    _m.register(app)
