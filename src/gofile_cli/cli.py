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

from . import client, i18n
from .auth import resolve_token
from .i18n import t

BIN_NAME = "gofile-cli"

try:
    __version__ = importlib.metadata.version("gofile-cli")
except importlib.metadata.PackageNotFoundError:  # pragma: no cover - not installed
    __version__ = "0.0.0"

_RICH_MARKUP = re.compile(r"\[(?:/?[a-z][a-z ]*|/?)\]")

# -h is what half the world types first; every group accepts it.
_HELP_OPTIONS = {"help_option_names": ["-h", "--help"]}


def _region_help() -> str:
    return t("opt.upload.region", choices=", ".join(["auto", *client.UPLOAD_REGIONS]))


def _require_token(ctx: typer.Context) -> str:
    token = (ctx.obj or {}).get("token")
    if not token:
        typer.echo(t("err.no_token"), err=True)
        raise typer.Exit(code=1)
    return token


# Documented meanings, so a bare `error-owner` is actionable on its own. The
# values are catalog keys, read at error time so the active language wins.
_ERROR_HINTS = {
    "error-token": "hint.error-token",
    "error-accountId": "hint.error-accountId",
    "error-notPremium": "hint.error-notPremium",
    # Live API statuses for the same conditions as error-token / error-notPremium.
    "error-wrongToken": "hint.error-wrongToken",
    "error-premiumRequired": "hint.error-premiumRequired",
    "error-limits": "hint.error-limits",
    "error-notFound": "hint.error-notFound",
    "error-owner": "hint.error-owner",
    "error-notOwner": "hint.error-notOwner",
    "error-protectedFolder": "hint.error-protectedFolder",
    "error-rootFolder": "hint.error-rootFolder",
    "error-field": "hint.error-field",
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
_VALIDATION_KEY = "hint.error-field"
_VALIDATION_HTTP = 400


def _unknown_language(lang: str) -> str:
    return t(
        "err.unknown_language",
        lang=lang,
        languages=", ".join(i18n.SUPPORTED_LANGUAGES),
    )


def _fail(exc: Exception) -> typer.Exit:
    msg = str(exc)
    status = getattr(exc, "status", None)
    retry_after = getattr(exc, "retry_after", None)
    hint_key = _ERROR_HINTS.get(status)
    hint = t(hint_key) if hint_key else None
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
        hint = t(_VALIDATION_KEY)
    # An HTML/proxy 429 has no JSON status but is still a rate limit; HTTP
    # 429 is the one place where the code, not the envelope, is authoritative.
    if status == "error-rateLimit" or (status not in _ERROR_HINTS and http == 429):
        if retry_after is None:
            hint = t("hint.rate_limit")
        else:
            hint = t("hint.rate_limit_wait", seconds=f"{retry_after:g}")
    # The API sometimes says the same thing in its own message, so match on the
    # meaning without the measured delay: "retry 30s" must not gain a second
    # "retry after 30s" suffix.
    core = hint.split(";")[0] if hint else None
    if hint and core not in msg:
        msg = f"{msg} ({hint})"
    typer.echo(t("err.prefix", message=msg), err=True)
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
    raise client.GofileError("error-file", t("client.not_a_path", path=path))


def _print_uploads(
    console: Console, results: list[tuple[Path, dict[str, Any]]]
) -> None:
    table = Table(title=t("out.table.title"))
    table.add_column(t("out.table.file"), style="cyan")
    table.add_column(t("out.table.size"), justify="right")
    table.add_column(t("out.table.download_page"), style="green")
    table.add_column(t("out.table.parent_folder"), style="dim")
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
    typer.echo(t("out.guest_token", token=guest_token), err=True)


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
            typer.echo(t("err.guest_with_token"), err=True)
            raise typer.Exit(code=1)
        token = None
    elif not token:
        typer.echo(t("err.no_token_guest"), err=True)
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
                typer.echo(t("err.no_files_in_folder", path=p), err=True)
                raise typer.Exit(code=1)
            files.extend(collected)
        elif p.is_file():
            files.append(p)
        else:
            typer.echo(t("err.path_missing", path=p), err=True)
            raise typer.Exit(code=1)
    if not files:
        typer.echo(t("err.no_files"), err=True)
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
        task = progress.add_task(t("out.uploading"), total=len(files))
        for f in files:
            progress.update(task, description=t("out.uploading_file", name=f.name))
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
                        t(
                            "err.upload_batch_partial",
                            error=exc,
                            done=len(results),
                            total=len(files),
                        ),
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
                        typer.echo(t("warn.missing_guest_token"), err=True)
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
                    typer.echo(t("warn.missing_parent_folder"), err=True)
            progress.advance(task)

    _print_guest_token(guest_token)
    _print_uploads(console, results)


# ---------------- callback ----------------


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"{BIN_NAME} {__version__}")
        raise typer.Exit()


