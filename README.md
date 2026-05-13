# servicenow-mcp

A [Model Context Protocol (MCP)](https://modelcontextprotocol.io) server that connects AI assistants (Claude, Cursor, etc.) to ServiceNow via OAuth 2.0. Exposes the full ServiceNow REST API surface as typed MCP tools — no custom scripting required.

## Features

- **OAuth 2.0 client credentials** — token cache with automatic refresh
- **Rate limiting** — configurable concurrency cap to protect your API quota
- **Input validation** — table names, sys_ids, HTTP methods, and string parameters all validated before any request is sent
- **Audit logging** — all write and delete operations are logged for traceability
- **Secure by default** — no credentials in source code; all secrets via environment variables

## Tools

### Table API
| Tool | Description |
|------|-------------|
| `snow_query_table` | List records from any table with filters, field selection, and paging |
| `snow_get_record` | Fetch a single record by `sys_id` |
| `snow_create_record` | Insert a new record |
| `snow_update_record` | Partial update (PATCH) an existing record |
| `snow_delete_record` | Delete a record by `sys_id` |
| `snow_get_schema` | Field-level schema (types, choices, mandatory flags) for any table |

### Attachment API
| Tool | Description |
|------|-------------|
| `snow_list_attachments` | List attachments, optionally scoped to a record |
| `snow_get_attachment_meta` | Attachment metadata by `sys_id` |
| `snow_upload_attachment` | Upload a base64-encoded file to a record |
| `snow_download_attachment` | Download attachment bytes as base64 |
| `snow_delete_attachment` | Delete an attachment |

### Aggregate API
| Tool | Description |
|------|-------------|
| `snow_aggregate` | `GROUP BY` / `COUNT` / `SUM` / `AVG` / `MIN` / `MAX` queries |

### Import Set API
| Tool | Description |
|------|-------------|
| `snow_import_record` | Insert one staging row (triggers transform map) |
| `snow_import_records_bulk` | Insert multiple staging rows in one call |

### Batch API
| Tool | Description |
|------|-------------|
| `snow_batch` | Bundle multiple REST calls into a single round-trip |

### CMDB Instance API
| Tool | Description |
|------|-------------|
| `snow_cmdb_get_ci` | Fetch a CI with its attributes and relations |
| `snow_cmdb_create_ci` | Create a CI through the Identification & Reconciliation Engine (IRE) |
| `snow_cmdb_update_ci` | Update a CI through IRE |

### Service Catalog API
| Tool | Description |
|------|-------------|
| `snow_catalog_list_catalogs` | List available service catalogs |
| `snow_catalog_search_items` | Search catalog items by text / category / catalog |
| `snow_catalog_get_item` | Item details including variable definitions |
| `snow_catalog_order_now` | Submit a catalog item order directly |
| `snow_catalog_add_to_cart` | Add an item to the user's cart |
| `snow_catalog_submit_cart` | Checkout the current cart |

### Knowledge API
| Tool | Description |
|------|-------------|
| `snow_knowledge_search` | Full-text search across KB articles |
| `snow_knowledge_get_article` | Fetch a single article (HTML body + metadata) |

### Change Management API
| Tool | Description |
|------|-------------|
| `snow_change_create` | Create a normal / emergency / standard / generic change |
| `snow_change_update` | Lifecycle-aware change update |
| `snow_change_get` | Fetch a change request |
| `snow_change_list_tasks` | List change tasks |
| `snow_change_create_task` | Add a change task |
| `snow_change_list_ci` | List affected CIs |
| `snow_change_attach_ci` | Attach affected / impacted CIs |
| `snow_change_approvals` | List approvals |
| `snow_change_conflict_check` | Run the conflict checker |
| `snow_change_schedule` | Planned schedule + CAB info |

### Generic passthrough
| Tool | Description |
|------|-------------|
| `snow_call_api` | Call any ServiceNow `/api/...` endpoint (including Scripted REST APIs) |

---

## Prerequisites

1. A ServiceNow instance (Personal Developer Instance, or production).
2. Python 3.10+.
3. An **OAuth Application Registry** entry on the instance:
   - **System OAuth → Application Registry → New → "Create an OAuth API endpoint for external clients"**
   - Default Grant type: **Client Credentials**
   - Note the generated **Client ID** and **Client Secret**
   - Assign the OAuth Application User the roles needed for the tables you plan to access (e.g. `itil` for incidents, `admin` for unrestricted access)

---

## Installation

```bash
git clone https://github.com/Dominik727/servicenow-mcp.git
cd servicenow-mcp
pip install -r requirements.txt
cp .env.example .env
# Edit .env and fill in your SNOW_INSTANCE_URL, SNOW_CLIENT_ID, SNOW_CLIENT_SECRET
```

Or with `uv`:

```bash
uv pip install -r requirements.txt
```

---

## Configuration

All configuration is via environment variables. Copy `.env.example` to `.env` and fill in the required values:

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `SNOW_INSTANCE_URL` | ✅ | — | `https://your-instance.service-now.com` |
| `SNOW_CLIENT_ID` | ✅ | — | OAuth 2.0 client ID |
| `SNOW_CLIENT_SECRET` | ✅ | — | OAuth 2.0 client secret |
| `SNOW_DEFAULT_LIMIT` | | `10` | Default page size for list tools |
| `SNOW_REQUEST_TIMEOUT` | | `30` | HTTP timeout in seconds |
| `SNOW_MAX_CONCURRENT_REQUESTS` | | `5` | Max parallel requests to ServiceNow |
| `SNOW_MAX_BATCH_SIZE` | | `20` | Max subrequests per `snow_batch` call |
| `LOG_LEVEL` | | `INFO` | Logging verbosity: `DEBUG` / `INFO` / `WARNING` |

> **Never commit `.env`** — it is excluded by `.gitignore`.

---

## Claude Desktop integration

Add this block to your Claude Desktop config file:

- **Windows:** `%APPDATA%\Claude\claude_desktop_config.json`
- **macOS:** `~/Library/Application Support/Claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "servicenow": {
      "command": "python",
      "args": ["C:\\path\\to\\servicenow-mcp\\servicenow_mcp.py"],
      "env": {
        "SNOW_INSTANCE_URL": "https://your-instance.service-now.com",
        "SNOW_CLIENT_ID": "<your client id>",
        "SNOW_CLIENT_SECRET": "<your client secret>"
      }
    }
  }
}
```

With `uv`:

```json
{
  "mcpServers": {
    "servicenow": {
      "command": "uv",
      "args": [
        "--directory", "C:\\path\\to\\servicenow-mcp",
        "run", "--with", "mcp[cli]", "--with", "httpx",
        "python", "servicenow_mcp.py"
      ],
      "env": {
        "SNOW_INSTANCE_URL": "https://your-instance.service-now.com",
        "SNOW_CLIENT_ID": "<your client id>",
        "SNOW_CLIENT_SECRET": "<your client secret>"
      }
    }
  }
}
```

Restart Claude Desktop — the `snow_*` tools will appear in the tool picker.

---

## Running with MCP Inspector

```bash
npx @modelcontextprotocol/inspector \
  uv --directory . run --with mcp[cli] --with httpx python servicenow_mcp.py
```

---

## Sysparm_query cheat sheet

ServiceNow encodes filters with a custom syntax:

| Example | Meaning |
|---------|---------|
| `active=true` | Only active records |
| `state=1^ORstate=2` | State is 1 OR 2 |
| `priority<=2^assigned_toISEMPTY` | High priority and unassigned |
| `short_descriptionLIKEvpn` | Substring match |
| `sys_created_on>=javascript:gs.beginningOfToday()` | Created today |

Pass these as the `query` argument to `snow_query_table`.

---

## License

MIT
