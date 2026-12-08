## What changed

<!-- One paragraph. Link the issue this closes, if any. -->

## Why

<!-- The behaviour before, and what was wrong or missing. -->

## Checks

- [ ] `mise run ci` passes (tests, ruff, usage-spec byte diff, usage lint)
- [ ] `uvx pre-commit run --all-files` passes
- [ ] `gofile.usage.kdl` was regenerated with `mise run usage-spec`, not edited by hand
- [ ] No token, `.env`, or folder password appears in the diff

## Notes for the reviewer

<!-- Tradeoffs, follow-ups, anything you were unsure about. Delete if none. -->
