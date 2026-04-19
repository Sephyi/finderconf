"""TOML round-trip I/O for finderconf profiles using tomlkit."""

from __future__ import annotations

import os
import tomllib
from datetime import UTC, datetime
from pathlib import Path

import tomlkit
import tomlkit.container
import tomlkit.items
from pydantic import ValidationError

from finderconf.core.profile import Profile

__all__ = [
    "ProfileValidationError",
    "dump_profile",
    "load_document",
    "load_profile",
    "save_document",
    "save_profile",
    "set_by_dotted_path",
]


class ProfileValidationError(Exception):
    """Raised when a profile fails Pydantic validation."""


def load_profile(path: Path) -> Profile:
    """Read a TOML profile from path and construct a validated Profile."""
    try:
        raw = path.read_bytes()
        data = tomllib.loads(raw.decode())
        return Profile.model_validate(data)
    except ValidationError as exc:
        raise ProfileValidationError(f"Profile at {path!r} failed validation:\n{exc}") from exc


def dump_profile(profile: Profile) -> str:
    """Serialize a Profile to a TOML string using tomlkit for well-ordered output."""
    doc = tomlkit.document()

    # --- meta ---
    meta_data = profile.meta.model_dump(by_alias=True)
    meta_table = tomlkit.table()
    for k, v in meta_data.items():
        if isinstance(v, datetime):
            meta_table.add(k, v.isoformat())
        else:
            meta_table.add(k, v)
    doc.add("meta", meta_table)

    # --- view ---
    if profile.view is not None:
        view_table = tomlkit.table()
        for k, v in profile.view.model_dump().items():
            view_table.add(k, str(v) if hasattr(v, "value") else v)
        doc.add("view", view_table)

    # --- icon_view ---
    if profile.icon_view is not None:
        iv_table = tomlkit.table()
        iv_data = profile.icon_view.model_dump()
        for k, v in iv_data.items():
            if v is None:
                continue
            if isinstance(v, tuple):
                iv_table.add(k, list(v))
            elif hasattr(v, "value"):
                iv_table.add(k, str(v))
            else:
                iv_table.add(k, v)
        doc.add("icon_view", iv_table)

    # --- list_view ---
    if profile.list_view is not None:
        lv_table = tomlkit.table()
        lv_data = profile.list_view.model_dump()
        columns = lv_data.pop("columns", [])
        for k, v in lv_data.items():
            if hasattr(v, "value"):
                lv_table.add(k, str(v))
            else:
                lv_table.add(k, v)
        if columns:
            cols_array = tomlkit.aot()
            for col in columns:
                col_table = tomlkit.table()
                for ck, cv in col.items():
                    if hasattr(cv, "value"):
                        col_table.add(ck, str(cv))
                    else:
                        col_table.add(ck, cv)
                cols_array.append(col_table)
            lv_table.add("columns", cols_array)
        doc.add("list_view", lv_table)

    # --- column_view ---
    if profile.column_view is not None:
        cv_table = tomlkit.table()
        for k, v in profile.column_view.model_dump().items():
            cv_table.add(k, v)
        doc.add("column_view", cv_table)

    # --- gallery_view ---
    if profile.gallery_view is not None:
        gv_table = tomlkit.table()
        for k, v in profile.gallery_view.model_dump().items():
            gv_table.add(k, v)
        doc.add("gallery_view", gv_table)

    # --- window ---
    if profile.window is not None:
        win_table = tomlkit.table()
        for k, v in profile.window.model_dump().items():
            win_table.add(k, v)
        doc.add("window", win_table)

    # --- global ---
    if profile.global_ is not None:
        g_data = profile.global_.model_dump()
        g_table = tomlkit.table()
        for k, v in g_data.items():
            if v is None:
                continue
            if hasattr(v, "value"):
                g_table.add(k, str(v))
            else:
                g_table.add(k, v)
        doc.add("global", g_table)

    return tomlkit.dumps(doc)


def save_profile(path: Path, profile: Profile) -> None:
    """Atomically write a Profile to path, updating meta.updated_at first."""
    profile.meta.updated_at = datetime.now(UTC)
    content = dump_profile(profile)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".tmp.{os.getpid()}")
    try:
        tmp.write_text(content, encoding="utf-8")
        os.replace(tmp, path)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


def load_document(path: Path) -> tomlkit.TOMLDocument:
    """Load a TOML file with tomlkit, preserving comments and formatting."""
    return tomlkit.loads(path.read_text(encoding="utf-8"))


def save_document(path: Path, doc: tomlkit.TOMLDocument) -> None:
    """Atomically write a tomlkit document to path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".tmp.{os.getpid()}")
    try:
        tmp.write_text(tomlkit.dumps(doc), encoding="utf-8")
        os.replace(tmp, path)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


def _parse_raw_value(raw: str) -> bool | int | float | str:
    """Parse a raw string value to the most appropriate Python type."""
    if raw.lower() == "true":
        return True
    if raw.lower() == "false":
        return False
    try:
        return int(raw)
    except ValueError:
        pass
    try:
        return float(raw)
    except ValueError:
        pass
    return raw


def set_by_dotted_path(doc: tomlkit.TOMLDocument, key: str, raw_value: str) -> None:
    """Set a value at a dotted key path in a tomlkit document, then validate.

    Supports special path form: list_view.columns.<column_id>.<field>
    Raises KeyError if the path does not exist.
    Raises ProfileValidationError if the resulting document fails Profile validation.
    """
    parts = key.split(".")

    # Special case: list_view.columns.<id>.<field>
    if len(parts) == 4 and parts[0] == "list_view" and parts[1] == "columns":
        column_id = parts[2]
        field_name = parts[3]
        list_view_section = doc.get("list_view")
        if list_view_section is None:
            raise KeyError(f"Path {key!r}: section 'list_view' does not exist in document")
        columns = list_view_section.get("columns")
        if columns is None:
            raise KeyError(f"Path {key!r}: 'list_view.columns' does not exist in document")
        for col in columns:
            if col.get("id") == column_id:
                if field_name not in col:
                    raise KeyError(
                        f"Path {key!r}: field {field_name!r} does not exist in column {column_id!r}"
                    )
                col[field_name] = _parse_raw_value(raw_value)
                _validate_doc(doc, key)
                return
        raise KeyError(f"Path {key!r}: no column with id={column_id!r} found in list_view.columns")

    # General dotted path navigation
    container: tomlkit.TOMLDocument | tomlkit.items.Table = doc
    for part in parts[:-1]:
        next_container = container.get(part)  # type: ignore[union-attr]
        if next_container is None:
            raise KeyError(f"Path {key!r}: segment {part!r} does not exist in document")
        container = next_container

    final_key = parts[-1]
    if final_key not in container:  # type: ignore[operator]
        raise KeyError(f"Path {key!r}: key {final_key!r} does not exist (will not create new keys)")

    container[final_key] = _parse_raw_value(raw_value)  # type: ignore[index]
    _validate_doc(doc, key)


def _validate_doc(doc: tomlkit.TOMLDocument, key: str) -> None:
    """Validate a tomlkit document against Profile, raising ProfileValidationError."""
    try:
        data = tomllib.loads(tomlkit.dumps(doc))
        Profile.model_validate(data)
    except ValidationError as exc:
        raise ProfileValidationError(
            f"Setting {key!r} produced an invalid profile:\n{exc}"
        ) from exc
