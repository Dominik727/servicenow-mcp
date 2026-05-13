from __future__ import annotations

import logging
from typing import Any

from ..client import ServiceNowClient
from ..config import INSTANCE_URL
from ..validation import validate_api_path, validate_method

_log = logging.getLogger("servicenow_mcp.audit")


async def call_api(
    client: ServiceNowClient,
    method: str,
    path: str,
    params: dict[str, Any] | None = None,
    body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    safe_method = validate_method(method)
    validate_api_path(path)

    _log.info("snow_call_api method=%s path=%s", safe_method, path)

    url = f"{INSTANCE_URL}{path}"
    response = await client.request(safe_method, url, params=params, json=body)
    client.check_response(response)
    if not response.content:
        return {"status_code": response.status_code, "body": None}
    try:
        return {"status_code": response.status_code, "body": response.json()}
    except ValueError:
        return {"status_code": response.status_code, "body": response.text}
