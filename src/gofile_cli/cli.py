"""Command-line interface for gofile-cli."""

from __future__ import annotations

import difflib
import importlib.metadata
import json
import re
import sys
from pathlib import Path
from typing import Annotated, Any

import typer
from rich.console import Console
from rich.progress import (
    BarColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeElapsedColumn,
)
from rich.table import Table
from typer_usage import generate

from . import client
from .auth import resolve_token

BIN_NAME = "gofile-cli"

try:
    __version__ = importlib.metadata.version("gofile-cli")
except importlib.metadata.PackageNotFoundError:  # pragma: no cover - not installed
    __version__ = "0.0.0"

_RICH_MARKUP = re.compile(r"\[(?:/?[a-z][a-z ]*|/?)\]")

# -h is what half the world types first; every group accepts it.
_HELP_OPTIONS = {"help_option_names": ["-h", "--help"]}

app = typer.Typer(
    no_args_is_help=True,
    help="Manage files and folders on [blue]Gofile[/blue] from the command line.",
    add_completion=True,
    context_settings=_HELP_OPTIONS,
)

account_app = typer.Typer(
    help="Manage Gofile accounts.", context_settings=_HELP_OPTIONS
)
contents_app = typer.Typer(
    help="Manage files and folders.", context_settings=_HELP_OPTIONS
)
directlinks_app = typer.Typer(
    help="Manage direct links (Premium).", context_settings=_HELP_OPTIONS
)
app.add_typer(account_app, name="account")
app.add_typer(contents_app, name="contents")
app.add_typer(directlinks_app, name="directlinks")


_REGION_HELP = (
    "Upload region ("
    + ", ".join(["auto", *client.UPLOAD_REGIONS])
    + "). Default is the closest region."
)


def _require_token(ctx: typer.Context) -> str:
    token = (ctx.obj or {}).get("token")
    if not token:
        typer.echo(
            "Error: no API token. Set --token, or $GOFILE_API_TOKEN"
            " (fnox exec --only GOFILE_API_TOKEN -- ...).",
            err=True,
        )
        raise typer.Exit(code=1)
    return token


# Documented meanings, so a bare `error-owner` is actionable on its own.
_ERROR_HINTS = {
    "error-token": "no token, or the token was rejected",
    "error-accountId": "the account id does not match the token's account",
    "error-notPremium": "this endpoint requires a Premium account",
    # Live API statuses for the same conditions as error-token / error-notPremium.
    "error-wrongToken": "the token was rejected",
    "error-premiumRequired": "this requires a Premium account",
    "error-limits": "account quota exceeded (storage or content count)",
    "error-notFound": "unknown content, or recycled content you do not own",
    "error-owner": "the content belongs to another account",
    "error-notOwner": "the content belongs to another account",
    "error-protectedFolder": "the root folder and recycle bin are protected",
    "error-rootFolder": "the root folder cannot be modified this way",
    "error-field": "a parameter failed validation",
}

# Raised by this client, never by the API, so they must never be decorated
# with an API meaning even when the HTTP code happens to be 400.
_CLIENT_STATUSES = frozenset(
    {
        "error-parse",
        "error-http",
        "error-network",
        "error-timeout",
        "error-file",
        "error-region",
    }
)

# The docs: `error-field` (HTTP 400) means "A parameter failed validation —
# the status names it (`error-contentsId`, `error-tags`, ...)". The API sends
# one such status per offending parameter, so the whole family shares the
# documented meaning while the status still names the parameter itself.
_VALIDATION_HINT = "a parameter failed validation"
_VALIDATION_HTTP = 400


