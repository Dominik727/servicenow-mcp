from __future__ import annotations

from typing import Any

from ..client import ServiceNowClient
from ..config import AGGREGATE_API
from ..validation import validate_display_value, validate_table


async def aggregate(
    client: ServiceNowClient,
    table: str,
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
    validate_table(table)
    validate_display_value(display_value)
    params: dict[str, Any] = {"sysparm_display_value": display_value}
    if query:
        params["sysparm_query"] = query
    if group_by:
        params["sysparm_group_by"] = ",".join(group_by)
    if count:
        params["sysparm_count"] = "true"
    if avg_fields:
        params["sysparm_avg_fields"] = ",".join(avg_fields)
    if sum_fields:
        params["sysparm_sum_fields"] = ",".join(sum_fields)
    if min_fields:
        params["sysparm_min_fields"] = ",".join(min_fields)
    if max_fields:
        params["sysparm_max_fields"] = ",".join(max_fields)
    if having:
        params["sysparm_having"] = having
    if order_by:
        params["sysparm_orderby"] = order_by

    response = await client.request("GET", f"{AGGREGATE_API}/{table}", params=params)
    client.check_response(response)
    body = response.json().get("result", {})
    return {"groups": body if isinstance(body, list) else [body]}
