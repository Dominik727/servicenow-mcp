from __future__ import annotations

import logging
from typing import Any

from ..client import ServiceNowClient
from ..config import IMPORT_API
from ..validation import validate_table

_log = logging.getLogger("servicenow_mcp.audit")


async def import_record(
    client: ServiceNowClient,
    staging_table: str,
    data: dict[str, Any],
) -> dict[str, Any]:
    validate_table(staging_table)
    _log.info("import_record staging_table=%s", staging_table)
    response = await client.request("POST", f"{IMPORT_API}/{staging_table}", json=data)
    client.check_response(response)
    return response.json()


async def import_records_bulk(
    client: ServiceNowClient,
    staging_table: str,
    records: list[dict[str, Any]],
) -> dict[str, Any]:
    validate_table(staging_table)
    _log.info(
        "import_records_bulk staging_table=%s count=%d", staging_table, len(records)
    )
    payload = {"records": records}
    response = await client.request(
        "POST", f"{IMPORT_API}/{staging_table}/insertMultiple", json=payload
    )
    client.check_response(response)
    return response.json()
