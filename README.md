# gofile-cli

[![ci](https://github.com/tigefa4u/gofile-cli/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/tigefa4u/gofile-cli/actions/workflows/ci.yml)
[![pre-commit.ci status](https://results.pre-commit.ci/badge/github/tigefa4u/gofile-cli/main.svg)](https://results.pre-commit.ci/latest/github/tigefa4u/gofile-cli/main)

A command-line client for the [Gofile](https://gofile.io) API: upload files and folders, and manage files, folders, accounts and direct links.

## Usage

```bash
gofile-cli file.txt               # upload a file
gofile-cli folder/                # upload every file in a folder
gofile-cli folder/ --recursive    # include subfolders
gofile-cli upload file.txt --folder-id <uuid>
```

Uploaded files are summarized in a table (name, size, download page, parent folder). Status and errors go to stderr; commands exit 0 on success and 1 on failure (including refusals without `--yes`).

## Presentation

Product film (48 s, 2560x1440, English narration and captions):

<video controls src="docs/gofile_cli.mp4" width="100%">
  <a href="docs/gofile_cli.mp4">Watch the presentation film (MP4, 4.7 MB)</a>
</video>

[Watch or download the film](docs/gofile_cli.mp4) · [Scene breakdown and rebuild steps](docs/PRESENTATION.md)

## Common commands

```bash
gofile-cli whoami                                    # show current account
gofile-cli mkdir <parent-folder-uuid> --name mydir     # create folder
gofile-cli account getid                              # resolve token -> account
gofile-cli contents delete <uuid> --yes                # delete content
gofile-cli contents update <uuid> --name newname       # rename
gofile-cli --usage-spec                               # print usage spec
gofile-cli --version                                  # print version
```

Help works three ways: `gofile-cli --help` / `-h`, the `help` command
(`gofile-cli help` or `gofile-cli help contents get` for a nested command), and a
suggestion when a command is mistyped:

```text
$ gofile-cli hlp
No such command 'hlp'. Did you mean 'help'?

$ gofile-cli help contents uptade
Error: No such command 'uptade'. Did you mean 'update'?
```

Short aliases: `up` (upload), `me` (whoami), `acc` (account), `dl` (directlinks),
the existing `mkdir` / `rm` / `ls` for `contents create-folder` / `delete` / `get`,
and `contents ls|rm|cp|mv` plus `directlinks rm` for the grouped commands.

## Authentication

Token resolution order:
1. `--token`
2. `$GOFILE_API_TOKEN` / `$GOFILE_TOKEN` environment variables
3. First `.env` found in: current dir, `~/.config/gofile/.env`, `~/.gofile/.env` —
   accepted keys: `GOFILE_API_TOKEN`, `GOFILE_TOKEN`, `GOFILER_API_TOKEN`
   (`GOFILER_API_TOKEN` is only read from a `.env` file, never from the environment)

For local development the token belongs in `fnox.toml` (age-encrypted), not in
`.env`. `.env` is reserved for non-secret config and is loaded by mise via
`[env] _.file`.

```bash
fnox set GOFILE_API_TOKEN          # prompts with hidden input
fnox exec --only GOFILE_API_TOKEN -- uv run gofile-cli whoami
mise run run -- whoami             # same thing, via the mise task
```

## Passwords and errors

`--password` takes the **plaintext** folder password; the client SHA-256-hashes it
before sending, as the API documents. A value that is already a 64-character hex
digest (either case) is sent unchanged, so pre-hashed values keep working. A real
password that happens to be exactly 64 hex characters is therefore sent as-is.

Errors print the API `status` plus its documented meaning, e.g.
`Error: error-notPremium (this endpoint requires a Premium account)`.
Rate limits always say to back off; when the response happens to carry a numeric
`Retry-After` header, the delay is included too (the API docs only promise
"back off and retry", so treat the seconds as best-effort).

## Language

The CLI speaks English (default) and Indonesian. Pick one with `--lang`, the
`GOFILE_LANG` environment variable, or your system locale (`LC_ALL` /
`LC_MESSAGES` / `LANG`, e.g. `LANG=id_ID.UTF-8`):

```bash
gofile-cli --lang id --help
GOFILE_LANG=id gofile-cli whoami
gofile-cli --lang id contents delete <uuid>   # Menolak tanpa --yes.
```

Precedence is `--lang` → `$GOFILE_LANG` → locale → English; an unsupported
language falls back to English and an unknown `--lang` is rejected. Messages
are plain dicts in `src/gofile_cli/locales/en.py` and `id.py` — a new string
needs a key in both, which a parity test enforces. The generated usage spec
is always English, so `--usage-spec` output does not depend on the locale.

## Development

Tooling ownership: mise pins `python`/`uv` and runs tasks, uv owns `.venv` and
`uv.lock`, fnox owns secrets.

```bash
mise install        # python + uv from mise.toml
mise trust .        # required for python.uv_venv_auto
mise run sync       # uv sync
mise run run -- --help
mise run test
mise run usage-spec && mise run lint:usage
mise run lint       # ruff check (same rules as pre-commit.ci)
mise run format     # ruff format
```

`pre-commit.ci` runs on the GitHub mirror and GitLab CI runs the same ruff
checks, so run `uvx pre-commit run --all-files` before pushing to either remote.
`gofile.usage.kdl` is generated: never hand-edit it, and regenerate with
`mise run usage-spec` when a flag or help string changes.

Keep `.env` and private age keys out of version control.

## License

MIT
