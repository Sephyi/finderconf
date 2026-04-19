"""Typer CLI application for finderconf."""

from __future__ import annotations

import typer

from finderconf import __version__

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
