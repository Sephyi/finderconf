# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - TBD

First public release. macOS-only. Python 3.14+. Install via `uv tool install finderconf` or `uvx finderconf`.

### Added

#### CLI — 13 user-facing commands

- `finderconf export <path> <name>` — capture a folder's Finder view settings into a named TOML profile. `--overwrite`, `--description`, `--include-global`.
- `finderconf apply <name> <path>` — apply a profile recursively. `--depth`, `--filter GLOB`, `--include-target`, `--dry-run`, `--no-restart`, `--no-backup`, `--allow-outside-home`, `--force`, `--as-default`.
- `finderconf list` — list saved profiles; `--verbose` adds sections, timestamps, size.
- `finderconf show <path>` — inspect the live Finder settings for a folder. `--format toml|json|table`, `--include-global`.
- `finderconf edit <name>` — open a profile in `$EDITOR`; re-validates on exit and keeps a `.bak` sidecar on schema errors.
- `finderconf set <name> <key> <value>` — dot-path mutation with comment-preserving TOML round-trip, including the `list_view.columns.<id>.<field>` shorthand.
- `finderconf diff <name> <path>` — colored unified diff between a profile and a live folder; `--reverse` flips the direction.
- `finderconf delete <name>` — remove a profile; `--force` skips confirmation.
- `finderconf init` — interactive wizard (Questionary-backed) that builds a profile without capturing from an existing folder.
- `finderconf restore <path>` — list available backups, restore the latest (`--last`), or delete the folder's `.DS_Store` (`--clean`).
- `finderconf doctor` — environment health check (platform, Finder running, `DSDontWriteNetworkStores`, dir writability, `ds_store` library).
- `finderconf global export <name>` — snapshot `com.apple.finder.plist` into a profile's `[global]` section.
- `finderconf global apply <name>` — apply a profile's `[global]` section via `defaults write` + `killall cfprefsd` + `killall Finder`; `--dry-run` prints the exact argv list.

#### Storage model

- Reads and writes view settings in the **parent** `.DS_Store` keyed by the child's basename — matching Finder's actual storage model on macOS Sonoma+ — with a fallback to `<dir>/.DS_Store` under `"."` for directories whose parent isn't user-writable (e.g. `~/`).
- Profile store under `$XDG_CONFIG_HOME/finderconf/profiles/` (fallback `~/.config/finderconf/profiles/`) with strict name validation (`^[A-Za-z0-9_-]+$`) to block path traversal.
- Backup store under `$XDG_STATE_HOME/finderconf/backups/` keyed by SHA-256 of the absolute target path, with microsecond-resolution timestamped subdirectories and a `meta.json` sidecar.
- TOML profiles round-trip through `tomlkit` so hand-written comments survive `finderconf set`.

#### Profile schema (Pydantic v2, strict)

