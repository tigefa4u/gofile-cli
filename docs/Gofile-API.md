# Gofile

- Guest 2684665003
- Guest account
- Add account
- Home
- File Manager
- Premium
- `{}` API
- FAQ
- Contact

# API

Integrate Gofile's stora[incomplete]

## Getting started

### Uploading

### Files & folde[incomplete]

## Getting started

### Authentication

Every API request is authenticated with an[incomplete] send it:

| Where | How |
|---|---|
| Authorization | `Authorization: token` |
| Query parameter | `?token=YOUR_API` |

```json
"token": "YOUR
```

Your API token Guest 2684665003:

```text
dV4oszeTCIO0DFyPLfbaMfv6ubstXDe1
```

This is a guest account: its token[incomplete]

The token authenticates as the acco[incomplete]

in public client-side code or commit.[incomplete]

Endpoints badged PREMIUM requ[incomplete]

and deleting content works with a[incomplete]

[@gofile_io](https://gofile.io)

## Requests & responses

All endpoints live under `https://api.gofi[incomplete]`

enabled, so browser-based integrations w[incomplete]

Every response is wrapped in the same en[incomplete]

### SUCCESS

```json
{
}
"status": "ok",
"data": {}
```

Always branch on the `status` field[incomplete]

error status.

### Common error statuses

| Status | HTTP |
|---|---:|
| `error-token` | 401 |
| `error-accountId` | 403 |
| `error-notPremium` | 401 |
| `ror-rateLimit` | 429 |
| `error-limits` | 403 |
| `error-notFound` | 404 |
| `error-owner / error` | 401 |
| `notOwner` |  |
| `error-field` | 400 |

## Conventions

All timestamps are Unix seconds (e.g.[incomplete]

Content ids are UUIDs. Folders and file[incomplete]

legacy public folders, both accepted in[incomplete]

UUID. A code grants no extra access:[incomplete]

Folder listings paginate with `page` / `p[incomplete]`

On accounts with the recycle bin enab[incomplete]

reference while the feature is in beta.

## Rate limits

Rate limits are enforced per endpoint, both[incomplete]

`rateLimit`-back off and retry.

For security reasons, the exact values a[incomplete]

Repeatedly exceeding rate limits ma[incomplete]

Need higher limits for a real use case? Com[incomplete]

## Account structure

Every account owns a permanent root folc[incomplete]

```text
Account
â””â”€â”€ Root folder
    â””â”€â”€ Files
```

The root folder cannot be deleted, moved[incomplete]

there to walk the tree.

# Uploading

Uploads do not go to `api.gofile.io`: they ar[incomplete]

```http
POST https://upload.gofile.io/up[incomplete]
```

Upload a file. With no parameters at all, a[incomplete]

the file lands in itâ€”the response carries e[incomplete]

Uploading without a token creates a[incomplete]

returned `parentFolder`) in subsequ[incomplete]

Free accounts are capped at 10,000[incomplete]

scale with the plan.

### Parameters

**Content-Type:** `multipart/form-data`

| Parameter | Type | Description |
|---|---|---|
| `file` | `file` | required The fil[incomplete] |
| `folderId` | `string` | optional UUID |
| `token` | `string` | optional Accou[incomplete] |

either,[incomplete]

## Regional endpoints

The closest region is picked automatically.[incomplete] the profile preferences):

| Endpoint | Region |
|---|---|
| `upload.gofile.io` | Automatic (closest region |
| `upload-na-phx.gofile.io` | North America ( |
| `upload-ap-sgp.gofile.io` | Asia Pacific (Sing |
| `upload-ap-tyo.gofile.10` | Asia Pacific (Tok |

# Content

```http
GET https://api.gofile.io/conter[incomplete]
```

Search a folder recursively by name or tag[incomplete]

response is an object keyed by content UL[incomplete]

### Parameters

**Query parameters**

| Parameter | Type |
|---|---|
| `contentId` | `string` |
| `searchedString` |  |
| `password` | `string` |
| `createTimeFrom` | `integer` |
| `reateTimeTo` |  |

> Example request & response

## Direct links

Direct links download content straight from th[incomplete]

archive generated on the fly. A Premium featu[incomplete]

```http
POST https://api.gofile.io/conte[incomplete]
```

Create a direct link for a file or folder. Acce[incomplete]

combined freely.

A content can carry up to 100 direct[incomplete]

### Parameters

**Content-Type:** `application/json`

| Parameter | Type | Required/optional |
|---|---|---|
| `contentId` | `string` | required |
| `expireTime` | `integer` | optional |
| `sourceIpsAllowed` | `array` | optional |
| `domainsAllowed` | `array` | optional |
| `domainsBlocked` | `array` | optional |
| `auth` | `array` | optional |

`PATH`

> Example request & response

```http
PUT https://api.gofile.io/conter[incomplete]
```

Update the restrictions of an existing direc[incomplete]

PATCH semantics: a field you omit[incomplete]

never-expires sentinel `4102444800`

### Parameters

**Content-Type:** `application/json`

| Parameter | Type | Required/optional |
|---|---|---|
| `contentId` | `string` |  |
| `directLinkId` | `string` |  |
| `expireTime` | `integer` | op[incomplete] |
| `sourceIpsAllowed` | `array` | op[incomplete] |
| `domainsAllowed` | `array` | op[incomplete] |
| `domainsBlocked` | `array` | op[incomplete] |
| `auth` | `array` | op[incomplete] |

`PATH`

> Example request & response

```http
DELETE https://api.gofile.io/con[incomplete]
```

Permanently remove a direct link. Only ther[incomplete]

### Parameters

No body

| Parameter | Type | Required/optional |
|---|---|---|
| `contentId` | `string` |  |
| `directLinkId` | `string` |  |

`PATH`

> Example request & response

# Accounts

One account is enough for most integrations:

```http
POST https://api.gofile.io/accou[incomplete]
```

Create an account no token needed, thi[incomplete]

returned immediately. With an email, a st[incomplete]

address.

Create one account and reuse its tol[incomplete]

creates a guest account; see Upload[incomplete]

### Parameters

**Content-Type:** `application/json`

| Parameter | Type | Description |
|---|---|---|
| `email` | `string` | optional Email[incomplete] |

> Example request & response

```http
GET https://api.gofile.io/accour[incomplete]
```

Resolve the account behind the current tol[incomplete]

> Example request & response

```http
GET https://api.gofile.io/accour[incomplete]
```

Full account details: tier, root folder, plan li[incomplete]

(`error-accountId` otherwise).

### Parameters

**Path parameter**

| Parameter | Type | Required/optional |
|---|---|---|
| `accountId` | `string` | require[incomplete] |

`PATH`

> Example request & response

```http
POST https://api.gofile.io/accou[incomplete]
```

Invalidate the current token and generate[incomplete]

The old token stops working immed[incomplete]

account's token: its synthetic addres[incomplete]

unrecoverable.

### Parameters

**Path parameter**

| Parameter | Type | Required/optional |
|---|---|---|
| `accountId` | `string` | require[incomplete] |

> Example request & response

---

Something[incomplete]

Home Term
