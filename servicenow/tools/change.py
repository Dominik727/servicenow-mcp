from __future__ import annotations

import logging
from typing import Any

from ..client import ServiceNowClient
from ..config import CHANGE_API
from ..errors import ServiceNowError
from ..validation import validate_association_type, validate_sys_id

_log = logging.getLogger("servicenow_mcp.audit")


async def create_change(
    client: ServiceNowClient,
    change_type: str = "normal",
    data: dict[str, Any] | None = None,
    standard_template_sys_id: str | None = None,
) -> dict[str, Any]:
    if change_type == "standard":
        if not standard_template_sys_id:
            raise ServiceNowError(
                "standard change_type requires standard_template_sys_id"
            )
        validate_sys_id(standard_template_sys_id)
        url = f"{CHANGE_API}/standard/{standard_template_sys_id}"
    elif change_type in ("normal", "emergency"):
        url = f"{CHANGE_API}/{change_type}"
    elif change_type in ("", "generic", None):
        url = CHANGE_API
    else:
        raise ServiceNowError(f"Unknown change_type: {change_type!r}")

    _log.info("create_change change_type=%s", change_type)
    response = await client.request("POST", url, json=data or {})
    client.check_response(response)
    return response.json().get("result", {})


async def update_change(
    client: ServiceNowClient, sys_id: str, data: dict[str, Any]
) -> dict[str, Any]:
    validate_sys_id(sys_id)
    _log.info("update_change sys_id=%s", sys_id)
    response = await client.request("PATCH", f"{CHANGE_API}/{sys_id}", json=data)
    client.check_response(response)
    return response.json().get("result", {})


async def get_change(client: ServiceNowClient, sys_id: str) -> dict[str, Any]:
    validate_sys_id(sys_id)
    response = await client.request("GET", f"{CHANGE_API}/{sys_id}")
    if response.status_code == 404:
        return {"error": "Change not found", "sys_id": sys_id}
    client.check_response(response)
    return {"change": response.json().get("result")}


async def list_tasks(client: ServiceNowClient, sys_id: str) -> dict[str, Any]:
    validate_sys_id(sys_id)
    response = await client.request("GET", f"{CHANGE_API}/{sys_id}/task")
    client.check_response(response)
    return {"tasks": response.json().get("result", [])}


async def create_task(
    client: ServiceNowClient, sys_id: str, data: dict[str, Any]
) -> dict[str, Any]:
    validate_sys_id(sys_id)
    _log.info("create_task change_sys_id=%s", sys_id)
    response = await client.request("POST", f"{CHANGE_API}/{sys_id}/task", json=data)
    client.check_response(response)
    return response.json().get("result", {})


async def list_ci(client: ServiceNowClient, sys_id: str) -> dict[str, Any]:
    validate_sys_id(sys_id)
    response = await client.request("GET", f"{CHANGE_API}/{sys_id}/ci")
    client.check_response(response)
    return {"affected_ci": response.json().get("result", [])}


async def attach_ci(
    client: ServiceNowClient,
    sys_id: str,
    ci_sys_ids: list[str],
    association_type: str = "affected",
) -> dict[str, Any]:
    validate_sys_id(sys_id)
    validate_association_type(association_type)
    for ci_id in ci_sys_ids:
        validate_sys_id(ci_id)
    _log.info(
        "attach_ci change_sys_id=%s ci_count=%d association_type=%s",
        sys_id, len(ci_sys_ids), association_type,
    )
    payload = {"cmdb_ci_sys_ids": ci_sys_ids, "association_type": association_type}
    response = await client.request("POST", f"{CHANGE_API}/{sys_id}/ci", json=payload)
    client.check_response(response)
    return response.json().get("result", {})


async def get_approvals(client: ServiceNowClient, sys_id: str) -> dict[str, Any]:
    validate_sys_id(sys_id)
    response = await client.request("GET", f"{CHANGE_API}/{sys_id}/approvals")
    client.check_response(response)
    return {"approvals": response.json().get("result", [])}


async def conflict_check(client: ServiceNowClient, sys_id: str) -> dict[str, Any]:
    validate_sys_id(sys_id)
    response = await client.request("POST", f"{CHANGE_API}/{sys_id}/conflict")
    client.check_response(response)
    return response.json().get("result", {})


async def get_schedule(client: ServiceNowClient, sys_id: str) -> dict[str, Any]:
    validate_sys_id(sys_id)
    response = await client.request("GET", f"{CHANGE_API}/{sys_id}/schedule")
    client.check_response(response)
    return response.json().get("result", {})
