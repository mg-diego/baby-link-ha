"""Minimal client for the Baby Link Home Assistant endpoint."""
from __future__ import annotations

import asyncio
from typing import Any

import aiohttp

from homeassistant.exceptions import HomeAssistantError

from .const import API_KEY_HEADER, REQUEST_TIMEOUT


class BabyLinkError(HomeAssistantError):
    """Base error for the Baby Link API."""


class CannotConnect(BabyLinkError):
    """The API could not be reached or answered with an unexpected status."""


class InvalidAuth(BabyLinkError):
    """The API rejected the API key (401/403)."""


class BabyNotFound(BabyLinkError):
    """The API does not know this baby ID (404)."""


async def async_fetch_summary(
    session: aiohttp.ClientSession,
    api_url: str,
    baby_id: str,
    api_key: str | None,
) -> dict[str, Any]:
    """Fetch the summary for one baby.

    The backend requires the X-API-Key header on /homeassistant/* routes.
    """
    url = f"{api_url.rstrip('/')}/homeassistant/{baby_id}/summary"
    headers = {API_KEY_HEADER: api_key} if api_key else {}

    try:
        async with session.get(url, headers=headers, timeout=REQUEST_TIMEOUT) as resp:
            if resp.status in (401, 403):
                raise InvalidAuth(f"API key rejected: status {resp.status}")
            if resp.status == 404:
                raise BabyNotFound(f"Baby {baby_id} not found")
            if resp.status != 200:
                raise CannotConnect(f"Error communicating with API: status {resp.status}")
            payload = await resp.json()
    except (asyncio.TimeoutError, aiohttp.ClientError) as err:
        raise CannotConnect(f"Error communicating with API: {err}") from err

    if isinstance(payload, dict) and "data" in payload:
        return payload["data"]
    return payload
