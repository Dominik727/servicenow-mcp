from __future__ import annotations

import asyncio
import time
from typing import TYPE_CHECKING

import httpx

from .config import CLIENT_ID, CLIENT_SECRET, REQUEST_TIMEOUT, TOKEN_URL
from .errors import ServiceNowError

if TYPE_CHECKING:
    pass


class TokenCache:
    """OAuth 2.0 client-credentials token cache with automatic refresh."""

    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client
        self._access_token: str | None = None
        self._expires_at: float = 0.0
        self._lock = asyncio.Lock()

    async def get(self, *, force_refresh: bool = False) -> str:
        async with self._lock:
            if (
                not force_refresh
                and self._access_token
                and time.monotonic() < self._expires_at
            ):
                return self._access_token

            response = await self._client.post(
                TOKEN_URL,
                data={
                    "grant_type": "client_credentials",
                    "client_id": CLIENT_ID,
                    "client_secret": CLIENT_SECRET,
                },
                headers={"Accept": "application/json"},
                timeout=REQUEST_TIMEOUT,
            )
            if response.status_code != 200:
                raise ServiceNowError(
                    f"OAuth token request failed ({response.status_code}). "
                    "Check SNOW_CLIENT_ID and SNOW_CLIENT_SECRET."
                )

            payload = response.json()
            token = payload.get("access_token")
            if not token:
                raise ServiceNowError("OAuth response missing access_token.")

            self._access_token = token
            expires_in = int(payload.get("expires_in", 1800))
            self._expires_at = time.monotonic() + max(expires_in - 60, 60)
            return token