def _fail(exc: Exception) -> typer.Exit:
    msg = str(exc)
    status = getattr(exc, "status", None)
    retry_after = getattr(exc, "retry_after", None)
    hint = _ERROR_HINTS.get(status)
    http = getattr(exc, "http", None)
    # A 400 whose status names a parameter (error-parentFolderId, error-tags,
    # error-expire, ...) is the documented error-field family. Unknown statuses
    # stay undecorated otherwise, and our own client-side statuses never gain
    # an API meaning.
    if (
        hint is None
        and http == _VALIDATION_HTTP
        and status
        and status.startswith("error-")
        and status not in _CLIENT_STATUSES
    ):
        hint = _VALIDATION_HINT
    # An HTML/proxy 429 has no JSON status but is still a rate limit; HTTP
    # 429 is the one place where the code, not the envelope, is authoritative.
    if status == "error-rateLimit" or (status not in _ERROR_HINTS and http == 429):
        wait = f" after {retry_after:g}s" if retry_after is not None else ""
        hint = f"rate limit exceeded; back off and retry{wait}"
    # The API sometimes says the same thing in its own message, so match on the
    # meaning without the measured delay: "retry 30s" must not gain a second
    # "retry after 30s" suffix.
    core = hint.split("; back off and retry")[0] if hint else None
    if hint and core not in msg:
        msg = f"{msg} ({hint})"
    typer.echo(f"Error: {msg}", err=True)
    return typer.Exit(code=1)


def _print(data: Any) -> None:
    typer.echo(json.dumps(data, indent=2, default=str))


# ---------------- upload helpers ----------------


def _collect_files(path: Path, recursive: bool) -> list[Path]:
    if path.is_file():
        return [path]
    if path.is_dir():
        if recursive:
            return sorted(p for p in path.rglob("*") if p.is_file())
        return sorted(p for p in path.iterdir() if p.is_file())
    raise client.GofileError("error-file", f"not a file or folder: {path}")


def _print_uploads(
    console: Console, results: list[tuple[Path, dict[str, Any]]]
) -> None:
    table = Table(title="Uploaded files")
    table.add_column("File", style="cyan")
    table.add_column("Size", justify="right")
    table.add_column("Download page", style="green")
    table.add_column("Parent folder", style="dim")
    for f, data in results:
        table.add_row(
            f.name,
            str(data.get("size", "")),
            str(data.get("downloadPage", "")),
            str(data.get("parentFolder", "")),
        )
    # Download pages and folder UUIDs are meant to be copied. Rich shrinks
    # columns to the console width and ellipsizes them, which mangles both
    # when stdout is not a wide terminal, so widen past the measured table.
    needed = Console(width=10_000).measure(table).maximum
    if needed > console.width:
        console = Console(width=needed)
    console.print(table)


def _guest_token_from(data: Any) -> str | None:
    if not isinstance(data, dict):
        return None
    issued = data.get("guestToken")
    if isinstance(issued, str) and issued:
        return issued
    return None


def _print_guest_token(guest_token: str | None) -> None:
    if not guest_token:
        return
    typer.echo(
        "Guest token (save it; this account has no email):\n" + guest_token,
        err=True,
    )