def _callback(
    ctx: typer.Context,
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            "-V",
            callback=_version_callback,
            is_eager=True,
            help=t("opt.version"),
        ),
    ] = False,
    token: Annotated[
        str | None,
        typer.Option(
            "--token",
            "-t",
            help=t("opt.token"),
        ),
    ] = None,
    lang: Annotated[
        str | None,
        typer.Option(
            "--lang",
            help=t("opt.lang"),
            metavar="LANG",
        ),
    ] = None,
):
    try:
        i18n.set_language(i18n.resolve_language(lang))
    except i18n.UnknownLanguage as exc:
        typer.echo(_unknown_language(exc.lang), err=True)
        raise typer.Exit(code=2) from None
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
    return t("help.did_you_mean", matches=", ".join(map(repr, matches)))


def help_command(
    ctx: typer.Context,
    command: Annotated[
        list[str] | None,
        typer.Argument(help=t("arg.help.command")),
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
                t("err.no_such_command", name=repr(name)) + _suggest(name, target),
                err=True,
            )
            raise typer.Exit(code=2)
        # Each hop needs its own context so the help header reads
        # "gofile-cli contents get" instead of just the top-level name.
        current = typer.Context(sub, info_name=name, parent=current)
        target = sub
    typer.echo(current.get_help())


# ---------------- top-level: upload ----------------


def upload(
    ctx: typer.Context,
    paths: Annotated[list[Path], typer.Argument(help=t("arg.upload.paths"))],
    folder_id: Annotated[
        str | None,
        typer.Option(
            "--folder-id",
            "-f",
            help=t("opt.upload.folder_id"),
        ),
    ] = None,
    recursive: Annotated[
        bool,
        typer.Option("--recursive", "-r", help=t("opt.upload.recursive")),
    ] = False,
    region: Annotated[
        str | None,
        typer.Option("--region", help=_region_help()),
    ] = None,
    guest: Annotated[
        bool,
        typer.Option(
            "--guest",
            help=t("opt.upload.guest"),
        ),
    ] = False,
    timeout: Annotated[
        float, typer.Option("--timeout", help=t("opt.upload.timeout"))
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


def account_create(
    ctx: typer.Context,
    email: Annotated[
        str | None,
        typer.Option(
            "--email",
            "-e",
            help=t("opt.account.email"),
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


def account_getid(ctx: typer.Context):
    """Resolve the account behind the current token."""
    token = _require_token(ctx)
    try:
        data = client.get_account_id(token=token)
    except client.GofileError as exc:
        raise _fail(exc) from None
    _print(data)


def account_show(
    ctx: typer.Context,
    account_id: Annotated[
        str | None, typer.Argument(help=t("arg.account.show.account_id"))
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
            typer.echo(t("err.resolve_account_id"), err=True)
            raise typer.Exit(code=1)
    try:
        data = client.get_account(account_id, token=token)
    except client.GofileError as exc:
        raise _fail(exc) from None
    _print(data)


def account_reset_token(
    ctx: typer.Context,
    account_id: Annotated[str, typer.Argument(help=t("arg.account.account_id"))],
    yes: Annotated[
        bool, typer.Option("--yes", "-y", help=t("opt.account.reset_yes"))
    ] = False,
):
    """Invalidate the current token and email a new one (never for guests)."""
    if not yes:
        typer.echo(t("err.refuse_reset"), err=True)
        raise typer.Exit(code=1)
    token = _require_token(ctx)
    try:
        info = client.get_account_id(token=token)
    except client.GofileError as exc:
        raise _fail(exc) from None
    if isinstance(info, dict) and info.get("tier") == "guest":
        # The docs: resetting a guest token loses the account for good, since
        # its synthetic address receives no sign-in link.
        typer.echo(t("err.refuse_guest_reset"), err=True)
        raise typer.Exit(code=1)
    try:
        data = client.reset_token(account_id, token=token)
    except client.GofileError as exc:
        raise _fail(exc) from None
    _print(data)


# ---------------- contents ----------------


def contents_create_folder(
    ctx: typer.Context,
    parent_folder_id: Annotated[
        str, typer.Argument(help=t("arg.contents.parent_folder_id"))
    ],
    name: Annotated[
        str | None,
        typer.Option("--name", "-n", help=t("opt.contents.folder_name")),
    ] = None,
    public: Annotated[
        bool | None,
        typer.Option("--public/--private", help=t("opt.contents.public_create")),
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


def contents_get(
    ctx: typer.Context,
    content_id: Annotated[str, typer.Argument(help=t("arg.contents.content_id"))],
    password: Annotated[
        str | None,
        typer.Option(
            "--password",
            help=t("opt.contents.password"),
        ),
    ] = None,
    page: Annotated[
        int | None, typer.Option("--page", help=t("opt.contents.page"))
    ] = None,
    page_size: Annotated[
        int | None, typer.Option("--page-size", help=t("opt.contents.page_size"))
    ] = None,
    sort_field: Annotated[
        str | None,
        typer.Option("--sort-field", help=t("opt.contents.sort_field")),
    ] = None,
    sort_direction: Annotated[
        int | None,
        typer.Option(
            "--sort-direction",
            help=t("opt.contents.sort_direction"),
        ),
    ] = None,
    content_filter: Annotated[
        str | None,
        typer.Option("--filter", help=t("opt.contents.filter")),
    ] = None,
    maxdepth: Annotated[
        int | None,
        typer.Option("--maxdepth", help=t("opt.contents.maxdepth")),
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


def contents_update(
    ctx: typer.Context,
    content_id: Annotated[
        str, typer.Argument(help=t("arg.contents.update_content_id"))
    ],
    name: Annotated[
        str | None, typer.Option("--name", help=t("opt.contents.new_name"))
    ] = None,
    description: Annotated[
        str | None,
        typer.Option(
            "--description",
            help=t("opt.contents.description"),
        ),
    ] = None,
    tags: Annotated[
        str | None,
        typer.Option("--tags", help=t("opt.contents.tags")),
    ] = None,
    public: Annotated[
        bool | None,
        typer.Option("--public/--no-public", help=t("opt.contents.public_update")),
    ] = None,
    password: Annotated[
        str | None,
        typer.Option(
            "--password",
            help=t("opt.contents.update_password"),
        ),
    ] = None,
    expiry: Annotated[
        int | None,
        typer.Option("--expiry", help=t("opt.contents.expiry")),
    ] = None,
    mod_time: Annotated[
        int | None, typer.Option("--mod-time", help=t("opt.contents.mod_time"))
    ] = None,
    delete_after_expiry: Annotated[
        bool | None,
        typer.Option(
            "--delete-after-expiry",
            help=t("opt.contents.delete_after_expiry"),
        ),
    ] = None,
):
    """Update one or more attributes of a file or folder (one API call per attribute)."""
    token = _require_token(ctx)
    if delete_after_expiry is not None and expiry is None:
        typer.echo(t("warn.delete_after_expiry"), err=True)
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
        typer.echo(t("err.no_attribute"), err=True)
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


def contents_delete(
    ctx: typer.Context,
    contents_ids: Annotated[
        list[str], typer.Argument(help=t("arg.contents.delete_ids"))
    ],
    yes: Annotated[bool, typer.Option("--yes", "-y", help=t("opt.yes_delete"))] = False,
):
    """Delete files and/or folders (recursive for folders)."""
    if not yes:
        typer.echo(t("err.refuse_yes"), err=True)
        raise typer.Exit(code=1)
    token = _require_token(ctx)
    try:
        data = client.delete_contents(contents_ids, token=token)
    except client.GofileError as exc:
        raise _fail(exc) from None
    _print(data)


def contents_copy(
    ctx: typer.Context,
    contents_ids: Annotated[list[str], typer.Argument(help=t("arg.contents.copy_ids"))],
    to: Annotated[str, typer.Option("--to", "-t", help=t("opt.destination"))],
    password: Annotated[
        str | None,
        typer.Option("--password", help=t("opt.source_password")),
    ] = None,
):
    """Copy files/folders into a destination folder (Premium)."""
    token = _require_token(ctx)
    try:
        data = client.copy_contents(contents_ids, to, password=password, token=token)
    except client.GofileError as exc:
        raise _fail(exc) from None
    _print(data)


def contents_move(
    ctx: typer.Context,
    contents_ids: Annotated[list[str], typer.Argument(help=t("arg.contents.move_ids"))],
    to: Annotated[str, typer.Option("--to", "-t", help=t("opt.destination"))],
):
    """Move files/folders into another folder (Premium)."""
    token = _require_token(ctx)
    try:
        data = client.move_contents(contents_ids, to, token=token)
    except client.GofileError as exc:
        raise _fail(exc) from None
    _print(data)


def contents_import(
    ctx: typer.Context,
    contents_ids: Annotated[
        list[str], typer.Argument(help=t("arg.contents.import_ids"))
    ],
    password: Annotated[
        str | None,
        typer.Option("--password", help=t("opt.source_password")),
    ] = None,
):
    """Import shared content into your account (Premium)."""
    token = _require_token(ctx)
    try:
        data = client.import_contents(contents_ids, password=password, token=token)
    except client.GofileError as exc:
        raise _fail(exc) from None
    _print(data)


def contents_search(
    ctx: typer.Context,
    content_id: Annotated[str, typer.Argument(help=t("arg.contents.search_folder"))],
    searched_string: Annotated[
        str, typer.Argument(help=t("arg.contents.searched_string"))
    ],
    password: Annotated[
        str | None,
        typer.Option(
            "--password",
            help=t("opt.contents.password"),
        ),
    ] = None,
    create_time_from: Annotated[
        int | None,
        typer.Option("--from", help=t("opt.contents.from")),
    ] = None,
    create_time_to: Annotated[
        int | None,
        typer.Option("--to", help=t("opt.contents.to")),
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


def directlinks_create(
    ctx: typer.Context,
    content_id: Annotated[str, typer.Argument(help=t("arg.contents.content_uuid"))],
    expire_time: Annotated[
        int | None,
        typer.Option("--expire", help=t("opt.directlinks.expire")),
    ] = None,
    ips: Annotated[
        list[str] | None, typer.Option("--ip", help=t("opt.directlinks.ip"))
    ] = None,
    domains_allowed: Annotated[
        list[str] | None,
        typer.Option("--domain-allowed", help=t("opt.directlinks.domain_allowed")),
    ] = None,
    domains_blocked: Annotated[
        list[str] | None,
        typer.Option("--domain-blocked", help=t("opt.directlinks.domain_blocked")),
    ] = None,
    auth: Annotated[
        list[str] | None,
        typer.Option("--auth", help=t("opt.directlinks.auth")),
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


def directlinks_update(
    ctx: typer.Context,
    content_id: Annotated[str, typer.Argument(help=t("arg.contents.content_uuid"))],
    direct_link_id: Annotated[str, typer.Argument(help=t("arg.directlinks.id"))],
    expire_time: Annotated[
        int | None,
        typer.Option("--expire", help=t("opt.directlinks.expire_update")),
    ] = None,
    ips: Annotated[
        list[str] | None,
        typer.Option("--ip", help=t("opt.directlinks.ip_update")),
    ] = None,
    domains_allowed: Annotated[
        list[str] | None,
        typer.Option(
            "--domain-allowed", help=t("opt.directlinks.domain_allowed_update")
        ),
    ] = None,
    domains_blocked: Annotated[
        list[str] | None,
        typer.Option(
            "--domain-blocked", help=t("opt.directlinks.domain_blocked_update")
        ),
    ] = None,
    auth: Annotated[
        list[str] | None,
        typer.Option("--auth", help=t("opt.directlinks.auth_update")),
    ] = None,
    clear_ips: Annotated[
        bool, typer.Option("--clear-ips", help=t("opt.directlinks.clear_ips"))
    ] = False,
    clear_domains_allowed: Annotated[
        bool,
        typer.Option(
            "--clear-domains-allowed",
            help=t("opt.directlinks.clear_domains_allowed"),
        ),
    ] = False,
    clear_domains_blocked: Annotated[
        bool,
        typer.Option(
            "--clear-domains-blocked",
            help=t("opt.directlinks.clear_domains_blocked"),
        ),
    ] = False,
    clear_auth: Annotated[
        bool, typer.Option("--clear-auth", help=t("opt.directlinks.clear_auth"))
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


def directlinks_delete(
    ctx: typer.Context,
    content_id: Annotated[str, typer.Argument(help=t("arg.contents.content_uuid"))],
    direct_link_id: Annotated[str, typer.Argument(help=t("arg.directlinks.id"))],
    yes: Annotated[bool, typer.Option("--yes", "-y", help=t("opt.yes_delete"))] = False,
):
    """Delete a direct link (Premium)."""
    if not yes:
        typer.echo(t("err.refuse_yes"), err=True)
        raise typer.Exit(code=1)
    token = _require_token(ctx)
    try:
        data = client.delete_direct_link(content_id, direct_link_id, token=token)
    except client.GofileError as exc:
        raise _fail(exc) from None
    _print(data)


def whoami(ctx: typer.Context):
    """Print the current account's full details."""
    ctx.invoke(account_show, ctx=ctx, account_id=None)


# ---------------- app assembly ----------------


def build_app() -> typer.Typer:
    """Assemble the CLI with every help string in the active language.

    Command help is read at registration time, so `--lang` has to be known
    before the app exists; `main()` guarantees that by scanning argv first.
    Tests that want another language call this inside
    ``i18n.using_language(...)``.
    """
    app = typer.Typer(
        no_args_is_help=True,
        help=t("app.about"),
        add_completion=True,
        context_settings=_HELP_OPTIONS,
    )
    account_app = typer.Typer(
        help=t("group.account.about"), context_settings=_HELP_OPTIONS
    )
    contents_app = typer.Typer(
        help=t("group.contents.about"), context_settings=_HELP_OPTIONS
    )
    directlinks_app = typer.Typer(
        help=t("group.directlinks.about"), context_settings=_HELP_OPTIONS
    )
    app.add_typer(account_app, name="account")
    app.add_typer(contents_app, name="contents")
    app.add_typer(directlinks_app, name="directlinks")

    app.callback()(_callback)
    app.command("help", help=t("cmd.help.help"))(help_command)
    app.command("upload", help=t("cmd.upload.help"))(upload)

    account_app.command("create", help=t("cmd.account.create.help"))(account_create)
    account_app.command("getid", help=t("cmd.account.getid.help"))(account_getid)
    account_app.command("show", help=t("cmd.account.show.help"))(account_show)
    account_app.command("reset-token", help=t("cmd.account.reset_token.help"))(
        account_reset_token
    )

    contents_app.command("create-folder", help=t("cmd.contents.create_folder.help"))(
        contents_create_folder
    )
    contents_app.command("get", help=t("cmd.contents.get.help"))(contents_get)
    contents_app.command("update", help=t("cmd.contents.update.help"))(contents_update)
    contents_app.command("delete", help=t("cmd.contents.delete.help"))(contents_delete)
    contents_app.command("copy", help=t("cmd.contents.copy.help"))(contents_copy)
    contents_app.command("move", help=t("cmd.contents.move.help"))(contents_move)
    contents_app.command("import", help=t("cmd.contents.import.help"))(contents_import)
    contents_app.command("search", help=t("cmd.contents.search.help"))(contents_search)

    directlinks_app.command("create", help=t("cmd.directlinks.create.help"))(
        directlinks_create
    )
    directlinks_app.command("update", help=t("cmd.directlinks.update.help"))(
        directlinks_update
    )
    directlinks_app.command("delete", help=t("cmd.directlinks.delete.help"))(
        directlinks_delete
    )

    # Convenience aliases. Same callbacks, so an alias cannot drop a flag.
    app.command("whoami", help=t("cmd.whoami.help"))(whoami)
    app.command("mkdir", help=t("alias.mkdir"))(contents_create_folder)
    app.command("rm", help=t("alias.rm"))(contents_delete)
    app.command("ls", help=t("alias.ls"))(contents_get)
    app.command("up", help=t("alias.up"))(upload)
    app.command("me", help=t("alias.me"))(whoami)

    # Group aliases reuse the same Typer instance, so subcommands stay in step.
    app.add_typer(account_app, name="acc", help=t("alias.acc"))
    app.add_typer(directlinks_app, name="dl", help=t("alias.dl"))

    # Hidden subcommand aliases: out of the help panels, but the completion
    # spec and the "Did you mean" suggestions still know them.
    contents_app.command("ls", hidden=True, help=t("alias.contents.ls"))(contents_get)
    contents_app.command("rm", hidden=True, help=t("alias.contents.rm"))(
        contents_delete
    )
    contents_app.command("cp", hidden=True, help=t("alias.contents.cp"))(contents_copy)
    contents_app.command("mv", hidden=True, help=t("alias.contents.mv"))(contents_move)
    directlinks_app.command("rm", hidden=True, help=t("alias.directlinks.rm"))(
        directlinks_delete
    )
    return app


app = build_app()


# ---------------- usage spec ----------------


def usage_spec() -> str:
    # The committed spec is language-independent: pin English so a machine
    # whose locale is Indonesian still generates byte-identical output.
    with i18n.using_language(i18n.DEFAULT_LANGUAGE):
        spec = _RICH_MARKUP.sub("", generate(build_app(), BIN_NAME))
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


def _scan_language(argv: list[str]) -> str | None:
    """Read --lang before the app is built, so help text is already in it."""
    for index, argument in enumerate(argv):
        if argument == "--":
            break
        if argument == "--lang":
            return argv[index + 1] if index + 1 < len(argv) else None
        if argument.startswith("--lang="):
            return argument.split("=", 1)[1]
    return None


def main() -> None:
    for argument in sys.argv[1:]:
        if argument == "--":
            break
        if argument == "--usage-spec":
            print(usage_spec())
            raise SystemExit(0)
    args = sys.argv[1:]
    try:
        i18n.set_language(i18n.resolve_language(_scan_language(args)))
    except i18n.UnknownLanguage as exc:
        typer.echo(_unknown_language(exc.lang), err=True)
        raise SystemExit(2) from None
    if (
        args
        and not args[0].startswith("-")
        and args[0] not in KNOWN_COMMANDS
        and Path(args[0]).exists()
    ):
        sys.argv = [sys.argv[0], "upload", *args]
    build_app()()


if __name__ == "__main__":
    main()
