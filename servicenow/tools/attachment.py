from __future__ import annotations

import base64
import logging
from typing import Any

from ..client import ServiceNowClient
from ..config import ATTACHMENT_API, DEFAULT_LIMIT
from ..errors import ServiceNowError
from ..validation import validate_file_name, validate_sys_id, validate_table

_log = logging.getLogger("servicenow_mcp.audit")


async def list_attachments(
    client: ServiceNowClient,
    table_name: str | None = None,
    table_sys_id: str | None = None,
    query: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> dict[str, Any]:
    if table_name:
        validate_table(table_name)
    if table_sys_id:
        validate_sys_id(table_sys_id)

    params: dict[str, Any] = {
        "sysparm_limit": limit if limit is not None else DEFAULT_LIMIT,
        "sysparm_offset": offset,
    }
    if table_name:
        params["table_name"] = table_name
    if table_sys_id:
        params["table_sys_id"] = table_sys_id
    if query:
        params["sysparm_query"] = query

    response = await client.request("GET", ATTACHMENT_API, params=params)
    client.check_response(response)
    return {"attachments": response.json().get("result", [])}


async def get_attachment_meta(
    client: ServiceNowClient, sys_id: str
) -> dict[str, Any]:
    validate_sys_id(sys_id)
    response = await client.request("GET", f"{ATTACHMENT_API}/{sys_id}")
    if response.status_code == 404:
        return {"error": "Attachment not found", "sys_id": sys_id}
    client.check_response(response)
    return {"attachment": response.json().get("result")}


async def upload_attachment(
    client: ServiceNowClient,
    table_name: str,
    table_sys_id: str,
    file_name: str,
    content_base64: str,
    content_type: str = "application/octet-stream",
) -> dict[str, Any]:
    validate_table(table_name)
    validate_sys_id(table_sys_id)
    validate_file_name(file_name)
    try:
        raw = base64.b64decode(content_base64, validate=True)
    except Exception as exc:
        raise ServiceNowError(f"content_base64 is not valid base64: {exc}") from exc

    _log.info(
        "upload_attachment table=%s record=%s file_name=%r size_bytes=%d",
        table_name, table_sys_id, file_name, len(raw),
    )

    params = {
        "table_name": table_name,
        "table_sys_id": table_sys_id,
        "file_name": file_name,
    }
    response = await client.request(
        "POST",
        f"{ATTACHMENT_API}/file",
        params=params,
        content=raw,
        content_type=content_type,
    )
    client.check_response(response)
    return {"attachment": response.json().get("result")}


async def download_attachment(
    client: ServiceNowClient, sys_id: str
) -> dict[str, Any]:
    validate_sys_id(sys_id)
    meta_resp = await client.request("GET", f"{ATTACHMENT_API}/{sys_id}")
    if meta_resp.status_code == 404:
        return {"error": "Attachment not found", "sys_id": sys_id}
    client.check_response(meta_resp)
    meta = meta_resp.json().get("result", {})

    file_resp = await client.request(
        "GET", f"{ATTACHMENT_API}/{sys_id}/file", accept="*/*"
    )
    client.check_response(file_resp)
    return {
        "file_name": meta.get("file_name"),
        "content_type": meta.get("content_type"),
        "size_bytes": int(meta.get("size_bytes", len(file_resp.content))),
        "content_base64": base64.b64encode(file_resp.content).decode("ascii"),
    }


async def delete_attachment(
    client: ServiceNowClient, sys_id: str
) -> dict[str, Any]:
    validate_sys_id(sys_id)
    _log.warning("delete_attachment sys_id=%s", sys_id)
    response = await client.request("DELETE", f"{ATTACHMENT_API}/{sys_id}")
    if response.status_code == 404:
        return {"deleted": False, "error": "Attachment not found", "sys_id": sys_id}
    client.check_response(response)
    return {"deleted": True, "sys_id": sys_id}