def _do_upload(
    ctx: typer.Context,
    paths,
    folder_id,
    recursive,
    timeout,
    *,
    region: str | None,
    guest: bool,
) -> None:
    token = (ctx.obj or {}).get("token")
    if guest:
        if token:
            typer.echo("Error: --guest cannot be combined with a token.", err=True)
            raise typer.Exit(code=1)
        token = None
    elif not token:
        typer.echo(
            "Error: no API token. Set --token, or $GOFILE_API_TOKEN "
            "(fnox exec --only GOFILE_API_TOKEN -- ...), or pass --guest.",
            err=True,
        )
        raise typer.Exit(code=1)
    try:
        client.upload_host(region)
    except client.GofileError as exc:
        raise _fail(exc) from None
    files: list[Path] = []
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            collected = _collect_files(p, recursive)
            if not collected:
                typer.echo(f"Error: no files found in folder: {p}", err=True)
                raise typer.Exit(code=1)
            files.extend(collected)
        elif p.is_file():
            files.append(p)
        else:
            typer.echo(f"Error: path does not exist: {p}", err=True)
            raise typer.Exit(code=1)
    if not files:
        typer.echo("Error: no files to upload.", err=True)
        raise typer.Exit(code=1)
    current_folder = folder_id
    console = Console()
    # Progress is status output and belongs on stderr, so stdout holds only
    # the result table (and stays empty when the upload fails).
    progress_console = Console(stderr=True)
    results: list[tuple[Path, dict[str, Any]]] = []
    guest_token: str | None = None
    missing_guest_token = False
    missing_parent_folder = False
    with Progress(
        SpinnerColumn(),
        TextColumn("[bold blue]{task.description}[/bold blue]"),
        BarColumn(),
        TextColumn("{task.completed}/{task.total}"),
        TimeElapsedColumn(),
        console=progress_console,
        transient=True,
    ) as progress:
        task = progress.add_task("Uploading to Gofile", total=len(files))
        for f in files:
            progress.update(task, description=f"Uploading {f.name}")
            try:
                data = client.upload_file(
                    f,
                    token=token,
                    folder_id=current_folder,
                    region=region,
                    timeout=timeout,
                )
            except client.GofileError as exc:
                # Report what did land before failing on the file that broke:
                # without this, a mid-run drop silently loses uploads the
                # user may not be able to find again. The guest token has to
                # be printed here too, or a mid-batch failure orphans it.
                if results:
                    typer.echo(
                        f"Error: {exc} after {len(results)} of {len(files)} file(s);",
                        err=True,
                    )
                    _print_uploads(console, results)
                _print_guest_token(guest_token)
                raise _fail(exc) from None
            if guest and guest_token is None and not missing_guest_token:
                issued = _guest_token_from(data)
                if issued:
                    token = issued
                    guest_token = issued
                else:
                    missing_guest_token = True
                    if len(files) > 1:
                        typer.echo(
                            "Warning: upload response had no guestToken; "
                            "later files may land in a different guest account.",
                            err=True,
                        )
            if not isinstance(data, dict):
                data = {"result": data}
            results.append((f, data))
            if current_folder is None:
                current_folder = data.get("parentFolder")
                if not current_folder and len(files) > 1 and not missing_parent_folder:
                    # `current_folder` stays None, so without a flag this would
                    # repeat for every remaining file. Without a destination the
                    # API creates a fresh public folder per upload, scattering
                    # the batch across links.
                    missing_parent_folder = True
                    typer.echo(
                        "Warning: upload response had no parentFolder; "
                        "later files may land in a different folder.",
                        err=True,
                    )
            progress.advance(task)

    _print_guest_token(guest_token)
    _print_uploads(console, results)


# ---------------- callback ----------------


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"{BIN_NAME} {__version__}")
        raise typer.Exit()


@app.callback()
def _callback(
    ctx: typer.Context,
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            "-V",
            callback=_version_callback,
            is_eager=True,
            help="Print the version and exit.",
        ),
    ] = False,
    token: Annotated[
        str | None,
        typer.Option(
            "--token",
            "-t",
            help="Gofile account token. Also $GOFILE_API_TOKEN or a .env file.",
        ),
    ] = None,
):
    ctx.ensure_object(dict)
    ctx.obj = {"token": resolve_token(token)}


# ---------------- help ----------------


def _suggest(name: str, target: Any) -> str:
    """Return " Did you mean 'x'?" for close command names, or "".

    Mirrors the wording Typer uses for a mistyped command, so `help foo` and
    `foo` fail the same way.
    """
    available = sorted(getattr(target, "commands", {}) or {})
    matches = difflib.get_close_matches(name, available)
    if not matches:
        return ""
    return f" Did you mean {', '.join(map(repr, matches))}?"


@app.command("help", help="Show help for the CLI or for a command path.")
def help_command(
    ctx: typer.Context,
    command: Annotated[
        list[str] | None,
        typer.Argument(help="Command path, e.g. 'contents get'. Omit for the CLI."),
    ] = None,
):
    """Show help for the CLI or for a command path."""
    current = ctx.find_root()
    target = current.command
    for name in command or []:
        get_command = getattr(target, "get_command", None)
        sub = get_command(current, name) if get_command else None
        if sub is None:
            typer.echo(
                f"Error: No such command {name!r}.{_suggest(name, target)}", err=True
            )
            raise typer.Exit(code=2)
        # Each hop needs its own context so the help header reads
        # "gofile-cli contents get" instead of just the top-level name.
        current = typer.Context(sub, info_name=name, parent=current)
        target = sub
    typer.echo(current.get_help())


# ---------------- top-level: upload ----------------