- `[meta]`: name, description, `created_at`, `updated_at`, schema version.
- `[view]`: `list | icon | column | gallery` (maps to Finder's `vstl` type codes Nlsv / icnv / clmv / Flwv).
- `[icon_view]`: icon/text size, label placement, item info, arrange-by, calculate-all-sizes, background type + optional RGB colour.
- `[list_view]` + `[[list_view.columns]]`: icon/text size, show-icon-preview, relative-dates, calculate-all-sizes, sort column + direction, per-column `id`/`visible`/`width`. All 10 Finder column identifiers supported (name, dateModified, dateCreated, dateLastOpened, dateAdded, size, kind, label, version, comments).
- `[column_view]` and `[gallery_view]`.
- `[window]`: sidebar width + sidebar/toolbar/path-bar/status-bar toggles.
- `[global]`: show-hidden-files, show-all-extensions, default view style, new-window-target (home / desktop / documents / iCloud / recents / custom + path), default search scope, trash auto-cleanup (days), trash + iCloud removal warnings, folders-on-top in windows and when sorting.

#### Safety

- Target path resolution with strict symlink handling; hard refusal of `/`, `/System`, `/Library`, `/usr`, `/bin`, `/sbin`, `/etc`, `/var`, `/private`, `/Applications` (while allowing `/private/tmp` and `/private/var/folders` scratch space and anywhere under `$HOME`).
- `$HOME` containment by default; `--allow-outside-home` opts in.
- Atomic writes via `.DS_Store.tmp.<pid>` + `os.replace` for both profiles and `.DS_Store` files; file mode forced to `0644`.
- Record-level merge on `.DS_Store` writes: only the managed-section codes for the target filename are replaced; other filenames and non-managed codes (e.g. `Iloc`, `moDD`, `vSrn`) are preserved.
- Backup-by-default before every destructive `.DS_Store` write; parent-scope writes dedupe backups so one apply run snapshots each parent exactly once.
- Volume awareness: iCloud Drive, non-local `/Volumes/*` mounts, and Time Machine volumes emit a `warn-volume` action and are skipped unless `--force` is passed.
- Concurrency lock via `fcntl.flock` on a state-dir lock file (`state_dir` override for tests and sandboxed environments).
- `--dry-run` writes nothing, backs up nothing, and does not restart Finder; it prints a Rich table of planned actions.

#### Internals

- Pure-function codec layer (`dsstore.codec`) between `Profile` sections and binary plist blobs; handles both dict-of-dicts and list-of-dicts column encodings of `lsvp` / `lsvP`, and accepts `textSize` / `fontSize` / `axTextSize` as aliases on decode.
- Rich-themed console with `success` / `warn` / `fail` helpers; renderers for diffs, apply-action tables, profile tables, profile-summary tables, and doctor checks.
- Thin Questionary wrappers (`confirm`, `select`, `select_enum`, `multiselect`, `text`, `integer`) for the `init` wizard.

#### Project

- `uv`-managed src-layout package with Hatchling backend; requires Python 3.14+.
- PEP 735 `[dependency-groups]` for `dev` and `test`.
- Ruff configured (extended rule set: E, F, W, I, UP, B, A, SIM, RUF) with per-file B008 ignore for Typer's argument-default idiom; pytest + pytest-cov + syrupy; pyright.
- Pre-commit config (pre-commit-hooks v5, ruff-pre-commit v0.8, local uv-run pyright hook) with binary-fixture exclusions.
- GitHub Actions CI on `macos-latest` / Python 3.14: uv sync, ruff check, ruff format check, pyright, pytest; separate `uv build` job producing an sdist/wheel artifact.
- Dependabot weekly (pip + github-actions); issue templates + PR template.
- 370 tests, ~87 % line coverage; binary `.DS_Store` fixtures regenerable from `scripts/generate_fixtures.py`.

### Fixed

- Parent-scope `.DS_Store` storage: an earlier implementation read and wrote view records under `filename="."` inside the target directory's own `.DS_Store`, which matches neither how Finder reads settings (it looks in the parent, keyed by basename) nor what Finder writes there. `show`, `export`, `diff`, and `apply` all route through `read_view_for` / `write_view_for` now so a profile captured from a real Finder-managed folder round-trips correctly.
- `lsvp` text-size key corrected to `textSize` (was `fontSize`); `fontSize` and `axTextSize` still accepted on decode.
- `lsvp` column encoding: now emits a dict keyed by column identifier with inner `{index, visible, width, ascending}` fields, matching Finder on macOS Sonoma+. The decoder also still accepts the earlier list-of-dicts-with-`identifier`-field layout so older tooling output continues to parse.
- Path safety check no longer rejects `/private/tmp/*` or `/private/var/folders/*`; both are legitimate user-writable scratch locations on macOS.
- Apply engine's concurrency-lock path is now parameterisable (`state_dir` kwarg) so tests and sandboxed environments don't fight the user's real lock file.

### Security

- Profile names are validated against `^[A-Za-z0-9_-]+$` before being resolved against the on-disk profile store, eliminating path-traversal paths such as `../evil`.
- Backup-directory naming uses SHA-256 of the resolved absolute path (truncated to 40 characters), not SHA-1.
- No network traffic and no writes outside `$XDG_CONFIG_HOME`, `$XDG_STATE_HOME`, the target tree, and (for `global apply`) the user's Finder preferences domain via the system `defaults` CLI.

### Requirements

- macOS Sonoma (14) or later. CI is macos-latest-only; non-Darwin platforms are explicitly unsupported.
- Python 3.14+.
- Finder must be running for newly applied settings to take effect without a reboot.

### Known limitations

- iCloud Drive: `.DS_Store` sync behaviour is inconsistent; `doctor` warns but can't guarantee correctness.
- Time Machine volumes: effectively read-only for `.DS_Store` writes.
- Non-local network volumes: `DSDontWriteNetworkStores` may silently suppress writes; `doctor` reports on the key.
- Per-file icon positions (`Iloc` records) are preserved on merge but not managed by profiles in v1.
- Background image / custom colour is represented in the icon-view schema but only written back in the `color` mode; `picture` mode is accepted but not pushed to Finder in v1.
