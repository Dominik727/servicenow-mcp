"""ServiceNow MCP server — wires tools onto the FastMCP instance."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

import httpx
from mcp.server.fastmcp import FastMCP

from .auth import TokenCache
from .client import ServiceNowClient
from .tools import aggregate, attachment, batch, catalog, change, cmdb, import_set, knowledge, passthrough, schema, table

_snow: ServiceNowClient | None = None


def _client() -> ServiceNowClient:
    if _snow is None:
        raise RuntimeError("ServiceNow client is not initialized.")
    return _snow


@asynccontextmanager
async def _lifespan(_: FastMCP) -> AsyncIterator[None]:
    global _snow
    async with httpx.AsyncClient() as http:
        _snow = ServiceNowClient(http, TokenCache(http))
        try:
            yield
        finally:
            _snow = None


mcp = FastMCP(
    "servicenow",
    instructions="ServiceNow connector — generic CRUD, CMDB, catalog, knowledge, and change management over OAuth 2.0.",
    lifespan=_lifespan,
)


# ---------------------------------------------------------------------------
# Table API
# ---------------------------------------------------------------------------


@mcp.tool()
async def snow_query_table(
    table_name: str,
    query: str | None = None,
    fields: list[str] | None = None,
    limit: int | None = None,
    offset: int = 0,
    display_value: str = "false",
) -> dict[str, Any]:
    """Query records from any ServiceNow table.

    Args:
        table_name: Table name, e.g. "incident", "sys_user", "change_request".
        query: Encoded query string (sysparm_query), e.g. "active=true^priority=1".
        fields: List of field names to return. Defaults to all fields.
        limit: Maximum number of records to return. Defaults to SNOW_DEFAULT_LIMIT.
        offset: Number of records to skip (for pagination).
        display_value: "true" returns display values, "false" raw, "all" returns both.

    Returns:
        Dict with "records" (list) and optional "total" count.
    """
    return await table.query_table(
        _client(), table_name, query, fields, limit, offset, display_value
    )


@mcp.tool()
async def snow_get_record(
    table_name: str,
    sys_id: str,
    fields: list[str] | None = None,
) -> dict[str, Any]:
    """Fetch a single record by sys_id.

    Args:
        table_name: Table name, e.g. "incident".
        sys_id: 32-character hex sys_id of the record.
        fields: List of field names to return. Defaults to all fields.

    Returns:
        Dict with "record" or {"error": "Record not found"} on 404.
    """
    return await table.get_record(_client(), table_name, sys_id, fields)


@mcp.tool()
async def snow_create_record(
    table_name: str, data: dict[str, Any]
) -> dict[str, Any]:
    """Create a new record in any ServiceNow table.

    Args:
        table_name: Table name, e.g. "incident".
        data: Field name/value mapping, e.g. {"short_description": "Printer broken"}.

    Returns:
        Dict with "record" containing the created record (including sys_id).
    """
    return await table.create_record(_client(), table_name, data)


@mcp.tool()
async def snow_update_record(
    table_name: str, sys_id: str, data: dict[str, Any]
) -> dict[str, Any]:
    """Partially update an existing record (PATCH).

    Args:
        table_name: Table name, e.g. "incident".
        sys_id: 32-character hex sys_id of the record to update.
        data: Field name/value mapping to apply.

    Returns:
        Dict with "record" containing the updated record.
    """
    return await table.update_record(_client(), table_name, sys_id, data)


@mcp.tool()
async def snow_delete_record(table_name: str, sys_id: str) -> dict[str, Any]:
    """Delete a record by sys_id.

    Args:
        table_name: Table name, e.g. "incident".
        sys_id: 32-character hex sys_id of the record to delete.

    Returns:
        Dict confirming deletion or {"deleted": false} on 404.
    """
    return await table.delete_record(_client(), table_name, sys_id)


# ---------------------------------------------------------------------------
# Schema introspection
# ---------------------------------------------------------------------------


@mcp.tool()
async def snow_get_schema(table_name: str) -> dict[str, Any]:
    """Return field-level schema for a table (types, choices, mandatory flags).

    Useful before constructing create/update payloads to verify field names.

    Args:
        table_name: Table name, e.g. "incident".
    """
    return await schema.get_schema(_client(), table_name)


# ---------------------------------------------------------------------------
# Attachment API
# ---------------------------------------------------------------------------


@mcp.tool()
async def snow_list_attachments(
    table_name: str | None = None,
    table_sys_id: str | None = None,
    query: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> dict[str, Any]:
    """List attachments, optionally scoped to a specific record.

    Args:
        table_name: Parent table, e.g. "incident".
        table_sys_id: Parent record sys_id (32-char hex).
        query: Additional sysparm_query filter.
        limit: Page size; defaults to SNOW_DEFAULT_LIMIT.
        offset: Number of rows to skip.

    Returns:
        Dict with "attachments" list (metadata including sys_id, file_name, content_type).
    """
    return await attachment.list_attachments(
        _client(), table_name, table_sys_id, query, limit, offset
    )


@mcp.tool()
async def snow_get_attachment_meta(sys_id: str) -> dict[str, Any]:
    """Fetch attachment metadata (not the binary content).

    Args:
        sys_id: Attachment sys_id (32-char hex).
    """
    return await attachment.get_attachment_meta(_client(), sys_id)


@mcp.tool()
async def snow_upload_attachment(
    table_name: str,
    table_sys_id: str,
    file_name: str,
    content_base64: str,
    content_type: str = "application/octet-stream",
) -> dict[str, Any]:
    """Upload a binary attachment to a record.

    Args:
        table_name: Parent table, e.g. "incident".
        table_sys_id: Parent record sys_id (32-char hex).
        file_name: Name to store the file under.
        content_base64: File bytes encoded as base64.
        content_type: MIME type of the file.

    Returns:
        Dict with "attachment" metadata of the uploaded file.
    """
    return await attachment.upload_attachment(
        _client(), table_name, table_sys_id, file_name, content_base64, content_type
    )


@mcp.tool()
async def snow_download_attachment(sys_id: str) -> dict[str, Any]:
    """Download an attachment's binary content as base64.

    Args:
        sys_id: Attachment sys_id (32-char hex).

    Returns:
        Dict with "file_name", "content_type", "size_bytes", and "content_base64".
    """
    return await attachment.download_attachment(_client(), sys_id)


@mcp.tool()
async def snow_delete_attachment(sys_id: str) -> dict[str, Any]:
    """Delete an attachment by sys_id.

    Args:
        sys_id: Attachment sys_id (32-char hex).
    """
    return await attachment.delete_attachment(_client(), sys_id)


# ---------------------------------------------------------------------------
# Aggregate API
# ---------------------------------------------------------------------------


@mcp.tool()
async def snow_aggregate(
    table_name: str,
    query: str | None = None,
    group_by: list[str] | None = None,
    count: bool = True,
    avg_fields: list[str] | None = None,
    sum_fields: list[str] | None = None,
    min_fields: list[str] | None = None,
    max_fields: list[str] | None = None,
    having: str | None = None,
    order_by: str | None = None,
    display_value: str = "false",
) -> dict[str, Any]:
    """Run a GROUP BY / aggregate query against any table.

    Args:
        table_name: Table name.
        query: sysparm_query filter applied before grouping.
        group_by: Field names to group by.
        count: Include record count per group.
        avg_fields / sum_fields / min_fields / max_fields: Fields to aggregate.
        having: Aggregate filter, e.g. "sys_created_on>=javascript:gs.beginningOfLastWeek()".
        order_by: Order specification, e.g. "^count" or "category".
        display_value: As in Table API.

    Returns:
        Dict with "groups" (list of aggregate rows).
    """
    return await aggregate.aggregate(
        _client(), table_name, query, group_by, count,
        avg_fields, sum_fields, min_fields, max_fields,
        having, order_by, display_value,
    )


# ---------------------------------------------------------------------------
# Import Set API
# ---------------------------------------------------------------------------


@mcp.tool()
async def snow_import_record(
    staging_table: str, data: dict[str, Any]
) -> dict[str, Any]:
    """Insert a single record into an import set staging table.

    The configured transform map runs automatically; the result contains the
    target table outcome (insert / update / ignore / error).

    Args:
        staging_table: Import set staging table name, e.g. "u_imp_incident".
        data: Field name/value mapping for the staging row.
    """
    return await import_set.import_record(_client(), staging_table, data)


@mcp.tool()
async def snow_import_records_bulk(
    staging_table: str, records: list[dict[str, Any]]
) -> dict[str, Any]:
    """Insert multiple records into a staging table in one call.

    Args:
        staging_table: Import set staging table name.
        records: List of staging row dicts.
    """
    return await import_set.import_records_bulk(_client(), staging_table, records)


# ---------------------------------------------------------------------------
# Batch API
# ---------------------------------------------------------------------------


@mcp.tool()
async def snow_batch(
    requests: list[dict[str, Any]],
    enforce_order: bool = False,
) -> dict[str, Any]:
    """Run multiple REST calls in a single round-trip.

    Args:
        requests: List of items, each with:
            - "id" (str): caller-chosen identifier
            - "method" (str): GET/POST/PATCH/DELETE
            - "url" (str): relative URL starting with "/api/...".
            - "headers" (list, optional): list of {"name", "value"} entries.
            - "body" (str, optional): request body (base64 for binary).
        enforce_order: If true, abort on first non-2xx response.

    Returns:
        Raw ServiceNow batch response (serviced_requests + unserviced).
    """
    return await batch.batch(_client(), requests, enforce_order)


# ---------------------------------------------------------------------------
# CMDB Instance API
# ---------------------------------------------------------------------------


@mcp.tool()
async def snow_cmdb_get_ci(ci_class: str, sys_id: str) -> dict[str, Any]:
    """Fetch a CI with its attributes and outbound/inbound relations.

    Args:
        ci_class: CMDB class table, e.g. "cmdb_ci_server".
        sys_id: CI sys_id (32-char hex).
    """
    return await cmdb.get_ci(_client(), ci_class, sys_id)


@mcp.tool()
async def snow_cmdb_create_ci(
    ci_class: str,
    attributes: dict[str, Any],
    relations: list[dict[str, Any]] | None = None,
    source: str = "ServiceNowMCP",
) -> dict[str, Any]:
    """Create a CI through the Identification & Reconciliation Engine (IRE).

    Args:
        ci_class: CMDB class table, e.g. "cmdb_ci_server".
        attributes: CI attribute name/value mapping.
        relations: Optional list of relation payloads.
        source: Discovery source identifier.
    """
    return await cmdb.create_ci(_client(), ci_class, attributes, relations, source)


@mcp.tool()
async def snow_cmdb_update_ci(
    ci_class: str,
    sys_id: str,
    attributes: dict[str, Any],
    source: str = "ServiceNowMCP",
) -> dict[str, Any]:
    """Update a CI through IRE.

    Args:
        ci_class: CMDB class table.
        sys_id: CI sys_id (32-char hex).
        attributes: Fields to update.
        source: Discovery source identifier.
    """
    return await cmdb.update_ci(_client(), ci_class, sys_id, attributes, source)


# ---------------------------------------------------------------------------
# Service Catalog API
# ---------------------------------------------------------------------------


@mcp.tool()
async def snow_catalog_list_catalogs(
    limit: int | None = None, offset: int = 0
) -> dict[str, Any]:
    """List available service catalogs."""
    return await catalog.list_catalogs(_client(), limit, offset)


@mcp.tool()
async def snow_catalog_search_items(
    text: str | None = None,
    category_sys_id: str | None = None,
    catalog_sys_id: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> dict[str, Any]:
    """Search service catalog items (request forms).

    Args:
        text: Free-text search term.
        category_sys_id: Restrict to a category (sys_id, 32-char hex).
        catalog_sys_id: Restrict to a catalog (sys_id, 32-char hex).
        limit: Page size.
        offset: Page offset.
    """
    return await catalog.search_items(
        _client(), text, category_sys_id, catalog_sys_id, limit, offset
    )


@mcp.tool()
async def snow_catalog_get_item(item_sys_id: str) -> dict[str, Any]:
    """Fetch a catalog item with its variable definitions.

    Args:
        item_sys_id: Catalog item sys_id (32-char hex).
    """
    return await catalog.get_item(_client(), item_sys_id)


@mcp.tool()
async def snow_catalog_order_now(
    item_sys_id: str,
    variables: dict[str, Any] | None = None,
    quantity: int = 1,
) -> dict[str, Any]:
    """Submit a catalog item order directly (skip the cart).

    Args:
        item_sys_id: Catalog item sys_id (32-char hex).
        variables: Variable name/value mapping for the request form.
        quantity: Number of items to order.
    """
    return await catalog.order_now(_client(), item_sys_id, variables, quantity)


@mcp.tool()
async def snow_catalog_add_to_cart(
    item_sys_id: str,
    variables: dict[str, Any] | None = None,
    quantity: int = 1,
) -> dict[str, Any]:
    """Add a catalog item to the current user's cart.

    Args:
        item_sys_id: Catalog item sys_id (32-char hex).
        variables: Variable name/value mapping.
        quantity: Number of items to add.
    """
    return await catalog.add_to_cart(_client(), item_sys_id, variables, quantity)


@mcp.tool()
async def snow_catalog_submit_cart() -> dict[str, Any]:
    """Submit (checkout) the current user's catalog cart."""
    return await catalog.submit_cart(_client())


