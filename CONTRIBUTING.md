# Contributing to finderconf

## Setup

```bash
git clone https://github.com/Sephyi/finderconf.git
cd finderconf
uv sync
pre-commit install
```

`uv sync` installs all dependency groups (`dev` and `test`) from the lockfile.

## Running tests

```bash
uv run pytest
```

This project uses TDD. Write tests first; implementation follows. Tests must pass before opening a PR.

## Linting and formatting

```bash
uv run ruff check --fix src tests
uv run ruff format src tests
```

Pre-commit runs both automatically on staged files. To run across the whole tree:

```bash
pre-commit run --all-files
```

## Type checking

```bash
uv run pyright src/finderconf
```

## Commit style

Use [Conventional Commits](https://www.conventionalcommits.org/):

| Prefix | When |
| --- | --- |
| `feat:` | New user-visible behavior |
| `fix:` | Bug fix |
| `docs:` | Documentation only |
| `test:` | Test additions or changes |
| `refactor:` | Code restructuring without behavior change |
| `chore:` | Tooling, deps, CI |
| `perf:` | Performance improvement |

Examples:

```
feat: add --depth flag to apply command
fix: preserve user comments on set when key is in inline table
docs: expand safety section in README
test: add round-trip fixture for gallery view DS_Store
```

Breaking changes: add `!` after the prefix (`feat!:`) and describe the break in the commit body.

## Pull request guidelines

- One concern per PR. Split unrelated changes.
- Tests are required for every behavioral change.
- Update `CHANGELOG.md` under `[Unreleased]` with a concise entry in the relevant section (Added / Changed / Fixed / Security).
- All CI checks must be green before requesting review.
- Describe the "why" in the PR body, not just the "what".

## macOS-only

`finderconf` targets macOS exclusively. CI runs on `macos-latest`. Do not introduce platform abstractions unless they serve macOS.
