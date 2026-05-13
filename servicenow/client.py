from __future__ import annotations

import logging
from typing import Any

import httpx

from .auth import TokenCache
from .config import MAX_CONCURRENT_REQUESTS, REQUEST_TIMEOUT
from .errors import ServiceNowError

_log = logging.getLogger("servicenow_mcp.client")


class ServiceNowClient:
    """Thin async HTTP wrapper: injects Bearer auth, handles 401 retry,
    enforces concurrency limits, and sanitises error messages."""

    def __init__(
        self,
        http: httpx.AsyncClient,
        tokens: TokenCache,
    ) -> None:
        self._http = http
        self._tokens = tokens
        # Semaphore caps parallel in-flight requests to avoid exhausting the
        # ServiceNow API quota and triggering 429 responses.
        import asyncio
        self._semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)

    async def request(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        json: Any | None = None,
        content: bytes | None = None,
        content_type: str | None = None,
        accept: str = "application/json",
    ) -> httpx.Response:
        async with self._semaphore:
            for attempt in (0, 1):
                token = await self._tokens.get(force_refresh=attempt == 1)
                headers: dict[str, str] = {
                    "Authorization": f"Bearer {token}",
                    "Accept": accept,
                }
                if content is not None and content_type:
                    headers["Content-Type"] = content_type
                elif json is not None:
                    headers["Content-Type"] = "application/json"

                response = await self._http.request(
                    method,
                    url,
                    params=params,
                    json=json,
                    content=content,
                    headers=headers,
                    timeout=REQUEST_TIMEOUT,
                )
                if response.status_code == 401 and attempt == 0:
                    _log.warning("Received 401 — refreshing OAuth token and retrying.")
                    continue
                return response
            return response  # type: ignore[return-value]

    @staticmethod
    def check_response(response: httpx.Response) -> None:
        if response.status_code < 400:
            return

        # Log the raw body at DEBUG level for local troubleshooting only —
        # never surface it to callers to prevent information leakage.
        _log.debug(
            "ServiceNow error response status=%d body=%.2000s",
            response.status_code,
            response.text,
        )

        try:
            payload = response.json()
        except ValueError:
            payload = None

        if isinstance(payload, dict) and isinstance(payload.get("error"), dict):
            err = payload["error"]
            message = err.get("message", "Unknown error")
            detail = err.get("detail", "")
            raise ServiceNowError(
                f"ServiceNow {response.status_code}: {message}"
                + (f" — {detail}" if detail else "")
            )

        # Generic message — do NOT include raw response body to avoid leaking
        # stack traces, ACL names, or internal API paths.
        raise ServiceNowError(
            f"ServiceNow returned HTTP {response.status_code}. "
            "Enable DEBUG logging for full response details."
        )