@app.command()
def upload(
    ctx: typer.Context,
    paths: Annotated[
        list[Path], typer.Argument(help="File(s) or folder(s) to upload.")
    ],
    folder_id: Annotated[
        str | None,
        typer.Option(
            "--folder-id",
            "-f",
            help="Destination folder UUID. Omit to create a new public folder at account root.",
        ),
    ] = None,
    recursive: Annotated[
        bool,
        typer.Option("--recursive", "-r", help="Upload files in subfolders too."),
    ] = False,
    region: Annotated[
        str | None,
        typer.Option("--region", help=_REGION_HELP),
    ] = None,
    guest: Annotated[
        bool,
        typer.Option(
            "--guest",
            help=(
                "Upload without an account. Prints the new guest token and "
                "reuses it for every file in the batch. Refuses when a token is set."
            ),
        ),
    ] = False,
    timeout: Annotated[
        float, typer.Option("--timeout", help="Request timeout in seconds.")
    ] = 120.0,
):
    """Upload one or more files or folders to Gofile."""
    _do_upload(
        ctx,
        paths,
        folder_id,
        recursive,
        timeout,
        region=region,
        guest=guest,
    )


# ---------------- account ----------------


@account_app.command("create")
def account_create(
    ctx: typer.Context,
    email: Annotated[
        str | None,
        typer.Option(
            "--email",
            "-e",
            help="Email for a standard, recoverable account. Omit for a guest account.",
        ),
    ] = None,
):
    """Create a Gofile account (guest if no email)."""
    token = (ctx.obj or {}).get("token")
    try:
        data = client.create_account(email=email, token=token)
    except client.GofileError as exc:
        raise _fail(exc) from None
    _print(data)


@account_app.command("getid")
def account_getid(ctx: typer.Context):
    """Resolve the account behind the current token."""
    token = _require_token(ctx)
    try:
        data = client.get_account_id(token=token)
    except client.GofileError as exc:
        raise _fail(exc) from None
    _print(data)


@account_app.command("show")
def account_show(
    ctx: typer.Context,
    account_id: Annotated[
        str | None, typer.Argument(help="Account UUID. Omit to resolve from token.")
    ] = None,
):
    """Show full account details."""
    token = _require_token(ctx)
    if not account_id:
        try:
            info = client.get_account_id(token=token)
        except client.GofileError as exc:
            raise _fail(exc) from None
        account_id = info.get("id") if isinstance(info, dict) else None
        if not account_id:
            typer.echo("Error: could not resolve account id.", err=True)
            raise typer.Exit(code=1)
    try:
        data = client.get_account(account_id, token=token)
    except client.GofileError as exc:
        raise _fail(exc) from None
    _print(data)


@account_app.command("reset-token")
def account_reset_token(
    ctx: typer.Context,
    account_id: Annotated[str, typer.Argument(help="Account UUID.")],
    yes: Annotated[
        bool, typer.Option("--yes", "-y", help="Confirm token reset.")
    ] = False,
):
    """Invalidate the current token and email a new one (never for guests)."""
    if not yes:
        typer.echo(
            "Refusing without --yes: this invalidates the current token immediately.",
            err=True,
        )
        raise typer.Exit(code=1)
    token = _require_token(ctx)
    try:
        info = client.get_account_id(token=token)
    except client.GofileError as exc:
        raise _fail(exc) from None
    if isinstance(info, dict) and info.get("tier") == "guest":
        # The docs: resetting a guest token loses the account for good, since
        # its synthetic address receives no sign-in link.
        typer.echo(
            "Refusing: resetting a guest account's token makes the account "
            "unrecoverable (its address receives no email).",
            err=True,
        )
        raise typer.Exit(code=1)
    try:
        data = client.reset_token(account_id, token=token)
    except client.GofileError as exc:
        raise _fail(exc) from None
    _print(data)


# ---------------- contents ----------------


@contents_app.command("create-folder")
def contents_create_folder(
    ctx: typer.Context,
    parent_folder_id: Annotated[
        str, typer.Argument(help="Parent folder UUID (root folder UUID for top-level).")
    ],
    name: Annotated[
        str | None,
        typer.Option(
            "--name", "-n", help="Folder display name. Omit to auto-generate."
        ),
    ] = None,
    public: Annotated[
        bool | None,
        typer.Option(
            "--public/--private", help="Shareable by link. Omit to inherit parent."
        ),
    ] = None,
):
    """Create a folder inside a parent folder."""
    token = _require_token(ctx)
    try:
        data = client.create_folder(
            parent_folder_id, folder_name=name, public=public, token=token
        )
    except client.GofileError as exc:
        raise _fail(exc) from None
    _print(data)


