# ServiceNow MCP Server — From-Scratch Setup Guide

Produces a working Claude Desktop ↔ ServiceNow integration using OAuth 2.0
client credentials. Five generic Table API tools are exposed:
`snow_query_table`, `snow_get_record`, `snow_create_record`,
`snow_update_record`, `snow_delete_record`.

---

## Prerequisites

- Python via [uv](https://docs.astral.sh/uv/getting-started/installation/) — install with:
  ```powershell
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  ```
- Claude Desktop installed
- Admin access to a ServiceNow instance

---

## Step 1 — Create project files

Create a directory (e.g. `C:\Projects\servicenow-mcp`) and create the following files inside it.

### `servicenow_mcp.py`

```python
"""ServiceNow MCP server.

Exposes generic Table API CRUD tools authenticated via OAuth 2.0 client credentials.
Run with stdio transport for use from Claude Desktop or MCP Inspector.
"""

from __future__ import annotations

import asyncio
import os
import time
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

import httpx
from mcp.server.fastmcp import FastMCP


def _require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(
            f"Missing required environment variable: {name}. "
            f"Set SNOW_INSTANCE_URL, SNOW_CLIENT_ID, and SNOW_CLIENT_SECRET "
            f"before starting the server."
        )
    return value


INSTANCE_URL = _require_env("SNOW_INSTANCE_URL").rstrip("/")
CLIENT_ID = _require_env("SNOW_CLIENT_ID")
CLIENT_SECRET = _require_env("SNOW_CLIENT_SECRET")
DEFAULT_LIMIT = int(os.environ.get("SNOW_DEFAULT_LIMIT", "10"))

TOKEN_URL = f"{INSTANCE_URL}/oauth_token.do"
TABLE_API = f"{INSTANCE_URL}/api/now/table"
REQUEST_TIMEOUT = 30.0


class ServiceNowError(RuntimeError):
    """Raised when ServiceNow returns an error response or a transport failure."""


class _TokenCache:
    """OAuth 2.0 client-credentials token cache with automatic refresh."""

    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client
        self._access_token: str | None = None
        self._expires_at: float = 0.0
        self._lock = asyncio.Lock()

    async def get(self, force_refresh: bool = False) -> str:
        async with self._lock:
            if (
                not force_refresh
                and self._access_token
                and time.monotonic() < self._expires_at
            ):
                return self._access_token

            response = await self._client.post(
                TOKEN_URL,
                data={
                    "grant_type": "client_credentials",
                    "client_id": CLIENT_ID,
                    "client_secret": CLIENT_SECRET,
                },
                headers={"Accept": "application/json"},
                timeout=REQUEST_TIMEOUT,
            )
            if response.status_code != 200:
                raise ServiceNowError(
                    f"OAuth token request failed ({response.status_code}): "
                    f"{response.text}. Check SNOW_CLIENT_ID and SNOW_CLIENT_SECRET."
                )

            payload = response.json()
            token = payload.get("access_token")
            if not token:
                raise ServiceNowError(
                    f"OAuth response missing access_token: {payload!r}"
                )

            self._access_token = token
            expires_in = int(payload.get("expires_in", 1800))
            self._expires_at = time.monotonic() + max(expires_in - 60, 60)
            return token


class _ServiceNowClient:
    """Thin wrapper around httpx that injects Bearer auth and handles 401 retry."""

    def __init__(self, client: httpx.AsyncClient, tokens: _TokenCache) -> None:
        self._client = client
        self._tokens = tokens

    async def request(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        json: Any | None = None,
    ) -> httpx.Response:
        for attempt in (0, 1):
            token = await self._tokens.get(force_refresh=attempt == 1)
            response = await self._client.request(
                method,
                url,
                params=params,
                json=json,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                },
                timeout=REQUEST_TIMEOUT,
            )
            if response.status_code == 401 and attempt == 0:
                continue
            return response
        return response  # type: ignore[unreachable]


def _check_response(response: httpx.Response) -> None:
    if response.status_code < 400:
        return
    try:
        payload = response.json()
    except ValueError:
        payload = None
    if isinstance(payload, dict) and isinstance(payload.get("error"), dict):
        err = payload["error"]
        message = err.get("message", "Unknown error")
        detail = err.get("detail", "")
        raise ServiceNowError(
            f"ServiceNow {response.status_code}: {message}"
            + (f" — {detail}" if detail else "")
        )
    raise ServiceNowError(
        f"ServiceNow {response.status_code}: {response.text[:500]}"
    )


_snow: _ServiceNowClient | None = None


def _client() -> _ServiceNowClient:
    if _snow is None:
        raise ServiceNowError("ServiceNow client is not initialized.")
    return _snow


@asynccontextmanager
async def _lifespan(_: FastMCP) -> AsyncIterator[None]:
    global _snow
    async with httpx.AsyncClient() as http:
        _snow = _ServiceNowClient(http, _TokenCache(http))
        try:
            yield
        finally:
            _snow = None


mcp = FastMCP(
    "servicenow",
    instructions="ServiceNow Table API connector (generic CRUD over OAuth 2.0).",
    lifespan=_lifespan,
)


@mcp.tool()
async def snow_query_table(
    table: str,
    query: str | None = None,
    fields: list[str] | None = None,
    limit: int | None = None,
    offset: int = 0,
    display_value: str = "false",
) -> dict[str, Any]:
    """Query records from any ServiceNow table.

    Args:
        table: Table name, e.g. "incident", "sys_user", "change_request".
        query: Encoded query string (sysparm_query), e.g. "active=true^priority=1".
        fields: List of field names to return. Defaults to all fields.
        limit: Maximum number of records to return. Defaults to SNOW_DEFAULT_LIMIT.
        offset: Number of records to skip (for pagination).
        display_value: "true" returns display values, "false" returns raw values,
            "all" returns both.

    Returns:
        Dict with "records" (list of records) and optional "total" count.
    """
    params: dict[str, Any] = {
        "sysparm_limit": limit if limit is not None else DEFAULT_LIMIT,
        "sysparm_offset": offset,
        "sysparm_display_value": display_value,
    }
    if query:
        params["sysparm_query"] = query
    if fields:
        params["sysparm_fields"] = ",".join(fields)

    response = await _client().request("GET", f"{TABLE_API}/{table}", params=params)
    _check_response(response)

    body = response.json()
    result: dict[str, Any] = {"records": body.get("result", [])}
    total = response.headers.get("X-Total-Count")
    if total is not None:
        result["total"] = int(total)
    return result


@mcp.tool()
async def snow_get_record(
    table: str,
    sys_id: str,
    fields: list[str] | None = None,
) -> dict[str, Any]:
    """Fetch a single record by sys_id.

    Args:
        table: Table name, e.g. "incident".
        sys_id: 32-character sys_id of the record.
        fields: List of field names to return. Defaults to all fields.

    Returns:
        Dict with "record" or {"error": "Record not found"} on 404.
    """
    params: dict[str, Any] = {}
    if fields:
        params["sysparm_fields"] = ",".join(fields)

    response = await _client().request(
        "GET", f"{TABLE_API}/{table}/{sys_id}", params=params or None
    )
    if response.status_code == 404:
        return {"error": "Record not found", "table": table, "sys_id": sys_id}
    _check_response(response)
    return {"record": response.json().get("result")}


@mcp.tool()
async def snow_create_record(table: str, data: dict[str, Any]) -> dict[str, Any]:
    """Create a new record in any ServiceNow table.

    Args:
        table: Table name, e.g. "incident".
        data: Field name to value mapping for the new record, e.g.
            {"short_description": "Printer broken", "urgency": "2"}.

    Returns:
        Dict with "record" containing the created record (including sys_id).
    """
    response = await _client().request("POST", f"{TABLE_API}/{table}", json=data)
    _check_response(response)
    return {"record": response.json().get("result")}


@mcp.tool()
async def snow_update_record(
    table: str,
    sys_id: str,
    data: dict[str, Any],
) -> dict[str, Any]:
    """Partially update an existing record (PATCH).

    Args:
        table: Table name, e.g. "incident".
        sys_id: 32-character sys_id of the record to update.
        data: Field name to value mapping to apply, e.g.
            {"state": "6", "close_notes": "Resolved"}.

    Returns:
        Dict with "record" containing the updated record.
    """
    response = await _client().request(
        "PATCH", f"{TABLE_API}/{table}/{sys_id}", json=data
    )
    _check_response(response)
    return {"record": response.json().get("result")}


@mcp.tool()
async def snow_delete_record(table: str, sys_id: str) -> dict[str, Any]:
    """Delete a record by sys_id.

    Args:
        table: Table name, e.g. "incident".
        sys_id: 32-character sys_id of the record to delete.

    Returns:
        Dict confirming deletion.
    """
    response = await _client().request(
        "DELETE", f"{TABLE_API}/{table}/{sys_id}"
    )
    if response.status_code == 404:
        return {"deleted": False, "error": "Record not found", "sys_id": sys_id}
    _check_response(response)
    return {"deleted": True, "table": table, "sys_id": sys_id}


if __name__ == "__main__":
    mcp.run(transport="stdio")
```

### `requirements.txt`

```
mcp[cli]>=1.2
httpx>=0.27
```

### `smoke_test.py`

```python
"""Quick OAuth + Table API smoke test. Run from the project directory."""
import asyncio
import os


def _load_env(path: str = ".env") -> None:
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key, _, value = line.partition("=")
                os.environ.setdefault(key.strip(), value.strip())


_load_env()

import httpx  # noqa: E402
import servicenow_mcp as s  # noqa: E402


async def main() -> None:
    async with httpx.AsyncClient() as client:
        cache = s._TokenCache(client)

        print("Testing OAuth token acquisition (client_credentials)...")
        token = await cache.get()
        print(f"  Token obtained: {token[:20]}...")

        print("Testing Table API: listing up to 3 incidents...")
        snow = s._ServiceNowClient(client, cache)
        response = await snow.request(
            "GET",
            f"{s.TABLE_API}/incident",
            params={
                "sysparm_limit": "3",
                "sysparm_fields": "number,short_description,state",
            },
        )
        s._check_response(response)
        records = response.json().get("result", [])
        if records:
            for rec in records:
                print(f"  [{rec.get('number')}] {rec.get('short_description')}")
        else:
            print("  No incidents found (empty table).")

        print("All checks passed.")


asyncio.run(main())
```

### `.env` (never commit)

```
SNOW_INSTANCE_URL=https://<your-instance>.service-now.com
SNOW_CLIENT_ID=<from ServiceNow OAuth app>
SNOW_CLIENT_SECRET=<from ServiceNow OAuth app>
SNOW_DEFAULT_LIMIT=10
```

---

## Step 2 — Python environment

```powershell
cd <project directory>
uv venv
uv pip install -r requirements.txt
```

---

## Step 3 — ServiceNow configuration (admin UI)

### 3a. Enable client_credentials grant

1. Filter navigator: `sys_properties.list`
2. **New**
   - Name: `glide.oauth.allow_client_creds_grant_flow`
   - Value: `true`
   - Type: `true | false`
3. **Submit**

### 3b. Create OAuth Application Registry entry

1. Filter navigator: `System OAuth > Application Registry`
2. Click **New** — if prompted, switch to **"New Inbound Integration Experience"**
3. Select **"Client credentials grant"**
4. Fill in:
   - **Name:** e.g. `MCP Claude`
   - **OAuth Application User:** `System Administrator`
     *(the ServiceNow user whose roles the token inherits)*
   - **Active:** checked
5. Note the auto-generated **Client ID** and **Client Secret** — copy them to `.env`

> **Why this Client Type?**
> "Integration as a Service" / client credentials grant is the machine-to-machine
> flow. "-- None --" does not support client_credentials even with the property
> enabled. "Integration as a User" requires username + password (password grant).

### 3c. Configure Auth Scope

Still on the same form, scroll to **Auth scope**:

- **Auth scope:** `useraccount`
- **Limit authorization to the following APIs:** leave **empty**
  *(empty = all APIs allowed; filling this in blocks the unscoped Table API
  and causes `403 Access to unscoped api is not allowed`)*

Click **Save**.

---

## Step 4 — Smoke test

```powershell
.venv\Scripts\python smoke_test.py
```

Expected output:
```
Testing OAuth token acquisition (client_credentials)...
  Token obtained: <first 20 chars>...
Testing Table API: listing up to 3 incidents...
  [INC0000060] Unable to connect to email
  ...
All checks passed.
```

**Troubleshooting:**

| Error | Cause | Fix |
|-------|-------|-----|
| `401 access_denied / server_error` | `glide.oauth.allow_client_creds_grant_flow` not set, or wrong Client Type | Step 3a + 3b |
| `401` on token | Wrong Client ID or Secret | Recheck `.env` |
| `403 Access to unscoped api` | Auth scope has API restrictions | Remove from "Limit authorization" field (step 3c) |

---

## Step 5 — Claude Desktop

Add to `%APPDATA%\Claude\claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "servicenow": {
      "command": "uv",
      "args": [
        "--directory", "C:\\path\\to\\project",
        "run",
        "--with", "mcp[cli]",
        "--with", "httpx",
        "python",
        "servicenow_mcp.py"
      ],
      "env": {
        "SNOW_INSTANCE_URL": "https://<your-instance>.service-now.com",
        "SNOW_CLIENT_ID": "<client id>",
        "SNOW_CLIENT_SECRET": "<client secret>"
      }
    }
  }
}
```

Restart Claude Desktop. The five `snow_*` tools appear in the tool picker.

---

## Prompt examples

```
List 5 open high-priority incidents from ServiceNow.
```
```
Create a new incident: short_description="VPN not connecting", urgency=2, impact=2.
```
```
Find the sys_id of incident INC0000060 and update its state to 6 (Resolved).
```

---

## Sysparm_query cheat sheet

| Goal | Query string |
|------|-------------|
| Active records | `active=true` |
| State 1 or 2 | `state=1^ORstate=2` |
| High priority, unassigned | `priority<=2^assigned_toISEMPTY` |
| Short description contains "vpn" | `short_descriptionLIKEvpn` |
| Created today | `sys_created_on>=javascript:gs.beginningOfToday()` |
