"""Thin client for the Gofile REST API (https://api.gofile.io)."""

from __future__ import annotations

import hashlib
import http.client
import json
import mimetypes
import string
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any

from .i18n import t

API_BASE = "https://api.gofile.io"
UPLOAD_HOST = "upload.gofile.io"


class GofileError(Exception):
    """Raised when the Gofile API returns an error or the request fails."""

    def __init__(
        self,
        status: str,
        message: str | None = None,
        http: int | None = None,
    ) -> None:
        self.status = status
        self.message = message or status
        self.http = http
        # The API often has no message, or repeats the status as the message.
        # Printing both yields "error-notPremium: error-notPremium".
        detail = status if not message or message == status else f"{status}: {message}"
        super().__init__(detail)
        self._retry_after: float | None = None

    @property
    def retry_after(self) -> float | None:
        """Seconds to wait before retrying, if the API signalled it.

        `error-rateLimit` answers 429 with a `Retry-After` header; nothing else
        carries a retry hint.
        """
        return self._retry_after


def password_hash(value: str) -> str:
    """Return the SHA-256 hex the API expects for folder passwords.

    The docs: clients conventionally store the SHA-256 hex of the plaintext,
    and send that hash as the `password` parameter. A 64-character hex string
    is treated as an already-hashed value so values read back from the API, or
    hashed by another tool, are not hashed twice. Hex is case-insensitive, so
    an uppercase digest passes through unchanged too.
    """
    if len(value) == 64 and all(c in string.hexdigits for c in value):
        return value
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _read_payload(resp) -> dict[str, Any]:
    raw = resp.read()
    http = getattr(resp, "status", None)
    try:
        payload = json.loads(raw.decode("utf-8", errors="replace"))
    except json.JSONDecodeError as exc:
        raise GofileError(
            "error-parse",
            raw.decode("utf-8", errors="replace"),
            http,
        ) from exc
    if not isinstance(payload, dict):
        raise GofileError("error-parse", t("client.not_json_object"), http)
    status = payload.get("status")
    if status != "ok":
        raise GofileError(status or "error", payload.get("message"), http)
    return payload


def _parse_response(resp) -> tuple[Any, Any]:
    payload = _read_payload(resp)
    return payload.get("data"), payload.get("metadata")


def _retry_after_seconds(exc: urllib.error.HTTPError) -> float | None:
    """Read a numeric `Retry-After` header; HTTP-date values are ignored.

    A wrong date interpretation would be worse than no hint, so only a plain
    number of seconds is honoured.
    """
    try:
        raw = exc.headers.get("Retry-After") if exc.headers else None
    except AttributeError, TypeError:
        return None
    if not raw:
        return None
    try:
        value = float(raw.strip())
    except ValueError:
        return None
    return value if value >= 0 else None


def _from_transport(
    exc: urllib.error.HTTPError
    | urllib.error.URLError
    | OSError
    | http.client.HTTPException,
) -> GofileError:
    """Map a low-level failure to GofileError.

    HTTPError is a URLError subclass; OSError covers DNS and socket errors
    (TimeoutError included), which urlopen does not wrap in URLError.
    """
    if isinstance(exc, urllib.error.HTTPError):
        retry_after = _retry_after_seconds(exc)
        try:
            err_payload = json.loads(exc.read().decode("utf-8", errors="replace"))
        except ValueError:
            err_payload = None
        if not isinstance(err_payload, dict):
            # Non-JSON body (proxy page, truncated response): still keep the
            # retry hint, which is what a 429 with HTML needs.
            err = GofileError("error-http", str(exc), exc.code)
        else:
            err = GofileError(
                err_payload.get("status") or "error-http",
                err_payload.get("message"),
                exc.code,
            )
        err._retry_after = retry_after
        return err
    if isinstance(exc, urllib.error.URLError):
        return GofileError("error-network", str(exc.reason))
    if isinstance(exc, TimeoutError):
        return GofileError("error-timeout", str(exc) or t("client.timed_out"))
    return GofileError("error-network", str(exc))


