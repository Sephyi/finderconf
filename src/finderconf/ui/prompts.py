"""Thin questionary wrappers for interactive prompts."""

from __future__ import annotations

import sys
from collections.abc import Callable, Sequence
from enum import Enum
from typing import NoReturn

__all__ = [
    "confirm",
    "integer",
    "multiselect",
    "select",
    "select_enum",
    "text",
]


def _handle_interrupt() -> NoReturn:
    """Exit with code 130 on keyboard interrupt (standard Ctrl-C behaviour)."""
    sys.exit(130)


def confirm(message: str, default: bool = False) -> bool:
    """Ask a yes/no question; return the user's answer."""
    import questionary

    try:
        result = questionary.confirm(message, default=default).ask()
    except KeyboardInterrupt:
        _handle_interrupt()
    if result is None:
        _handle_interrupt()
    return bool(result)


def select(message: str, choices: Sequence[str], default: str | None = None) -> str:
    """Ask the user to pick one option from a list."""
    import questionary

    try:
        result = questionary.select(message, choices=list(choices), default=default).ask()
    except KeyboardInterrupt:
        _handle_interrupt()
    if result is None:
        _handle_interrupt()
    return str(result)


def select_enum(message: str, enum_type: type[Enum], default: Enum | None = None) -> Enum:
    """Ask the user to pick an enum member by value."""
    choices = [m.value for m in enum_type]
    default_str = default.value if default is not None else None
    chosen_value = select(message, choices, default=default_str)
    return enum_type(chosen_value)


def multiselect(message: str, choices: Sequence[str], defaults: Sequence[str] = ()) -> list[str]:
    """Ask the user to pick zero or more options from a list."""
    import questionary

    try:
        result = questionary.checkbox(
            message,
            choices=list(choices),
            default=list(defaults) if defaults else None,
        ).ask()
    except KeyboardInterrupt:
        _handle_interrupt()
    if result is None:
        _handle_interrupt()
    return list(result)


def text(
    message: str,
    default: str = "",
    validate: Callable[[str], bool] | None = None,
) -> str:
    """Ask the user to enter a text string."""
    import questionary

    q_validator: Callable[[str], bool | str] | None = None
    if validate is not None:
        _validate_fn = validate

        def q_validator(val: str) -> bool | str:
            return _validate_fn(val) or "Invalid input"

    try:
        result = questionary.text(message, default=default, validate=q_validator).ask()
    except KeyboardInterrupt:
        _handle_interrupt()
    if result is None:
        _handle_interrupt()
    return str(result)


def integer(
    message: str,
    default: int,
    minimum: int | None = None,
    maximum: int | None = None,
) -> int:
    """Ask the user to enter an integer, with optional range validation."""

    def _validate(val: str) -> bool:
        try:
            n = int(val)
        except ValueError:
            return False
        if minimum is not None and n < minimum:
            return False
        return not (maximum is not None and n > maximum)

    raw = text(message, default=str(default), validate=_validate)
    return int(raw)
