# finderconf

> Capture, version, and apply macOS Finder view settings as TOML profiles.

[![PyPI](https://img.shields.io/pypi/v/finderconf.svg)](https://pypi.org/project/finderconf/)
[![Python](https://img.shields.io/pypi/pyversions/finderconf.svg)](https://pypi.org/project/finderconf/)
[![License](https://img.shields.io/pypi/l/finderconf.svg)](LICENSE)
[![CI](https://github.com/Sephyi/finderconf/actions/workflows/ci.yml/badge.svg)](https://github.com/Sephyi/finderconf/actions/workflows/ci.yml)

## Why

No existing tool manages per-folder Finder views. Each project root — list vs icon, column widths, sort order — has to be hand-configured, and the settings vanish when you clone the repo on a new machine. `finderconf` captures a folder's view as a named, human-editable TOML profile and applies it recursively to any directory tree. Global Finder preferences (`com.apple.finder.plist`) are also supported through the same profile format.

## Install

```bash
# Recommended: isolated install via uv
uv tool install finderconf

# Or run without installing
uvx finderconf
```

## Quickstart

```bash
# Capture the current Finder view for a folder
finderconf export ~/dev/my-repo project-root

# List saved profiles
finderconf list

# Apply a profile recursively (dry-run first)
finderconf apply project-root ~/dev --depth 1 --dry-run
finderconf apply project-root ~/dev --depth 1

# Inspect a live folder's view settings
finderconf show ~/dev/my-repo --format toml

# Diff a profile against the live config
finderconf diff project-root ~/dev/my-repo

# Revert a folder to its last backup
finderconf restore ~/dev/my-repo --last

# Capture and apply global Finder preferences
finderconf global export project-root
finderconf global apply project-root

# Run an environment health check
finderconf doctor
```

## Commands

| Command | Description |
| --- | --- |
| `finderconf export <path> <name>` | Capture a folder's `.DS_Store` into a named profile |
| `finderconf apply <name> <path>` | Apply a profile recursively to a directory tree |
| `finderconf list` | List saved profiles; `--verbose` shows sections and timestamps |
| `finderconf show <path>` | Inspect a live folder's Finder settings |
| `finderconf edit <name>` | Open a profile in `$EDITOR`; validates on exit |
| `finderconf set <name> <key> <value>` | Set a single profile value via dot-path (preserves comments) |
| `finderconf diff <name> <path>` | Colored diff between a profile and a live folder |
| `finderconf delete <name>` | Remove a profile; `--force` skips confirmation |
| `finderconf init` | Interactive wizard to create a new profile |
| `finderconf restore <path>` | Re-apply last backup or clean `.DS_Store` |
| `finderconf global export <name>` | Snapshot `com.apple.finder.plist` into a profile's `[global]` |
| `finderconf global apply <name>` | Write `[global]` section via `defaults write` + restart Finder |
| `finderconf doctor` | Check environment: iCloud paths, DS_Store lib version, backups |

## Profile format

Profiles live in `~/.config/finderconf/profiles/<name>.toml`. All sections are optional — applying a profile only touches the domains present in it.

```toml
[meta]
name        = "project-root"
description = "Rust/TS project roots"
schema      = 1

[view]
# list | icon | column | gallery
mode = "list"

[icon_view]
icon_size         = 64
text_size         = 12
label_on_bottom   = true
show_icon_preview = true
arrange_by        = "name"   # none|name|dateModified|dateCreated|size|kind|label

[list_view]
icon_size         = 16
text_size         = 13
sort_column       = "dateModified"
sort_ascending    = false

[[list_view.columns]]
id = "name";         visible = true;  width = 300
[[list_view.columns]]
id = "dateModified"; visible = true;  width = 180
[[list_view.columns]]
id = "size";         visible = true;  width = 100

# [global] section also supported — see below
```

The `[global]` section maps to `~/Library/Preferences/com.apple.finder.plist` and controls settings such as `show_hidden_files`, `default_view_style`, `new_window_target`, `keep_folders_on_top_in_windows`, and more. Full schema documentation: see the project wiki (planned).

## How it works

- Per-folder view settings live in `.DS_Store`; `finderconf` reads and writes them using the maintained [`ds_store`](https://github.com/dmgbuild/ds_store) Python library (v1.3.2+) with `plistlib` for binary plist blobs.
- Global Finder preferences live in `~/Library/Preferences/com.apple.finder.plist`; `finderconf` reads via `plistlib` and writes via `defaults write` subprocess to avoid `cfprefsd` cache-staleness issues.
- Profiles are TOML files in `~/.config/finderconf/profiles/`, round-tripped via `tomlkit` so hand-written comments survive `finderconf set` edits.

## Safety

- **System paths refused**: targets resolving to `/`, `/System`, `/Library`, `/usr`, `/bin`, `/sbin`, `/etc`, `/var`, `/private`, or `/Applications` are rejected after symlink expansion.
- **Path traversal guard**: target must resolve inside `$HOME` unless `--allow-outside-home` is passed.
- **Atomic writes**: `.DS_Store` is written to `.DS_Store.tmp.<pid>` then renamed with `os.replace()`; profile TOML uses the same pattern.
- **Backup on write** (default): before any destructive write, the existing `.DS_Store` is copied to `~/.local/state/finderconf/backups/`. Use `finderconf restore` to revert. Skip with `--no-backup`.
- **Volume awareness**: iCloud Drive paths, non-local network mounts, and Time Machine volumes trigger a warning and require `--force` to proceed.
- **Dry-run honesty**: `--dry-run` writes nothing, backs up nothing, does not restart Finder, and prints a Rich table of planned changes.
- **Concurrency**: a file lock at `~/.local/state/finderconf/.lock` prevents two recursive applies from racing.

## Requirements

- macOS Sonoma (14) or later
- Python 3.14 or later
- Finder must be running for applied settings to take effect immediately

## Limitations

- iCloud Drive: `.DS_Store` sync behavior is inconsistent; `doctor` warns but cannot guarantee correctness.
- Time Machine volumes: effectively read-only for `.DS_Store` writes.
- Non-local network volumes: `DSDontWriteNetworkStores` may silently suppress writes; `doctor` checks this key.
- Per-file icon positions (`Iloc` blobs) are not managed in v1.
- Background image/color application is exposed in the schema but not written in v1 (read-only).

## Development

```bash
git clone https://github.com/Sephyi/finderconf.git
cd finderconf
uv sync
uv run pytest
uv run ruff check
pre-commit install
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for full guidelines.

## License

MIT — see [LICENSE](LICENSE).

## Acknowledgements

- [`dmgbuild/ds_store`](https://github.com/dmgbuild/ds_store) — pure-Python `.DS_Store` read/write library.
- [Mac-Finder-DSStore (CPAN)](https://metacpan.org/dist/Mac-Finder-DSStore/view/DSStoreFormat.pod) — the authoritative reverse-engineered `.DS_Store` format specification.
