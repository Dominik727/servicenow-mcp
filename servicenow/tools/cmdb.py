from __future__ import annotations

import logging
from typing import Any

from ..client import ServiceNowClient
from ..config import CMDB_API
from ..validation import validate_sys_id, validate_table

_log = logging.getLogger("servicenow_mcp.audit")


async def get_ci(
    client: ServiceNowClient, ci_class: str, sys_id: str
) -> dict[str, Any]:
    validate_table(ci_class)
    validate_sys_id(sys_id)
    response = await client.request("GET", f"{CMDB_API}/{ci_class}/{sys_id}")
    if response.status_code == 404:
        return {"error": "CI not found", "ci_class": ci_class, "sys_id": sys_id}
    client.check_response(response)
    return response.json().get("result", {})


async def create_ci(
    client: ServiceNowClient,
    ci_class: str,
    attributes: dict[str, Any],
    relations: list[dict[str, Any]] | None = None,
    source: str = "ServiceNowMCP",
) -> dict[str, Any]:
    validate_table(ci_class)
    _log.info("create_ci ci_class=%s source=%s", ci_class, source)
    payload: dict[str, Any] = {
        "source": source,
        "items": [{"className": ci_class, "values": attributes}],
    }
    if relations:
        payload["relations"] = relations
    response = await client.request("POST", f"{CMDB_API}/{ci_class}", json=payload)
    client.check_response(response)
    return response.json().get("result", {})


async def update_ci(
    client: ServiceNowClient,
    ci_class: str,
    sys_id: str,
    attributes: dict[str, Any],
    source: str = "ServiceNowMCP",
) -> dict[str, Any]:
    validate_table(ci_class)
    validate_sys_id(sys_id)
    _log.info("update_ci ci_class=%s sys_id=%s source=%s", ci_class, sys_id, source)
    payload = {"source": source, "values": attributes}
    response = await client.request(
        "PATCH", f"{CMDB_API}/{ci_class}/{sys_id}", json=payload
    )
    client.check_response(response)
    return response.json().get("result", {})
