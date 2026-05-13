from __future__ import annotations

from typing import Any

from ..client import ServiceNowClient
from ..config import CATALOG_API, DEFAULT_LIMIT
from ..validation import validate_sys_id


async def list_catalogs(
    client: ServiceNowClient, limit: int | None = None, offset: int = 0
) -> dict[str, Any]:
    params = {
        "sysparm_limit": limit if limit is not None else DEFAULT_LIMIT,
        "sysparm_offset": offset,
    }
    response = await client.request("GET", f"{CATALOG_API}/catalogs", params=params)
    client.check_response(response)
    return {"catalogs": response.json().get("result", [])}


async def search_items(
    client: ServiceNowClient,
    text: str | None = None,
    category_sys_id: str | None = None,
    catalog_sys_id: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> dict[str, Any]:
    if category_sys_id:
        validate_sys_id(category_sys_id)
    if catalog_sys_id:
        validate_sys_id(catalog_sys_id)

    params: dict[str, Any] = {
        "sysparm_limit": limit if limit is not None else DEFAULT_LIMIT,
        "sysparm_offset": offset,
    }
    if text:
        params["sysparm_text"] = text
    if category_sys_id:
        params["sysparm_category"] = category_sys_id
    if catalog_sys_id:
        params["sysparm_catalog"] = catalog_sys_id

    response = await client.request("GET", f"{CATALOG_API}/items", params=params)
    client.check_response(response)
    return {"items": response.json().get("result", [])}


async def get_item(client: ServiceNowClient, item_sys_id: str) -> dict[str, Any]:
    validate_sys_id(item_sys_id)
    response = await client.request("GET", f"{CATALOG_API}/items/{item_sys_id}")
    if response.status_code == 404:
        return {"error": "Catalog item not found", "sys_id": item_sys_id}
    client.check_response(response)
    return {"item": response.json().get("result")}


async def order_now(
    client: ServiceNowClient,
    item_sys_id: str,
    variables: dict[str, Any] | None = None,
    quantity: int = 1,
) -> dict[str, Any]:
    validate_sys_id(item_sys_id)
    payload: dict[str, Any] = {"sysparm_quantity": str(quantity)}
    if variables:
        payload["variables"] = variables
    response = await client.request(
        "POST", f"{CATALOG_API}/items/{item_sys_id}/order_now", json=payload
    )
    client.check_response(response)
    return response.json().get("result", {})


async def add_to_cart(
    client: ServiceNowClient,
    item_sys_id: str,
    variables: dict[str, Any] | None = None,
    quantity: int = 1,
) -> dict[str, Any]:
    validate_sys_id(item_sys_id)
    payload: dict[str, Any] = {"sysparm_quantity": str(quantity)}
    if variables:
        payload["variables"] = variables
    response = await client.request(
        "POST", f"{CATALOG_API}/items/{item_sys_id}/add_to_cart", json=payload
    )
    client.check_response(response)
    return response.json().get("result", {})


async def submit_cart(client: ServiceNowClient) -> dict[str, Any]:
    response = await client.request("POST", f"{CATALOG_API}/cart/submit_order")
    client.check_response(response)
    return response.json().get("result", {})