def _request(
    method: str,
    path: str,
    *,
    token: str | None = None,
    params: dict[str, Any] | None = None,
    json_body: Any = None,
    timeout: float = 30.0,
) -> tuple[Any, Any]:
    url = API_BASE + path
    if params:
        url = (
            url
            + "?"
            + urllib.parse.urlencode(
                {k: v for k, v in params.items() if v is not None}, doseq=True
            )
        )
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None
    if json_body is not None:
        data = json.dumps(json_body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return _parse_response(resp)
    except urllib.error.HTTPError as exc:
        raise _from_transport(exc) from exc
    except (
        urllib.error.URLError,
        TimeoutError,
        OSError,
        http.client.HTTPException,
    ) as exc:
        raise _from_transport(exc) from exc


# ---------------- accounts ----------------


def create_account(
    email: str | None = None, *, token: str | None = None, timeout: float = 30.0
) -> Any:
    body: dict[str, Any] = {}
    if email:
        body["email"] = email
    data, _ = _request(
        "POST", "/accounts", token=token, json_body=body, timeout=timeout
    )
    return data


def get_account_id(*, token: str | None = None, timeout: float = 30.0) -> Any:
    data, _ = _request("GET", "/accounts/getid", token=token, timeout=timeout)
    return data


def get_account(
    account_id: str, *, token: str | None = None, timeout: float = 30.0
) -> Any:
    data, _ = _request("GET", f"/accounts/{account_id}", token=token, timeout=timeout)
    return data


def reset_token(
    account_id: str, *, token: str | None = None, timeout: float = 30.0
) -> Any:
    data, _ = _request(
        "POST", f"/accounts/{account_id}/resettoken", token=token, timeout=timeout
    )
    return data


# ---------------- contents ----------------


def create_folder(
    parent_folder_id: str,
    folder_name: str | None = None,
    public: bool | None = None,
    *,
    token: str | None = None,
    timeout: float = 30.0,
) -> Any:
    body: dict[str, Any] = {"parentFolderId": parent_folder_id}
    if folder_name is not None:
        body["folderName"] = folder_name
    if public is not None:
        body["public"] = public
    data, _ = _request(
        "POST", "/contents/createFolder", token=token, json_body=body, timeout=timeout
    )
    return data


def get_content(
    content_id: str,
    *,
    token: str | None = None,
    password: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
    sort_field: str | None = None,
    sort_direction: int | None = None,
    content_filter: str | None = None,
    maxdepth: int | None = None,
    timeout: float = 30.0,
) -> tuple[Any, Any]:
    params = {
        "password": password_hash(password) if password else None,
        "page": page,
        "pageSize": page_size,
        "sortField": sort_field,
        "sortDirection": sort_direction,
        "contentFilter": content_filter,
        "maxdepth": maxdepth,
    }
    return _request(
        "GET", f"/contents/{content_id}", token=token, params=params, timeout=timeout
    )


def update_content(
    content_id: str,
    attribute: str,
    attribute_value: Any,
    *,
    delete_after_expiry: bool | None = None,
    token: str | None = None,
    timeout: float = 30.0,
) -> Any:
    # The update endpoint is one attribute per call, so the password has to be
    # hashed here rather than in a dedicated parameter. An empty string is the
    # documented removal sentinel, not a password, so it goes through untouched.
    if attribute == "password" and attribute_value:
        attribute_value = password_hash(attribute_value)
    body: dict[str, Any] = {"attribute": attribute, "attributeValue": attribute_value}
    if delete_after_expiry is not None:
        body["deleteAfterExpiry"] = delete_after_expiry
    data, _ = _request(
        "PUT",
        f"/contents/{content_id}/update",
        token=token,
        json_body=body,
        timeout=timeout,
    )
    return data


def delete_contents(
    contents_ids: list[str],
    *,
    token: str | None = None,
    timeout: float = 30.0,
) -> Any:
    body = {"contentsId": ",".join(contents_ids)}
    data, _ = _request(
        "DELETE", "/contents", token=token, json_body=body, timeout=timeout
    )
    return data


def copy_contents(
    contents_ids: list[str],
    folder_id: str,
    *,
    password: str | None = None,
    token: str | None = None,
    timeout: float = 30.0,
) -> Any:
    body: dict[str, Any] = {"contentsId": ",".join(contents_ids), "folderId": folder_id}
    if password:
        body["password"] = password_hash(password)
    data, _ = _request(
        "POST", "/contents/copy", token=token, json_body=body, timeout=timeout
    )
    return data


def move_contents(
    contents_ids: list[str],
    folder_id: str,
    *,
    token: str | None = None,
    timeout: float = 30.0,
) -> Any:
    body = {"contentsId": ",".join(contents_ids), "folderId": folder_id}
    data, _ = _request(
        "PUT", "/contents/move", token=token, json_body=body, timeout=timeout
    )
    return data


def import_contents(
    contents_ids: list[str],
    *,
    password: str | None = None,
    token: str | None = None,
    timeout: float = 30.0,
) -> Any:
    body: dict[str, Any] = {"contentsId": ",".join(contents_ids)}
    if password:
        body["password"] = password_hash(password)
    data, _ = _request(
        "POST", "/contents/import", token=token, json_body=body, timeout=timeout
    )
    return data


def search_contents(
    content_id: str,
    searched_string: str,
    *,
    password: str | None = None,
    create_time_from: int | None = None,
    create_time_to: int | None = None,
    token: str | None = None,
    timeout: float = 30.0,
) -> Any:
    params: dict[str, Any] = {
        "contentId": content_id,
        "searchedString": searched_string,
    }
    if password:
        params["password"] = password_hash(password)
    if create_time_from is not None:
        params["createTimeFrom"] = create_time_from
    if create_time_to is not None:
        params["createTimeTo"] = create_time_to
    data, _ = _request(
        "GET", "/contents/search", token=token, params=params, timeout=timeout
    )
    return data


# ---------------- direct links ----------------


def create_direct_link(
    content_id: str,
    *,
    expire_time: int | None = None,
    source_ips_allowed: list[str] | None = None,
    domains_allowed: list[str] | None = None,
    domains_blocked: list[str] | None = None,
    auth: list[str] | None = None,
    token: str | None = None,
    timeout: float = 30.0,
) -> Any:
    body: dict[str, Any] = {}
    if expire_time is not None:
        body["expireTime"] = expire_time
    if source_ips_allowed:
        body["sourceIpsAllowed"] = source_ips_allowed
    if domains_allowed:
        body["domainsAllowed"] = domains_allowed
    if domains_blocked:
        body["domainsBlocked"] = domains_blocked
    if auth:
        body["auth"] = auth
    data, _ = _request(
        "POST",
        f"/contents/{content_id}/directlinks",
        token=token,
        json_body=body,
        timeout=timeout,
    )
    return data


def update_direct_link(
    content_id: str,
    direct_link_id: str,
    *,
    expire_time: int | None = None,
    source_ips_allowed: list[str] | None = None,
    domains_allowed: list[str] | None = None,
    domains_blocked: list[str] | None = None,
    auth: list[str] | None = None,
    token: str | None = None,
    timeout: float = 30.0,
) -> Any:
    body: dict[str, Any] = {}
    if expire_time is not None:
        body["expireTime"] = expire_time
    if source_ips_allowed is not None:
        body["sourceIpsAllowed"] = source_ips_allowed
    if domains_allowed is not None:
        body["domainsAllowed"] = domains_allowed
    if domains_blocked is not None:
        body["domainsBlocked"] = domains_blocked
    if auth is not None:
        body["auth"] = auth
    data, _ = _request(
        "PUT",
        f"/contents/{content_id}/directlinks/{direct_link_id}",
        token=token,
        json_body=body,
        timeout=timeout,
    )
    return data


def delete_direct_link(
    content_id: str,
    direct_link_id: str,
    *,
    token: str | None = None,
    timeout: float = 30.0,
) -> Any:
    data, _ = _request(
        "DELETE",
        f"/contents/{content_id}/directlinks/{direct_link_id}",
        token=token,
        timeout=timeout,
    )
    return data


# ---------------- upload ----------------

# Region id → hostname. The id is looked up, never concatenated into a URL,
# so a crafted value cannot redirect the token to another host.
UPLOAD_REGIONS: dict[str, str] = {
    "eu-par": "upload-eu-par.gofile.io",
    "na-phx": "upload-na-phx.gofile.io",
    "na-nyc": "upload-na-nyc.gofile.io",
    "ap-sgp": "upload-ap-sgp.gofile.io",
    "ap-hkg": "upload-ap-hkg.gofile.io",
    "ap-tyo": "upload-ap-tyo.gofile.io",
    "ap-syd": "upload-ap-syd.gofile.io",
    "sa-sao": "upload-sa-sao.gofile.io",
}


def upload_host(region: str | None = None) -> str:
    """Map a region id to an upload hostname. None and 'auto' use the global host."""
    if region is None or region.lower() == "auto":
        return UPLOAD_HOST
    host = UPLOAD_REGIONS.get(region.lower())
    if host is None:
        known = ", ".join(["auto", *UPLOAD_REGIONS])
        raise GofileError(
            "error-region",
            t("client.unknown_region", region=repr(region), known=known),
        )
    return host


def _multipart_text(value: str) -> str:
    """Drop CR/LF so a field cannot break out of its multipart part."""
    return value.replace("\r", "").replace("\n", "")


def _escape_header_value(value: str) -> str:
    """Make a value safe to embed in a quoted multipart header.

    Strips CR/LF (header injection) and escapes embedded quotes/backslashes.
    Non-ASCII is passed through unchanged; the bytes are encoded as UTF-8 by
    the caller, matching how urllib encodes the request body.
    """
    cleaned = _multipart_text(value)
    return cleaned.replace("\\", "\\\\").replace('"', '\\"')


def _multipart_head(
    *,
    boundary: str,
    filename: str,
    content_type: str,
    folder_id: str | None,
) -> bytes:
    """Everything before the file bytes: folderId part and the file header."""
    parts: list[bytes] = []
    if folder_id:
        # folderId is body text, not a quoted header parameter: escaping
        # quotes here would corrupt the id. CR/LF stripping is enough.
        field = _multipart_text(folder_id)
        parts.append(
            (
                f"--{boundary}\r\n"
                'Content-Disposition: form-data; name="folderId"\r\n\r\n'
                f"{field}\r\n"
            ).encode()
        )
    header = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; '
        f'filename="{_escape_header_value(filename)}"\r\n'
        f"Content-Type: {_multipart_text(content_type)}\r\n\r\n"
    )
    parts.append(header.encode())
    return b"".join(parts)