# ---------------------------------------------------------------------------
# Knowledge API
# ---------------------------------------------------------------------------


@mcp.tool()
async def snow_knowledge_search(
    query: str,
    kb_sys_id: str | None = None,
    language: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> dict[str, Any]:
    """Full-text search across knowledge base articles.

    Args:
        query: Free-text search string.
        kb_sys_id: Restrict to a specific knowledge base (sys_id, 32-char hex).
        language: Language filter, e.g. "en".
        limit: Page size.
        offset: Page offset.
    """
    return await knowledge.search_articles(
        _client(), query, kb_sys_id, language, limit, offset
    )


@mcp.tool()
async def snow_knowledge_get_article(article_sys_id: str) -> dict[str, Any]:
    """Fetch a single KB article (HTML body + metadata).

    Args:
        article_sys_id: Article sys_id (32-char hex).
    """
    return await knowledge.get_article(_client(), article_sys_id)


# ---------------------------------------------------------------------------
# Change Management API
# ---------------------------------------------------------------------------


@mcp.tool()
async def snow_change_create(
    change_type: str = "normal",
    data: dict[str, Any] | None = None,
    standard_template_sys_id: str | None = None,
) -> dict[str, Any]:
    """Create a change request through the change-specific API.

    Unlike Table API writes, this honours lifecycle rules and template variables.

    Args:
        change_type: "normal", "emergency", "standard", or "" (generic).
        data: Field name/value mapping (short_description, description, etc.).
        standard_template_sys_id: Required when change_type == "standard".
    """
    return await change.create_change(
        _client(), change_type, data, standard_template_sys_id
    )


@mcp.tool()
async def snow_change_update(sys_id: str, data: dict[str, Any]) -> dict[str, Any]:
    """Update a change request via the change-specific API (lifecycle-aware).

    Args:
        sys_id: Change request sys_id (32-char hex).
        data: Field name/value mapping to apply.
    """
    return await change.update_change(_client(), sys_id, data)


@mcp.tool()
async def snow_change_get(sys_id: str) -> dict[str, Any]:
    """Fetch a change request through the change-specific API.

    Args:
        sys_id: Change request sys_id (32-char hex).
    """
    return await change.get_change(_client(), sys_id)


@mcp.tool()
async def snow_change_list_tasks(sys_id: str) -> dict[str, Any]:
    """List change tasks attached to a change request.

    Args:
        sys_id: Change request sys_id (32-char hex).
    """
    return await change.list_tasks(_client(), sys_id)


@mcp.tool()
async def snow_change_create_task(
    sys_id: str, data: dict[str, Any]
) -> dict[str, Any]:
    """Create a change task under a change request.

    Args:
        sys_id: Change request sys_id (32-char hex).
        data: Task field name/value mapping.
    """
    return await change.create_task(_client(), sys_id, data)


@mcp.tool()
async def snow_change_list_ci(sys_id: str) -> dict[str, Any]:
    """List affected CIs for a change request.

    Args:
        sys_id: Change request sys_id (32-char hex).
    """
    return await change.list_ci(_client(), sys_id)


@mcp.tool()
async def snow_change_attach_ci(
    sys_id: str,
    ci_sys_ids: list[str],
    association_type: str = "affected",
) -> dict[str, Any]:
    """Attach CIs to a change request.

    Args:
        sys_id: Change request sys_id (32-char hex).
        ci_sys_ids: List of cmdb_ci sys_ids (each 32-char hex).
        association_type: "affected", "impacted", or "offering".
    """
    return await change.attach_ci(_client(), sys_id, ci_sys_ids, association_type)


@mcp.tool()
async def snow_change_approvals(sys_id: str) -> dict[str, Any]:
    """List approvals for a change request.

    Args:
        sys_id: Change request sys_id (32-char hex).
    """
    return await change.get_approvals(_client(), sys_id)


@mcp.tool()
async def snow_change_conflict_check(sys_id: str) -> dict[str, Any]:
    """Run the conflict checker against the change's planned window.

    Args:
        sys_id: Change request sys_id (32-char hex).
    """
    return await change.conflict_check(_client(), sys_id)


@mcp.tool()
async def snow_change_schedule(sys_id: str) -> dict[str, Any]:
    """Return the schedule (planned start/end and CAB info) for a change.

    Args:
        sys_id: Change request sys_id (32-char hex).
    """
    return await change.get_schedule(_client(), sys_id)


# ---------------------------------------------------------------------------
# Generic REST passthrough
# ---------------------------------------------------------------------------


@mcp.tool()
async def snow_call_api(
    method: str,
    path: str,
    params: dict[str, Any] | None = None,
    body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Call any ServiceNow REST endpoint (including custom Scripted REST APIs).

    Use this as an escape hatch for namespaces not covered by dedicated tools.

    Args:
        method: HTTP method — GET, POST, PUT, PATCH, or DELETE.
        path: Path starting with "/api/...", e.g. "/api/x_acme/myscope/foo".
        params: Query-string parameters.
        body: JSON request body.
    """
    return await passthrough.call_api(_client(), method, path, params, body)
