"""English messages — the reference catalog.

Keys must match ``locales/id.py`` one-for-one, including ``{placeholders}``;
tests assert that. Values are plain ``str.format`` templates.
"""

MESSAGES: dict[str, str] = {
    # ---------------- aliases ----------------
    "alias.acc": "Alias for 'account'.",
    "alias.contents.cp": "Alias for 'copy'.",
    "alias.contents.ls": "Alias for 'get'.",
    "alias.contents.mv": "Alias for 'move'.",
    "alias.contents.rm": "Alias for 'delete'.",
    "alias.directlinks.rm": "Alias for 'delete'.",
    "alias.dl": "Alias for 'directlinks'.",
    "alias.ls": "Alias for 'contents get'.",
    "alias.me": "Alias for 'whoami'.",
    "alias.mkdir": "Alias for 'contents create-folder'.",
    "alias.rm": "Alias for 'contents delete'.",
    "alias.up": "Alias for 'upload'.",
    # ---------------- top level ----------------
    "app.about": (
        "Manage files and folders on [blue]Gofile[/blue] from the command line."
    ),
    "group.account.about": "Manage Gofile accounts.",
    "group.contents.about": "Manage files and folders.",
    "group.directlinks.about": "Manage direct links (Premium).",
    # ---------------- arguments ----------------
    "arg.account.account_id": "Account UUID.",
    "arg.account.show.account_id": "Account UUID. Omit to resolve from token.",
    "arg.contents.content_id": "Folder/file UUID or share code.",
    "arg.contents.content_uuid": "Content UUID.",
    "arg.contents.copy_ids": "Content UUIDs to copy.",
    "arg.contents.delete_ids": "Content UUIDs to delete.",
    "arg.contents.import_ids": "Content UUIDs to import.",
    "arg.contents.move_ids": "Content UUIDs to move.",
    "arg.contents.parent_folder_id": (
        "Parent folder UUID (root folder UUID for top-level)."
    ),
    "arg.contents.search_folder": "Folder UUID or share code to search in.",
    "arg.contents.searched_string": "Text to match against names and tags.",
    "arg.contents.update_content_id": "Content UUID (share codes not accepted).",
    "arg.directlinks.id": "Direct link UUID.",
    "arg.help.command": "Command path, e.g. 'contents get'. Omit for the CLI.",
    "arg.upload.paths": "File(s) or folder(s) to upload.",
    # ---------------- client messages ----------------
    "client.not_a_file": "not a file: {path}",
    "client.not_a_path": "not a file or folder: {path}",
    "client.not_json_object": "response was not a JSON object",
    "client.timed_out": "request timed out",
    "client.unknown_region": "unknown upload region {region} (choose {known})",
    # ---------------- command help ----------------
    "cmd.account.create.help": "Create a Gofile account (guest if no email).",
    "cmd.account.getid.help": "Resolve the account behind the current token.",
    "cmd.account.reset_token.help": (
        "Invalidate the current token and email a new one (never for guests)."
    ),
    "cmd.account.show.help": "Show full account details.",
    "cmd.contents.copy.help": "Copy files/folders into a destination folder (Premium).",
    "cmd.contents.create_folder.help": "Create a folder inside a parent folder.",
    "cmd.contents.delete.help": "Delete files and/or folders (recursive for folders).",
    "cmd.contents.get.help": (
        "Read a folder (metadata + children) or a single file's metadata (Premium)."
    ),
    "cmd.contents.import.help": "Import shared content into your account (Premium).",
    "cmd.contents.move.help": "Move files/folders into another folder (Premium).",
    "cmd.contents.search.help": (
        "Search a folder recursively by name or tags (Premium)."
    ),
    "cmd.contents.update.help": (
        "Update one or more attributes of a file or folder (one API call per"
        " attribute)."
    ),
    "cmd.directlinks.create.help": (
        "Create a direct link (Premium).\n\n"
        "A content can carry at most 100 direct links, each with its own"
        " restrictions."
    ),
    "cmd.directlinks.delete.help": "Delete a direct link (Premium).",
    "cmd.directlinks.update.help": (
        "Update a direct link (Premium). Omitted fields keep their current value."
    ),
    "cmd.help.help": "Show help for the CLI or for a command path.",
    "cmd.upload.help": "Upload one or more files or folders to Gofile.",
    "cmd.whoami.help": "Print the current account's full details.",
    # ---------------- errors and warnings ----------------
    "err.guest_with_token": "Error: --guest cannot be combined with a token.",
    "err.no_attribute": "Error: no attribute provided.",
    "err.no_files": "Error: no files to upload.",
    "err.no_files_in_folder": "Error: no files found in folder: {path}",
    "err.no_such_command": "Error: No such command {name}.",
    "err.no_token": (
        "Error: no API token. Set --token, or $GOFILE_API_TOKEN"
        " (fnox exec --only GOFILE_API_TOKEN -- ...)."
    ),
    "err.no_token_guest": (
        "Error: no API token. Set --token, or $GOFILE_API_TOKEN"
        " (fnox exec --only GOFILE_API_TOKEN -- ...), or pass --guest."
    ),
    "err.path_missing": "Error: path does not exist: {path}",
    "err.prefix": "Error: {message}",
    "err.refuse_guest_reset": (
        "Refusing: resetting a guest account's token makes the account"
        " unrecoverable (its address receives no email)."
    ),
    "err.refuse_reset": (
        "Refusing without --yes: this invalidates the current token immediately."
    ),
    "err.refuse_yes": "Refusing without --yes.",
    "err.resolve_account_id": "Error: could not resolve account id.",
    "err.unknown_language": ("Error: unknown language '{lang}' (choose {languages})."),
    "err.upload_batch_partial": ("Error: {error} after {done} of {total} file(s);"),
    # ---------------- error status hints ----------------
    "hint.error-accountId": "the account id does not match the token's account",
    "hint.error-field": "a parameter failed validation",
    "hint.error-limits": "account quota exceeded (storage or content count)",
    "hint.error-notFound": ("unknown content, or recycled content you do not own"),
    "hint.error-notOwner": "the content belongs to another account",
    "hint.error-notPremium": "this endpoint requires a Premium account",
    "hint.error-owner": "the content belongs to another account",
    "hint.error-premiumRequired": "this requires a Premium account",
    "hint.error-protectedFolder": ("the root folder and recycle bin are protected"),
    "hint.error-rootFolder": "the root folder cannot be modified this way",
    "hint.error-token": "no token, or the token was rejected",
    "hint.error-wrongToken": "the token was rejected",
    "hint.rate_limit": "rate limit exceeded; back off and retry",
    "hint.rate_limit_wait": "rate limit exceeded; back off and retry after {seconds}s",
    "help.did_you_mean": " Did you mean {matches}?",
    # ---------------- options ----------------
    "opt.account.email": (
        "Email for a standard, recoverable account. Omit for a guest account."
    ),
    "opt.account.reset_yes": "Confirm token reset.",
    "opt.contents.delete_after_expiry": (
        "Premium: permanently delete on expiry. Requires --expiry."
    ),
    "opt.contents.description": (
        "Folder description (markdown, max 2000). Empty removes."
    ),
    "opt.contents.expiry": "Expiration Unix timestamp; 0 removes.",
    "opt.contents.filter": ("Case-insensitive substring filter on child names/tags."),
    "opt.contents.folder_name": "Folder display name. Omit to auto-generate.",
    "opt.contents.from": "Only content created at/after this Unix timestamp.",
    "opt.contents.maxdepth": "Nested children depth 1-16 (default 1).",
    "opt.contents.mod_time": "Modification time Unix timestamp.",
    "opt.contents.new_name": "New content name (max 255).",
    "opt.contents.page": "Page number (1-based).",
    "opt.contents.page_size": "Items per page.",
    "opt.contents.password": (
        "Folder password, plaintext (hashed with SHA-256 before sending)."
    ),
    "opt.contents.public_create": "Shareable by link. Omit to inherit parent.",
    "opt.contents.public_update": "Make folder public/private.",
    "opt.contents.sort_direction": (
        "1 ascending, -1 descending (API default when omitted: -1)."
    ),
    "opt.contents.sort_field": "createTime|name|size|downloads|mimetype.",
    "opt.contents.tags": "Comma-separated tags. Empty removes all.",
    "opt.contents.to": "Only content created at/before this Unix timestamp.",
    "opt.contents.update_password": (
        "Password 4-100 chars, plaintext (SHA-256 hashed); empty removes."
    ),
    "opt.destination": "Destination folder UUID.",
    "opt.directlinks.auth": "HTTP basic auth 'user:pass' (repeatable).",
    "opt.directlinks.auth_update": "Replacement 'user:pass' pairs (repeatable).",
    "opt.directlinks.clear_auth": "Remove auth.",
    "opt.directlinks.clear_domains_allowed": "Remove allowed domains.",
    "opt.directlinks.clear_domains_blocked": "Remove blocked domains.",
    "opt.directlinks.clear_ips": "Remove IP allowlist.",
    "opt.directlinks.domain_allowed": "Allowed referring domain (repeatable).",
    "opt.directlinks.domain_allowed_update": (
        "Replacement allowed domains (repeatable)."
    ),
    "opt.directlinks.domain_blocked": "Blocked referring domain (repeatable).",
    "opt.directlinks.domain_blocked_update": (
        "Replacement blocked domains (repeatable)."
    ),
    "opt.directlinks.expire": "Expiry Unix timestamp. Omit for never.",
    "opt.directlinks.expire_update": ("New expiry Unix timestamp; 4102444800 = never."),
    "opt.directlinks.ip": "Allowed IPv4 (repeatable).",
    "opt.directlinks.ip_update": "Replacement IPv4 allowlist (repeatable).",
    "opt.lang": ("Output language (en, id). Also $GOFILE_LANG or the system locale."),
    "opt.source_password": "Source password, plaintext (hashed with SHA-256).",
    "opt.token": "Gofile account token. Also $GOFILE_API_TOKEN or a .env file.",
    "opt.upload.folder_id": (
        "Destination folder UUID. Omit to create a new public folder at account root."
    ),
    "opt.upload.guest": (
        "Upload without an account. Prints the new guest token and reuses it for"
        " every file in the batch. Refuses when a token is set."
    ),
    "opt.upload.recursive": "Upload files in subfolders too.",
    "opt.upload.region": ("Upload region ({choices}). Default is the closest region."),
    "opt.upload.timeout": "Request timeout in seconds.",
    "opt.version": "Print the version and exit.",
    "opt.yes_delete": "Confirm deletion.",
    # ---------------- output ----------------
    "out.guest_token": ("Guest token (save it; this account has no email):\n{token}"),
    "out.table.download_page": "Download page",
    "out.table.file": "File",
    "out.table.parent_folder": "Parent folder",
    "out.table.size": "Size",
    "out.table.title": "Uploaded files",
    "out.uploading": "Uploading to Gofile",
    "out.uploading_file": "Uploading {name}",
    # ---------------- warnings ----------------
    "warn.delete_after_expiry": (
        "Warning: --delete-after-expiry is ignored without --expiry; the API"
        " only pairs it with an expiry value."
    ),
    "warn.missing_guest_token": (
        "Warning: upload response had no guestToken; later files may land in a"
        " different guest account."
    ),
    "warn.missing_parent_folder": (
        "Warning: upload response had no parentFolder; later files may land in a"
        " different folder."
    ),
}