_UPLOAD_CHUNK = 64 * 1024


def _multipart_body(
    *,
    boundary: str,
    filename: str,
    content: bytes,
    content_type: str,
    folder_id: str | None,
) -> bytes:
    """Assemble the full body in memory (used by tests and small payloads)."""
    tail = b"\r\n" + f"--{boundary}--\r\n".encode()
    return (
        _multipart_head(
            boundary=boundary,
            filename=filename,
            content_type=content_type,
            folder_id=folder_id,
        )
        + content
        + tail
    )


def _multipart_stream(
    fileobj, *, boundary: str, filename: str, content_type: str, folder_id: str | None
):
    """Yield the multipart body in chunks; the file is never fully in memory.

    http.client.send() accepts any iterable of bytes-like objects, so a
    generator works as the request body. Content-Length is set explicitly
    by the caller from the file size, so no chunked encoding is needed.
    """
    yield _multipart_head(
        boundary=boundary,
        filename=filename,
        content_type=content_type,
        folder_id=folder_id,
    )
    while chunk := fileobj.read(_UPLOAD_CHUNK):
        yield chunk
    yield b"\r\n" + f"--{boundary}--\r\n".encode()


def _with_guest_token(payload: dict[str, Any], data: Any) -> Any:
    """Keep a top-level guestToken on the data object the CLI already reads."""
    if not isinstance(data, dict) or data.get("guestToken"):
        return data
    guest = payload.get("guestToken")
    if isinstance(guest, str) and guest:
        return {**data, "guestToken": guest}
    return data


