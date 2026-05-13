from __future__ import annotations

from typing import Any

from ..client import ServiceNowClient
from ..config import DEFAULT_LIMIT, KNOWLEDGE_API
from ..validation import validate_language, validate_sys_id


async def search_articles(
    client: ServiceNowClient,
    query: str,
    kb_sys_id: str | None = None,
    language: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> dict[str, Any]:
    if kb_sys_id:
        validate_sys_id(kb_sys_id)
    if language:
        validate_language(language)

    params: dict[str, Any] = {
        "query": query,
        "limit": limit if limit is not None else DEFAULT_LIMIT,
        "offset": offset,
    }
    if kb_sys_id:
        params["kb"] = kb_sys_id
    if language:
        params["language"] = language

    response = await client.request("GET", f"{KNOWLEDGE_API}/articles", params=params)
    client.check_response(response)
    body = response.json().get("result", {})
    if isinstance(body, dict):
        return {"articles": body.get("articles", []), "meta": body.get("meta")}
    return {"articles": body}


async def get_article(
    client: ServiceNowClient, article_sys_id: str
) -> dict[str, Any]:
    validate_sys_id(article_sys_id)
    response = await client.request(
        "GET", f"{KNOWLEDGE_API}/articles/{article_sys_id}"
    )
    if response.status_code == 404:
        return {"error": "Article not found", "sys_id": article_sys_id}
    client.check_response(response)
    return {"article": response.json().get("result")}
