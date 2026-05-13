from __future__ import annotations

from typing import Any

from ..client import ServiceNowClient
from ..config import SCHEMA_API
from ..validation import validate_table


async def get_schema(client: ServiceNowClient, table: str) -> dict[str, Any]:
    validate_table(table)
    response = await client.request("GET", f"{SCHEMA_API}/{table}")
    client.check_response(response)
    body = response.json().get("result", {})
    columns = body.get("columns", {}) if isinstance(body, dict) else {}
    fields = []
    if isinstance(columns, dict):
        for name, meta in columns.items():
            fields.append(
                {
                    "name": name,
                    "label": meta.get("label"),
                    "type": meta.get("type"),
                    "mandatory": meta.get("mandatory"),
                    "max_length": meta.get("max_length"),
                    "reference": meta.get("reference"),
                    "choices": meta.get("choices"),
                }
            )
    return {"table": table, "fields": fields}