@contents_app.command("get")
def contents_get(
    ctx: typer.Context,
    content_id: Annotated[str, typer.Argument(help="Folder/file UUID or share code.")],
    password: Annotated[
        str | None,
        typer.Option(
            "--password",
            help="Folder password, plaintext (hashed with SHA-256 before sending).",
        ),
    ] = None,
    page: Annotated[
        int | None, typer.Option("--page", help="Page number (1-based).")
    ] = None,
    page_size: Annotated[
        int | None, typer.Option("--page-size", help="Items per page.")
    ] = None,
    sort_field: Annotated[
        str | None,
        typer.Option("--sort-field", help="createTime|name|size|downloads|mimetype."),
    ] = None,
    sort_direction: Annotated[
        int | None,
        typer.Option(
            "--sort-direction",
            help="1 ascending, -1 descending (API default when omitted: -1).",
        ),
    ] = None,
    content_filter: Annotated[
        str | None,
        typer.Option(
            "--filter", help="Case-insensitive substring filter on child names/tags."
        ),
    ] = None,
    maxdepth: Annotated[
        int | None,
        typer.Option("--maxdepth", help="Nested children depth 1-16 (default 1)."),
    ] = None,
):
    """Read a folder (metadata + children) or a single file's metadata (Premium)."""
    token = _require_token(ctx)
    try:
        data, meta = client.get_content(
            content_id,
            token=token,
            password=password,
            page=page,
            page_size=page_size,
            sort_field=sort_field,
            sort_direction=sort_direction,
            content_filter=content_filter,
            maxdepth=maxdepth,
        )
    except client.GofileError as exc:
        raise _fail(exc) from None
    out = {"data": data}
    if meta is not None:
        out["metadata"] = meta
    _print(out)


@contents_app.command("update")
def contents_update(
    ctx: typer.Context,
    content_id: Annotated[
        str, typer.Argument(help="Content UUID (share codes not accepted).")
    ],
    name: Annotated[
        str | None, typer.Option("--name", help="New content name (max 255).")
    ] = None,
    description: Annotated[
        str | None,
        typer.Option(
            "--description",
            help="Folder description (markdown, max 2000). Empty removes.",
        ),
    ] = None,
    tags: Annotated[
        str | None,
        typer.Option("--tags", help="Comma-separated tags. Empty removes all."),
    ] = None,
    public: Annotated[
        bool | None,
        typer.Option("--public/--no-public", help="Make folder public/private."),
    ] = None,
    password: Annotated[
        str | None,
        typer.Option(
            "--password",
            help="Password 4-100 chars, plaintext (SHA-256 hashed); empty removes.",
        ),
    ] = None,
    expiry: Annotated[
        int | None,
        typer.Option("--expiry", help="Expiration Unix timestamp; 0 removes."),
    ] = None,
    mod_time: Annotated[
        int | None, typer.Option("--mod-time", help="Modification time Unix timestamp.")
    ] = None,
    delete_after_expiry: Annotated[
        bool | None,
        typer.Option(
            "--delete-after-expiry",
            help="Premium: permanently delete on expiry. Requires --expiry.",
        ),
    ] = None,
):
    """Update one or more attributes of a file or folder (one API call per attribute)."""
    token = _require_token(ctx)
    if delete_after_expiry is not None and expiry is None:
        typer.echo(
            "Warning: --delete-after-expiry is ignored without --expiry; "
            "the API only pairs it with an expiry value.",
            err=True,
        )
    updates: list[tuple[str, Any]] = []
    if name is not None:
        updates.append(("name", name))
    if description is not None:
        updates.append(("description", description))
    if tags is not None:
        updates.append(("tags", tags))
    if public is not None:
        updates.append(("public", public))
    if password is not None:
        updates.append(("password", password))
    if expiry is not None:
        updates.append(("expiry", expiry if expiry != 0 else ""))
    if mod_time is not None:
        updates.append(("modTime", mod_time))
    if not updates:
        typer.echo("Error: no attribute provided.", err=True)
        raise typer.Exit(code=1)
    results = []
    for attr, val in updates:
        try:
            extra = {}
            if attr == "expiry" and delete_after_expiry is not None:
                extra["delete_after_expiry"] = delete_after_expiry
            data = client.update_content(content_id, attr, val, token=token, **extra)
        except client.GofileError as exc:
            raise _fail(exc) from None
        results.append({"attribute": attr, "data": data})
    _print(results if len(results) > 1 else results[0]["data"])