def upload_file(
    path: str | Path,
    *,
    token: str | None = None,
    folder_id: str | None = None,
    region: str | None = None,
    timeout: float = 120.0,
) -> Any:
    path = Path(path)
    if not path.is_file():
        raise GofileError("error-file", t("client.not_a_file", path=path))
    # Reject a bad region before opening the file.
    host = upload_host(region)
    boundary = "----gofile" + uuid.uuid4().hex
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    size = path.stat().st_size
    head = _multipart_head(
        boundary=boundary,
        filename=path.name,
        content_type=mime,
        folder_id=folder_id,
    )
    tail = b"\r\n" + f"--{boundary}--\r\n".encode()
    # Content-Length from the stat size keeps the request off chunked
    # transfer encoding; the generator below streams the file in chunks.
    content_length = len(head) + size + len(tail)

    url = f"https://{host}/uploadfile"
    fileobj = path.open("rb")
    body = _multipart_stream(
        fileobj,
        boundary=boundary,
        filename=path.name,
        content_type=mime,
        folder_id=folder_id,
    )
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
    req.add_header("Accept", "application/json")
    req.add_header("Content-Length", str(content_length))
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = _read_payload(resp)
    except urllib.error.HTTPError as exc:
        raise _from_transport(exc) from exc
    except (
        urllib.error.URLError,
        TimeoutError,
        OSError,
        http.client.HTTPException,
    ) as exc:
        raise _from_transport(exc) from exc
    finally:
        fileobj.close()
    return _with_guest_token(payload, payload.get("data"))
