from __future__ import annotations

import logging
from typing import Any

from ..client import ServiceNowClient
from ..config import BATCH_API, MAX_BATCH_SIZE
from ..errors import ServiceNowError
from ..validation import validate_api_path, validate_method

_log = logging.getLogger("servicenow_mcp.audit")

# Headers that must never be injected via batch subrequests.
_BLOCKED_HEADERS = frozenset({
    "authorization",
    "x-usertoken",
    "x-username",
    "x-forwarded-for",
    "x-forwarded-host",
})


def _validate_batch_request(req: Any, index: int) -> None:
    """Validate a single batch subrequest dict."""
    if not isinstance(req, dict):
        raise ServiceNowError(f"Batch subrequest[{index}] must be a JSON object.")

    if not isinstance(req.get("id"), str) or not req["id"]:
        raise ServiceNowError(
            f"Batch subrequest[{index}] must have a non-empty string 'id'."
        )

    # Method validation — reuses the existing allowlist.
    validate_method(req.get("method", ""))

    # URL must start with /api/ and must not path-traverse.
    validate_api_path(req.get("url", ""))

    # Block privilege-escalation header injection.
    for header in req.get("headers", []):
        if not isinstance(header, dict):
            raise ServiceNowError(
                f"Batch subrequest[{index}] header must be a JSON object."
            )
        name = header.get("name", "").lower()
        if name in _BLOCKED_HEADERS:
            raise ServiceNowError(
                f"Batch subrequest[{index}] may not override restricted header "
                f"{header.get('name')!r}."
            )


async def batch(
    client: ServiceNowClient,
    requests: list[dict[str, Any]],
    enforce_order: bool = False,
) -> dict[str, Any]:
    if not isinstance(requests, list) or len(requests) == 0:
        raise ServiceNowError("Batch requests must be a non-empty list.")

    if len(requests) > MAX_BATCH_SIZE:
        raise ServiceNowError(
            f"Batch request count {len(requests)} exceeds the maximum of "
            f"{MAX_BATCH_SIZE}. Reduce the number of subrequests or increase "
            "SNOW_MAX_BATCH_SIZE."
        )

    for i, req in enumerate(requests):
        _validate_batch_request(req, i)

    _log.info(
        "snow_batch count=%d enforce_order=%s", len(requests), enforce_order
    )

    payload = {
        "batch_request_id": "mcp-batch",
        "rest_requests": requests,
        "enforce_order": enforce_order,
    }
    response = await client.request("POST", BATCH_API, json=payload)
    client.check_response(response)
    return response.json()