@contents_app.command("delete")
def contents_delete(
    ctx: typer.Context,
    contents_ids: Annotated[list[str], typer.Argument(help="Content UUIDs to delete.")],
    yes: Annotated[bool, typer.Option("--yes", "-y", help="Confirm deletion.")] = False,
):
    """Delete files and/or folders (recursive for folders)."""
    if not yes:
        typer.echo("Refusing without --yes.", err=True)
        raise typer.Exit(code=1)
    token = _require_token(ctx)
    try:
        data = client.delete_contents(contents_ids, token=token)
    except client.GofileError as exc:
        raise _fail(exc) from None
    _print(data)


@contents_app.command("copy")
def contents_copy(
    ctx: typer.Context,
    contents_ids: Annotated[list[str], typer.Argument(help="Content UUIDs to copy.")],
    to: Annotated[str, typer.Option("--to", "-t", help="Destination folder UUID.")],
    password: Annotated[
        str | None,
        typer.Option(
            "--password", help="Source password, plaintext (hashed with SHA-256)."
        ),
    ] = None,
):
    """Copy files/folders into a destination folder (Premium)."""
    token = _require_token(ctx)
    try:
        data = client.copy_contents(contents_ids, to, password=password, token=token)
    except client.GofileError as exc:
        raise _fail(exc) from None
    _print(data)


@contents_app.command("move")
def contents_move(
    ctx: typer.Context,
    contents_ids: Annotated[list[str], typer.Argument(help="Content UUIDs to move.")],
    to: Annotated[str, typer.Option("--to", "-t", help="Destination folder UUID.")],
):
    """Move files/folders into another folder (Premium)."""
    token = _require_token(ctx)
    try:
        data = client.move_contents(contents_ids, to, token=token)
    except client.GofileError as exc:
        raise _fail(exc) from None
    _print(data)


@contents_app.command("import")
def contents_import(
    ctx: typer.Context,
    contents_ids: Annotated[list[str], typer.Argument(help="Content UUIDs to import.")],
    password: Annotated[
        str | None,
        typer.Option(
            "--password", help="Source password, plaintext (hashed with SHA-256)."
        ),
    ] = None,
):
    """Import shared content into your account (Premium)."""
    token = _require_token(ctx)
    try:
        data = client.import_contents(contents_ids, password=password, token=token)
    except client.GofileError as exc:
        raise _fail(exc) from None
    _print(data)


@contents_app.command("search")
def contents_search(
    ctx: typer.Context,
    content_id: Annotated[
        str, typer.Argument(help="Folder UUID or share code to search in.")
    ],
    searched_string: Annotated[
        str, typer.Argument(help="Text to match against names and tags.")
    ],
    password: Annotated[
        str | None,
        typer.Option(
            "--password",
            help="Folder password, plaintext (hashed with SHA-256 before sending).",
        ),
    ] = None,
    create_time_from: Annotated[
        int | None,
        typer.Option(
            "--from", help="Only content created at/after this Unix timestamp."
        ),
    ] = None,
    create_time_to: Annotated[
        int | None,
        typer.Option(
            "--to", help="Only content created at/before this Unix timestamp."
        ),
    ] = None,
):
    """Search a folder recursively by name or tags (Premium)."""
    token = _require_token(ctx)
    try:
        data = client.search_contents(
            content_id,
            searched_string,
            password=password,
            create_time_from=create_time_from,
            create_time_to=create_time_to,
            token=token,
        )
    except client.GofileError as exc:
        raise _fail(exc) from None
    _print(data)


# ---------------- direct links ----------------


