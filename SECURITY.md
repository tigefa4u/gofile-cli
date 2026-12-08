# Security policy

## Supported versions

Only the latest release (`v*` tag on `main`) receives security fixes.
Older releases are not patched; upgrade before reporting.

## Reporting a vulnerability

**Do not open a public issue.**

Report privately through GitHub:

<https://github.com/tigefa4u/gofile-cli/security/advisories/new>

That form is private to the maintainer. Include the affected version
(`gofile-cli --version`), the command you ran, and what happened.

Expect an acknowledgement within 7 days. If the report is valid, a fix and a
security advisory are published together; you are credited unless you ask
otherwise.

## Scope

In scope:

- Credential handling: the API token never being logged, written to disk
  unencrypted, or sent to a host outside the documented Gofile endpoints.
- Errors that leak another account's data, file contents, or folder passwords.
- Crashes or command execution triggered by remote API responses, file names,
  or `--usage-spec`/`.env` parsing.

Out of scope:

- Vulnerabilities in the Gofile service itself — report those to Gofile.
- Anything requiring a token the attacker already owns.
- Findings that only affect `LiveUploadIntegrationTests`, which is opt-in and
  needs a real account.
