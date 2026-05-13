from __future__ import annotations

import logging
from typing import Any

from ..client import ServiceNowClient
from ..config import DEFAULT_LIMIT, TABLE_API
from ..validation import validate_display_value, validate_sys_id, validate_table

_log = logging.getLogger("servicenow_mcp.audit")


async def query_table(
    client: ServiceNowClient,
    table: str,
    query: str | None = None,
    fields: list[str] | None = None,
    limit: int | None = None,
    offset: int = 0,
    display_value: str = "false",
) -> dict[str, Any]:
    validate_table(table)
    validate_display_value(display_value)
    params: dict[str, Any] = {
        "sysparm_limit": limit if limit is not None else DEFAULT_LIMIT,
        "sysparm_offset": offset,
        "sysparm_display_value": display_value,
    }
    if query:
        params["sysparm_query"] = query
    if fields:
        params["sysparm_fields"] = ",".join(fields)

    response = await client.request("GET", f"{TABLE_API}/{table}", params=params)
    client.check_response(response)

    body = response.json()
    result: dict[str, Any] = {"records": body.get("result", [])}
    total = response.headers.get("X-Total-Count")
    if total is not None:
        result["total"] = int(total)
    return result


async def get_record(
    client: ServiceNowClient,
    table: str,
    sys_id: str,
    fields: list[str] | None = None,
) -> dict[str, Any]:
    validate_table(table)
    validate_sys_id(sys_id)
    params: dict[str, Any] = {}
    if fields:
        params["sysparm_fields"] = ",".join(fields)

    response = await client.request(
        "GET", f"{TABLE_API}/{table}/{sys_id}", params=params or None
    )
    if response.status_code == 404:
        return {"error": "Record not found", "table": table, "sys_id": sys_id}
    client.check_response(response)
    return {"record": response.json().get("result")}


async def create_record(
    client: ServiceNowClient,
    table: str,
    data: dict[str, Any],
) -> dict[str, Any]:
    validate_table(table)
    _log.info("create_record table=%s", table)
    response = await client.request("POST", f"{TABLE_API}/{table}", json=data)
    client.check_response(response)
    return {"record": response.json().get("result")}


async def update_record(
    client: ServiceNowClient,
    table: str,
    sys_id: str,
    data: dict[str, Any],
) -> dict[str, Any]:
    validate_table(table)
    validate_sys_id(sys_id)
    _log.info("update_record table=%s sys_id=%s", table, sys_id)
    response = await client.request("PATCH", f"{TABLE_API}/{table}/{sys_id}", json=data)
    client.check_response(response)
    return {"record": response.json().get("result")}


async def delete_record(
    client: ServiceNowClient,
    table: str,
    sys_id: str,
) -> dict[str, Any]:
    validate_table(table)
    validate_sys_id(sys_id)
    _log.warning("delete_record table=%s sys_id=%s", table, sys_id)
    response = await client.request("DELETE", f"{TABLE_API}/{table}/{sys_id}")
    if response.status_code == 404:
        return {"deleted": False, "error": "Record not found", "sys_id": sys_id}
    client.check_response(response)
    return {"deleted": True, "table": table, "sys_id": sys_id}