@directlinks_app.command("create")
def directlinks_create(
    ctx: typer.Context,
    content_id: Annotated[str, typer.Argument(help="Content UUID.")],
    expire_time: Annotated[
        int | None,
        typer.Option("--expire", help="Expiry Unix timestamp. Omit for never."),
    ] = None,
    ips: Annotated[
        list[str] | None, typer.Option("--ip", help="Allowed IPv4 (repeatable).")
    ] = None,
    domains_allowed: Annotated[
        list[str] | None,
        typer.Option("--domain-allowed", help="Allowed referring domain (repeatable)."),
    ] = None,
    domains_blocked: Annotated[
        list[str] | None,
        typer.Option("--domain-blocked", help="Blocked referring domain (repeatable)."),
    ] = None,
    auth: Annotated[
        list[str] | None,
        typer.Option("--auth", help="HTTP basic auth 'user:pass' (repeatable)."),
    ] = None,
):
    """Create a direct link (Premium).

    A content can carry at most 100 direct links, each with its own restrictions.
    """
    token = _require_token(ctx)
    try:
        data = client.create_direct_link(
            content_id,
            expire_time=expire_time,
            source_ips_allowed=ips,
            domains_allowed=domains_allowed,
            domains_blocked=domains_blocked,
            auth=auth,
            token=token,
        )
    except client.GofileError as exc:
        raise _fail(exc) from None
    _print(data)


@directlinks_app.command("update")
def directlinks_update(
    ctx: typer.Context,
    content_id: Annotated[str, typer.Argument(help="Content UUID.")],
    direct_link_id: Annotated[str, typer.Argument(help="Direct link UUID.")],
    expire_time: Annotated[
        int | None,
        typer.Option("--expire", help="New expiry Unix timestamp; 4102444800 = never."),
    ] = None,
    ips: Annotated[
        list[str] | None,
        typer.Option("--ip", help="Replacement IPv4 allowlist (repeatable)."),
    ] = None,
    domains_allowed: Annotated[
        list[str] | None,
        typer.Option(
            "--domain-allowed", help="Replacement allowed domains (repeatable)."
        ),
    ] = None,
    domains_blocked: Annotated[
        list[str] | None,
        typer.Option(
            "--domain-blocked", help="Replacement blocked domains (repeatable)."
        ),
    ] = None,
    auth: Annotated[
        list[str] | None,
        typer.Option("--auth", help="Replacement 'user:pass' pairs (repeatable)."),
    ] = None,
    clear_ips: Annotated[
        bool, typer.Option("--clear-ips", help="Remove IP allowlist.")
    ] = False,
    clear_domains_allowed: Annotated[
        bool, typer.Option("--clear-domains-allowed", help="Remove allowed domains.")
    ] = False,
    clear_domains_blocked: Annotated[
        bool, typer.Option("--clear-domains-blocked", help="Remove blocked domains.")
    ] = False,
    clear_auth: Annotated[
        bool, typer.Option("--clear-auth", help="Remove auth.")
    ] = False,
):
    """Update a direct link (Premium). Omitted fields keep their current value."""
    token = _require_token(ctx)
    kwargs: dict[str, Any] = {}
    if expire_time is not None:
        kwargs["expire_time"] = expire_time
    if ips is not None:
        kwargs["source_ips_allowed"] = ips
    if clear_ips:
        kwargs["source_ips_allowed"] = []
    if domains_allowed is not None:
        kwargs["domains_allowed"] = domains_allowed
    if clear_domains_allowed:
        kwargs["domains_allowed"] = []
    if domains_blocked is not None:
        kwargs["domains_blocked"] = domains_blocked
    if clear_domains_blocked:
        kwargs["domains_blocked"] = []
    if auth is not None:
        kwargs["auth"] = auth
    if clear_auth:
        kwargs["auth"] = []
    try:
        data = client.update_direct_link(
            content_id, direct_link_id, token=token, **kwargs
        )
    except client.GofileError as exc:
        raise _fail(exc) from None
    _print(data)


