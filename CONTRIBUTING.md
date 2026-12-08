# Contributing

Thanks for taking a look. This project is small; the notes below are what keeps
it maintainable.

## Setup

```bash
mise install        # python + uv
mise trust .
mise run sync       # uv sync, creates .venv
mise run test       # unit tests
```

`mise run run -- --help` runs the CLI. A token is only needed for commands that
talk to the API; see the Authentication section of the README.

## Before opening a pull request

Run everything CI runs, in one command:

```bash
mise run ci         # tests, ruff check, usage-spec byte diff, usage lint
uvx pre-commit run --all-files   # the same hooks pre-commit.ci runs
```

Both must pass. `main` is mirrored to GitHub, where pre-commit.ci and GitHub
Actions check the same things.

## Rules the repository enforces

- **Never commit a token or a `.env`.** Both remotes are public. Secrets live in
  `fnox.toml` as age ciphertext.
- **`gofile.usage.kdl` is generated**, not hand-edited. Change the CLI, then run
  `mise run usage-spec`. CI byte-diffs the committed file against fresh output,
  so any manual edit fails the build.
- **CLI flag changes need `mise run lint:usage`** to pass as well.
- Code is formatted by `ruff format`; do not reformat unrelated files in the
  same commit.

## Tests

- `tests/` uses `unittest`; run it with `mise run test`.
- `LiveUploadIntegrationTests` is the only class that hits the network and is
  skipped unless you opt in. Never make it required for a pull request.
- Add a test only where behaviour is genuinely uncertain or where a bug could
  regress silently — not to restate an implementation choice.

## Commits and pull requests

- One logical change per commit; explain *why* in the body when it is not
  obvious from the diff.
- Reference the issue the change closes, if one exists.
- Keep pull requests focused; unrelated cleanups belong in their own PR.

## Reporting bugs

Use the issue templates. For security problems, do **not** open an issue — see
[SECURITY.md](SECURITY.md).

By participating, you agree to the [Code of Conduct](CODE_OF_CONDUCT.md).
