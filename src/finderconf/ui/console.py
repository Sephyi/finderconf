"""Shared Rich console instance and output helpers."""

from __future__ import annotations

from typing import NoReturn

from rich.console import Console
from rich.theme import Theme

__all__ = [
    "console",
    "err_console",
    "fail",
    "success",
    "theme",
    "warn",
]

theme = Theme(
    {
        "ok": "bold green",
        "warn": "bold yellow",
        "fail": "bold red",
        "info": "bold cyan",
        "muted": "dim",
        "path": "bold blue",
        "added": "green",
        "removed": "red",
        "modified": "yellow",
    }
)

console = Console(theme=theme)
err_console = Console(theme=theme, stderr=True)


def success(msg: str) -> None:
    """Print a success message to stdout."""
    console.print(f"[ok]✓ {msg}[/ok]")


def warn(msg: str) -> None:
    """Print a warning message to stderr."""
    err_console.print(f"[warn]! {msg}[/warn]")


def fail(msg: str) -> NoReturn:
    """Print an error message to stderr and exit with code 1."""
    import typer

    err_console.print(f"[fail]✗ {msg}[/fail]")
    raise typer.Exit(1)