@directlinks_app.command("delete")
def directlinks_delete(
    ctx: typer.Context,
    content_id: Annotated[str, typer.Argument(help="Content UUID.")],
    direct_link_id: Annotated[str, typer.Argument(help="Direct link UUID.")],
    yes: Annotated[bool, typer.Option("--yes", "-y", help="Confirm deletion.")] = False,
):
    """Delete a direct link (Premium)."""
    if not yes:
        typer.echo("Refusing without --yes.", err=True)
        raise typer.Exit(code=1)
    token = _require_token(ctx)
    try:
        data = client.delete_direct_link(content_id, direct_link_id, token=token)
    except client.GofileError as exc:
        raise _fail(exc) from None
    _print(data)


# ---------------- convenience aliases ----------------


@app.command("whoami")
def whoami(ctx: typer.Context):
    """Print the current account's full details."""
    ctx.invoke(account_show, ctx=ctx, account_id=None)


# Same callbacks as the contents commands, so an alias cannot drop a flag.
app.command("mkdir", help="Alias for 'contents create-folder'.")(contents_create_folder)
app.command("rm", help="Alias for 'contents delete'.")(contents_delete)
app.command("ls", help="Alias for 'contents get'.")(contents_get)
app.command("up", help="Alias for 'upload'.")(upload)
app.command("me", help="Alias for 'whoami'.")(whoami)

# Group aliases reuse the same Typer instance, so subcommands stay in step.
app.add_typer(account_app, name="acc", help="Alias for 'account'.")
app.add_typer(directlinks_app, name="dl", help="Alias for 'directlinks'.")

# Hidden subcommand aliases: out of the help panels, but the completion spec
# and the "Did you mean" suggestions still know them.
contents_app.command("ls", hidden=True, help="Alias for 'get'.")(contents_get)
contents_app.command("rm", hidden=True, help="Alias for 'delete'.")(contents_delete)
contents_app.command("cp", hidden=True, help="Alias for 'copy'.")(contents_copy)
contents_app.command("mv", hidden=True, help="Alias for 'move'.")(contents_move)
directlinks_app.command("rm", hidden=True, help="Alias for 'delete'.")(
    directlinks_delete
)


# ---------------- usage spec ----------------


def usage_spec() -> str:
    spec = _RICH_MARKUP.sub("", generate(app, BIN_NAME))
    # Patch known typer_usage gaps here so the committed spec stays exactly
    # reproducible via `uv run gofile-cli --usage-spec` (CI diffs this output):
    # 1. It emits the boolean default of the --version option as the spec
    #    version (e.g. `version False`); replace it with the real version.
    spec = re.sub(r"(?m)^version .+$", f'version "{__version__}"', spec, count=1)
    if not re.search(r'(?m)^version "', spec):
        spec = re.sub(
            r"(?m)^(bin \S+)$", rf'\g<1>\nversion "{__version__}"', spec, count=1
        )
    # 2. It only detects negations shaped like "--no-...", so Typer's
    #    --public/--private pairs lose their negative form; add it explicitly.
    #    mkdir and contents create-folder share one callback, so one string.
    spec = spec.replace(
        'flag --public help="Shareable by link. Omit to inherit parent."',
        'flag --public negate=--private help="Shareable by link. Omit to inherit parent."',
    )
    return spec


def _known_commands() -> set[str]:
    """Top-level command names, derived from the Typer app.

    Derived rather than hardcoded so a new command automatically opts out of
    the bare-path-is-an-upload inference in main(); a hand-maintained list
    would silently break new commands that share a name with a local file.
    """
    names: set[str] = set()
    for info in app.registered_commands:
        # Typer derives the command name from the callback when not explicit;
        # fall back to the function name, which is what Typer uses.
        name = getattr(info, "name", None) or getattr(info.callback, "__name__", "")
        if name:
            names.add(name)
    for group in app.registered_groups:
        name = getattr(group, "name", None)
        if name:
            names.add(name)
    return names


KNOWN_COMMANDS = _known_commands()


def main() -> None:
    for argument in sys.argv[1:]:
        if argument == "--":
            break
        if argument == "--usage-spec":
            print(usage_spec())
            raise SystemExit(0)
    args = sys.argv[1:]
    if (
        args
        and not args[0].startswith("-")
        and args[0] not in KNOWN_COMMANDS
        and Path(args[0]).exists()
    ):
        sys.argv = [sys.argv[0], "upload", *args]
    app()


if __name__ == "__main__":
    main()
