# gofile-cli

## Commands
- If `mise` is available, run `mise upgrade --bump` to update `uv` in `mise.toml`.
- Install deps: `mise run sync` (= `uv sync`)
- Run CLI: `mise run run -- ...` (= `fnox exec --only GOFILE_API_TOKEN -- uv run gofile-cli ...`; entrypoint `gofile_cli:main`)
- Tests: `mise run test`
- Regenerate usage spec: `mise run usage-spec`
- Lint spec: `mise run lint:usage`

## Structure
- Source: `src/gofile_cli/` (`client.py` API client, `cli.py` Typer app, `i18n.py` language selection, `locales/en.py` + `locales/id.py` message catalogs).
- i18n: every user-facing string goes through `i18n.t("key")`; both catalogs must carry the same keys and `{placeholders}` (`LanguageTests` enforces it). Command help is baked when the app is built, so `cli.build_app()` creates a fresh app in the active language and `main()` scans `--lang` before calling it. `usage_spec()` pins English so the committed spec stays locale-independent; tests pin `GOFILE_LANG=en` at import.
- `--usage-spec` is handled in `main()` before Typer parsing.
- Default upload shortcut: a first arg that is an existing file/folder and not a known subcommand is rewritten to `upload`.
- `help` is a real command (`gofile-cli help [command path]`), and every group accepts `-h`. Mistyped commands get Typer's `suggest_commands` hint, which is why `help` exists as a command (`hlp` → "Did you mean 'help'?").
- Aliases: visible top-level ones are registered with `app.command(name, help=...)(callback)` (`mkdir`, `rm`, `ls`, `up`, `me`) or `app.add_typer(instance, name=...)` (`acc`, `dl`); hidden subcommand aliases (`contents ls|rm|cp|mv`, `directlinks rm`) use `hidden=True`. Hidden commands are skipped by `typer_usage`, so they stay out of `gofile.usage.kdl`.

## Auth
- Token resolution: `--token` → `$GOFILE_API_TOKEN`/`$GOFILE_TOKEN` → first `.env` in `./`, `~/.config/gofile/`, `~/.gofile/` (keys `GOFILE_API_TOKEN`, `GOFILE_TOKEN`, or `GOFILER_API_TOKEN`; that last key is only read from `.env` files, never from the environment).
- Locally the token lives in `fnox.toml` (age provider, ciphertext committed; private key in `~/.config/fnox/age.txt`). Run commands as `fnox exec --only GOFILE_API_TOKEN -- uv run …` or `mise run run -- …`. Never put the token in `.env`.
- `.env` holds non-secret dev config only, loaded by mise `[env] _.file = ".env"`; template is `.env.example`.

## Tooling
- mise owns `python`/`uv` versions and tasks (`mise run sync|test|usage-spec|lint:usage`); `UV_PYTHON` points uv at mise's interpreter.
- uv owns `.venv` and `uv.lock`; `python.uv_venv_auto = "create|source"` needs `mise trust .` and a `uv.lock`.
- Do not add `.python-version`: `mise.toml` is the single owner of the Python version.

## Docs
- Use the `chrome-devtools` MCP server to read live API docs at https://gofile.io/api (e.g. `list_pages` then `take_snapshot`).

## Remotes
- `origin` → `git@gitlab.com:tigefa/gofile-cli.git` (primary; GitLab CI runs here).
- `github` → `git@github.com:tigefa4u/gofile-cli.git` (public mirror, branch `main`).
- Both repos are public. Never commit `.env` or a token — a force-add would be world-readable.
- Pushing to one remote does not update the other: push to both, i.e. `git push origin main && git push github main`.

## Gotchas
- `contents get`/`search`/`copy`/`move`/`import`/direct links are Premium-only and return `error-notPremium` for standard accounts.
- `--password` flags take plaintext CLI input; `client.password_hash()` SHA-256s it at the wire boundary (a 64-lower-hex value passes through). Do not pre-hash at the CLI layer or it hashes twice.
- Error statuses are mapped to their documented meaning in `cli._ERROR_HINTS`; `GofileError.retry_after` carries a numeric `Retry-After` only. Unknown statuses must stay undecorated.
- Uploads: the first response's `parentFolder` is reused for the rest of a batch; a missing one means later files land in a new folder per upload, hence the warning.
- `usage lint` must pass after any CLI flag changes; keep `gofile.usage.kdl` in sync.
- pre-commit.ci runs on the GitHub mirror only; GitLab CI has an equivalent `lint` job. Both use ruff 0.17.6 pinned in `pyproject.toml` (dev group) and `.pre-commit-config.yaml`. Run `uvx pre-commit run --all-files` before pushing to either remote.
- `gofile.usage.kdl` is excluded from `end-of-file-fixer`: the generator ends the file with a blank line and GitLab CI byte-diffs it against fresh output. Never "fix" it by hand.
- `usage-spec-typer` cannot represent `--public/--private` negations or a `--version` default; `usage_spec()` in `cli.py` patches both into the generated spec, and tests guard them.
- `uv version <x>` bumps `pyproject.toml` and `uv.lock`; commit both, then tag `v<x>` to publish.
