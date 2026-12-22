# Gofile API Documentation

> Transcribed from the screenshot `docs/Gofile-API.png` (https://gofile.io/api).
> Sections marked "collapsed in the source screenshot" are collapsed accordions on the
> website; open https://gofile.io/api to see their payloads.

Integrate Gofile's storage and content delivery into your applications with the REST API.

> [!NOTE]
> The API is in beta — endpoints may evolve, check this page regularly.

**Sections:** Getting started · Uploading · Files & folders · Direct links · Accounts

---

# Getting started

## Authentication

Every API request is authenticated with an account token — yours is below, and on your
profile page. Three equivalent ways to send it:

| Where | How | Applies to |
|---|---|---|
| `Authorization` | `Authorization: Bearer YOUR_API_TOKEN` | Every request — recommended. |
| `token` | `?token=YOUR_API_TOKEN` | GET requests only. |
| `token` | `"token": "YOUR_API_TOKEN"` in the JSON body | Non-GET requests only. |

**Your API token — Guest 2684665003**

```text
dV4oszeTCIO0DFyPLfbaMfv6ubstXDe1
```

This is a guest account: its token is the only way back in — save it somewhere safe, or
add an account with your email address from the sidebar.

> [!WARNING]
> The token authenticates as the account itself — anyone holding it has full access. Keep
> it server-side: never embed it in public client-side code or commit it to a repository.

> [!IMPORTANT]
> Endpoints badged **PREMIUM** require a Premium account. Everything else — uploading,
> creating folders, updating and deleting content — works with any account, including
> guests.

---

## Requests & responses

All endpoints live under `https://api.gofile.io` (uploads excepted — see
[Uploading](#uploading)), speak JSON in and out, and are CORS-enabled, so browser-based
integrations work too.

Every response is wrapped in the same envelope:

**SUCCESS**

```json
{
  "status": "ok",
  "data": {}
}
```

**ERROR**

```json
{
  "status": "error-notPremium",
  "data": {}
}
```

> [!IMPORTANT]
> Always branch on the `status` field, not the HTTP code alone — a few endpoints
> historically answer HTTP 200 with an error status.

### Common error statuses

| Status | HTTP | Meaning |
|---|---:|---|
| `error-token` | 401 | No token provided, or the token was rejected. |
| `error-accountId` | 403 | The requested account id does not match the token's account. |
| `error-notPremium` | 401 | The endpoint requires a Premium account. |
| `error-rateLimit` | 429 | Rate limit exceeded — back off and retry later. |
| `error-limits` | 403 | Account quota exceeded (storage or content count). |
| `error-notFound` | 404 | Unknown content — also returned to non-owners for recycled content. |
| `error-owner` / `error-notOwner` | 401 | The content belongs to another account. |
| `error-field` | 400 | A parameter failed validation — the status names it (`error-contentsId`, `error-tags`, ...). |

---

## Conventions

- All timestamps are Unix seconds (e.g. `1754512800`).
- Content ids are UUIDs. Folders and files additionally carry a **share code** — 8
  characters on newly created content, 6 on legacy public folders, both accepted
  indefinitely. `GET /contents/{contentId}` accepts either form; mutations require the
  UUID. A code grants no extra access: private content stays owner-only.
- Folder listings paginate with `page` / `pageSize`; totals come back in a `metadata`
  object next to `data`.
- On accounts with the recycle bin enabled, deletions are recoverable. The bin endpoints
  are deliberately left out of this reference while the feature is in beta.

---

## Rate limits

Rate limits are enforced per endpoint, both per IP address and per account. Exceeded
limits answer **429** with `error-rateLimit` — back off and retry.

For security reasons, the exact values are not publicly disclosed. Normal API usage never
comes close to them.

- Repeatedly exceeding rate limits may result in automatic IP bans.
- Need higher limits for a real use case? Contact us to discuss custom solutions.

---

## Account structure

Every account owns a permanent root folder; all files and folders live somewhere under it:

```text
Account
└── Root folder
    └── Files & subfolders
```

The root folder cannot be deleted, moved or expired. Its UUID is the `rootFolder` field of
the account details endpoint — start there to walk the tree.

---

# Uploading

Uploads do not go to `api.gofile.io`: they are handled by the upload fleet, which routes
each file to the best storage server.

```http
POST https://upload.gofile.io/uploadfile
```

Upload a file. With no parameters at all, a guest account is created on the fly, a new
public folder is generated at its root, and the file lands in it — the response carries
everything needed to keep using both.

> [!NOTE]
> Uploading without a token creates a guest account: the response then includes a
> `guestToken`. Reuse it (and the returned `parentFolder`) in subsequent requests to keep
> uploading into the same account and folder.

> [!NOTE]
> Free accounts are capped at 10,000 stored contents — uploads past the cap fail with
> `error-limits`. Premium limits scale with the plan.

### Parameters

**Content-Type:** `multipart/form-data`

| Parameter | Type | Description |
|---|---|---|
| `file` | `file` | **required** The file to upload. |
| `folderId` | `string` | **optional** UUID of the destination folder. Omit to create a new public folder at the account root. |
| `token` | `string` | **optional** Account token. May also be sent as an `Authorization: Bearer` header instead — without either, a guest account is created. |

## Regional endpoints

The closest region is picked automatically. To pin a region, use its hostname instead (on
the website, the same pinning lives in the profile preferences):

| Endpoint | Region | Endpoint | Region |
|---|---|---|---|
| `upload.gofile.io` | Automatic (closest region) | `upload-eu-par.gofile.io` | Europe (Paris) |
| `upload-na-phx.gofile.io` | North America (Phoenix) | `upload-na-nyc.gofile.io` | North America (New York City) |
| `upload-ap-sgp.gofile.io` | Asia Pacific (Singapore) | `upload-ap-hkg.gofile.io` | Asia Pacific (Hong Kong) |
| `upload-ap-tyo.gofile.io` | Asia Pacific (Tokyo) | `upload-ap-syd.gofile.io` | Asia Pacific (Sydney) |
| `upload-sa-sao.gofile.io` | South America (Sao Paulo) | | |

### Example request & response

**REQUEST**

```bash
curl -X POST https://upload.gofile.io/uploadfile \
  -H "Authorization: Bearer YOUR_API_TOKEN" \
  -F "file=@report.pdf" \
  -F "folderId=9f8e7d6c-5b4a-3928-1716-151413121110"
```

**RESPONSE — TRIMMED**

```json
{
  "status": "ok",
  "data": {
    "id": "d4c5e677-a8b9-4c0d-9e1f-2a3b4c5d6e7f",
    "type": "file",
    "name": "report.pdf",
    "parentFolder": "9f8e7d6c-5b4a-3928-1716-151413121110",
    "parentFolderCode": "x7k2p9Qm",
    "downloadPage": "https://gofile.io/d/x7k2p9Qm",
    "code": "Qp9wBeR7",
    "size": 2481621,
    "md5": "0f8adc1149b1a2c3d4e5760718293a4b",
    "mimetype": "application/pdf",
    "createTime": 1754512800,
    "modTime": 1754512800,
    "servers": ["store-1"]
  }
}
```

# Files & folders

Every file and folder lives under the account's root folder. Mutations take UUIDs only;
the read endpoint also resolves share codes.

---

## `POST /contents/createFolder` — Create a folder

Create a folder inside a parent folder. The new folder inherits access (public, password,
expiry) from its parent; change it afterwards with the update endpoint.

**Content-Type:** `application/json`

| Parameter | Type | Description |
|---|---|---|
| `parentFolderId` | `string` | **required** UUID of the parent folder — the account's root folder UUID for a top-level folder. |
| `folderName` | `string` | **optional** Display name. Omit to auto-generate a unique name. |
| `public` | `boolean` | **optional** Shareable by link. Omit to inherit the parent's setting. Every folder gets an 8-character share code at creation, returned as `code` — the short link is reachable while the folder is public. |

> **Example request & response** — collapsed in the source screenshot.

---

## `GET /contents/{contentId}` — Read content **PREMIUM**

Read a folder — its metadata plus its children — or a single file's metadata. `contentId`
accepts a content UUID or its share code — 8 characters on newly created folders and
files, 6 on legacy public folders. A file returns its own payload, without children.

> [!IMPORTANT]
> Direct API access to listings is Premium-only: other tiers receive `error-notPremium`.

**Query parameters**

| Parameter | Type | Description |
|---|---|---|
| `contentId` (path) | `string` | **required** Folder or file UUID, or its share code (8 characters on new content; 6-character legacy codes keep working). |
| `password` | `string` | **optional** SHA-256 hash of the folder password — only for password-protected folders. |
| `page` | `integer` | **optional** Page number, starting at 1. Combine with `pageSize`. |
| `pageSize` | `integer` | **optional** Items per page. Pagination info is returned next to `data` in a `metadata` object. |
| `sortField` | `string` | **optional** `createTime` (default), `name`, `size`, `downloads` or `mimetype`. |
| `sortDirection` | `integer` | **optional** 1 ascending, -1 descending (default). |
| `contentFilter` | `string` | **optional** Case-insensitive substring filter on child names and tags. |
| `maxDepth` | `integer` | **optional** Nested children depth, 1-16 (default 1). |

> **Example request & response** — collapsed in the source screenshot.

---

## `PUT /contents/{contentId}/update` — Update an attribute

Update one attribute of a file or folder per call.

**Content-Type:** `application/json`

| Parameter | Type | Description |
|---|---|---|
| `contentId` (path) | `string` | **required** Content UUID (share codes are not accepted by mutations). |
| `attribute` | `string` | **required** The attribute to modify — see the table below. |
| `attributeValue` | `mixed` | **required** The new value; the expected format depends on the attribute. For removable attributes, an empty value deletes them. |
| `deleteAfterExpiry` | `boolean` | **optional** Only with `expiry`: Premium folder owners may explicitly opt into permanent recursive deletion. Defaults to `false` when omitted. Guest/standard content is deleted at expiration regardless. |

### Attributes

| Attribute | Applies to | Value format |
|---|---|---|
| `name` | files & folders | New content name (max 255 characters). |
| `description` | folders | Text shown on the download page (markdown supported), max 2,000 characters. Empty removes it. |
| `tags` | files & folders | Comma-separated tags — letters, digits, `-` and `_`, 25 characters each. Empty removes all tags. |
| `public` | folders | `true` / `false`. Making a folder public returns its share code (assigning one first if the folder predates universal share codes). |
| `password` | folders | 4-100 characters; empty removes it. Clients conventionally store the SHA-256 hex of the plaintext, which is what readers then send as the `password` parameter. |
| `expiry` | folders | Expiration date as a Unix timestamp; empty removes it and clears deletion consent. Premium: visitor access expires, content is kept unless `deleteAfterExpiry` is `true`. Guest/standard: permanently deletes the folder and all descendants, without the recycle bin. Membership is checked at cleanup time. Rejected on the root folder (`error-rootFolder`). |
| `modTime` | files & folders | Modification time as a Unix timestamp. |

> **Example request & response** — collapsed in the source screenshot.

---

## `DELETE /contents` — Delete files and/or folders

Delete files and/or folders. Deleting a folder removes everything inside it, recursively.

> [!NOTE]
> If the account has its recycle bin enabled, deletions land there first (recoverable)
> instead of being erased immediately.

> [!WARNING]
> Otherwise deletion is permanent and cannot be undone. Only your own content can be
> deleted (`error-owner` otherwise); the root folder and the recycle bin are protected
> (`error-protectedFolder`).

**Content-Type:** `application/json`

| Parameter | Type | Description |
|---|---|---|
| `contentsId` | `string` | **required** Comma-separated list of content UUIDs to delete. |

> **Example request & response** — collapsed in the source screenshot.

---

## `POST /contents/copy` — Copy content **PREMIUM**

Copy files and/or folders into a destination folder of your account. The copies are
independent new content with their own UUIDs; the originals are untouched.

**Content-Type:** `application/json`

| Parameter | Type | Description |
|---|---|---|
| `contentsId` | `string` | **required** Comma-separated list of content UUIDs to copy. |
| `folderId` | `string` | **required** UUID of the destination folder. |
| `password` | `string` | **optional** SHA-256 hash of the password, when copying password-protected content. |

> **Example request & response** — collapsed in the source screenshot.

---

## `PUT /contents/move` — Move content **PREMIUM**

Move files and/or folders into another folder of your account. All attributes and
permissions are preserved — only the location changes.

> [!NOTE]
> Moving a folder moves its whole tree with it. Both the moved content and the destination
> must belong to your account.

**Content-Type:** `application/json`

| Parameter | Type | Description |
|---|---|---|
| `contentsId` | `string` | **required** Comma-separated list of content UUIDs to move. |
| `folderId` | `string` | **required** UUID of the destination folder. |

> **Example request & response** — collapsed in the source screenshot.

---

## `POST /contents/import` — Import shared content **PREMIUM**

Save content shared with you into your own account: the items are copied into your root
folder. The UUIDs come from the shared folder's listing.

> [!NOTE]
> Password-protected content requires its `password`. When importing a folder, children you
> are not allowed to read may be skipped instead of failing the whole import.

**Content-Type:** `application/json`

| Parameter | Type | Description |
|---|---|---|
| `contentsId` | `string` | **required** Comma-separated list of content UUIDs to import. |
| `password` | `string` | **optional** SHA-256 hash of the password protecting the source content. |

> **Example request & response** — collapsed in the source screenshot.

---

## `GET /contents/search` — Search a folder **PREMIUM**

Search a folder recursively by name or tags. Matches are case-insensitive substrings
(`doc` matches `document.pdf`). The response is an object keyed by content UUID.

**Query parameters**

| Parameter | Type | Description |
|---|---|---|
| `contentId` | `string` | **required** UUID or share code of the folder to search in. |
| `searchedString` | `string` | **required** Text to match against content names and tags. |
| `password` | `string` | **optional** SHA-256 hash of the folder password, when protected. |
| `createTimeFrom` | `integer` | **optional** Only content created at or after this Unix timestamp. |
| `createTimeTo` | `integer` | **optional** Only content created at or before this Unix timestamp. |

> **Example request & response** — collapsed in the source screenshot.

# Direct links

Direct links download content straight from the storage servers, bypassing the download
page — for files the raw file, for folders a ZIP archive generated on the fly. A Premium
feature.

---

## `POST /contents/{contentId}/directlinks` — Create a direct link **PREMIUM**

Create a direct link for a file or folder. Access can be restricted with an expiry, an IP
allowlist, domain rules, or HTTP basic auth — combined freely.

> [!NOTE]
> A content can carry up to 100 direct links, each with its own restrictions.

**Content-Type:** `application/json`

| Parameter | Type | Description |
|---|---|---|
| `contentId` (path) | `string` | **required** Content UUID (file or folder). |
| `expireTime` | `integer` | **optional** Expiry as a Unix timestamp. Omit for a link that never expires. |
| `sourceIpsAllowed` | `array` | **optional** IPv4 addresses allowed to use the link, e.g. `["203.0.113.10", "198.51.100.2"]`. Omit to allow any IP. |
| `domainsAllowed` | `array` | **optional** Only these referring domains may use the link, e.g. `["example.com"]`. Omit to allow any origin. |
| `domainsBlocked` | `array` | **optional** Referring domains that are explicitly blocked. |
| `auth` | `array` | **optional** `"user:password"` pairs, e.g. `["jane:s3cret"]` — the link then requires HTTP basic authentication. |

> **Example request & response** — collapsed in the source screenshot.

---

## `PUT /contents/{contentId}/directlinks/{directLinkId}` — Update a direct link **PREMIUM**

Update the restrictions of an existing direct link.

> [!NOTE]
> PATCH semantics: a field you omit keeps its current value. To remove a restriction, send
> an empty array `[]` — or the never-expires sentinel `4102444800` for `expireTime`.

**Content-Type:** `application/json`

| Parameter | Type | Description |
|---|---|---|
| `contentId` (path) | `string` | **required** Content UUID the link belongs to. |
| `directLinkId` (path) | `string` | **required** UUID of the direct link, returned at creation. |
| `expireTime` | `integer` | **optional** New expiry as a Unix timestamp; `4102444800` means "never". |
| `sourceIpsAllowed` | `array` | **optional** Replacement IPv4 allowlist. |
| `domainsAllowed` | `array` | **optional** Replacement list of allowed referring domains. |
| `domainsBlocked` | `array` | **optional** Replacement list of blocked referring domains. |
| `auth` | `array` | **optional** Replacement `"user:password"` pairs. |

> **Example request & response** — collapsed in the source screenshot.

---

## `DELETE /contents/{contentId}/directlinks/{directLinkId}` — Delete a direct link **PREMIUM**

Permanently remove a direct link. Only the link is deleted — the content itself and its
other direct links are unaffected.

**No body**

| Parameter | Type | Description |
|---|---|---|
| `contentId` (path) | `string` | **required** Content UUID the link belongs to. |
| `directLinkId` (path) | `string` | **required** UUID of the direct link to delete. |

> **Example request & response** — collapsed in the source screenshot.

---

# Accounts

One account is enough for most integrations: create it once, store its token, and reuse it
for every call.

---

## `POST /accounts` — Create an account

Create an account — no token needed, this is the entry point. With an empty body a guest
account is created and its token returned immediately. With an `email`, a standard account
is created and a sign-in link (carrying the token) is sent to that address.

> [!NOTE]
> Create one account and reuse its token — do not mint an account per upload. (Uploading
> without a token also auto-creates a guest account; see [Uploading](#uploading).)

**Content-Type:** `application/json`

| Parameter | Type | Description |
|---|---|---|
| `email` | `string` | **optional** Email address for a standard, recoverable account. Omit for an anonymous guest account. |

> **Example request & response** — collapsed in the source screenshot.

---

## `GET /accounts/getid` — Resolve the current token

Resolve the account behind the current token: its id, email and tier. Useful to check
which account a token belongs to.

> **Example request & response** — collapsed in the source screenshot.

---

## `GET /accounts/{accountId}` — Account details

Full account details: tier, root folder, plan limits and usage statistics. The requested
id must belong to the token's account (`error-accountId` otherwise).

**Path parameter**

| Parameter | Type | Description |
|---|---|---|
| `accountId` (path) | `string` | **required** Account UUID, as returned by `/accounts/getid`. |

> **Example request & response** — collapsed in the source screenshot.

---

## `POST /accounts/{accountId}/resettoken` — Reset the token

Invalidate the current token and generate a new one. A sign-in link carrying the new token
is emailed to the account's address.

> [!WARNING]
> The old token stops working immediately — every app and device using it must be
> updated. Never reset a guest account's token: its synthetic address reaches no inbox, so
> the new token is lost and the account becomes unrecoverable.

**Path parameter**

| Parameter | Type | Description |
|---|---|---|
| `accountId` (path) | `string` | **required** Account UUID, as returned by `/accounts/getid`. |

> **Example request & response** — collapsed in the source screenshot.

---

# Need help with integration?

Something unclear, missing, or not working as documented? Send us a message — we read
everything.

---

Home · Terms of Service · Privacy Policy · Abuse Policy · Contact

WOJTEK SAS © 2026 · Made with ❤ by Gofile Team
