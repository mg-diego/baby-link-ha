"""DataUpdateCoordinator for Baby Link."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import BabyLinkError, InvalidAuth, async_fetch_summary
from .const import CONF_API_KEY, CONF_API_URL, CONF_BABY_ID, DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)


class BabyLinkCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Class to manage fetching Baby Link data."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.entry = entry
        self.api_url = entry.data[CONF_API_URL]
        self.baby_id = entry.data[CONF_BABY_ID]
        # Entries created before the API key existed have none: the first
        # request then gets a 401 and Home Assistant asks to re-authenticate.
        self.api_key = entry.data.get(CONF_API_KEY)

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch data from API endpoint."""
        session = async_get_clientsession(self.hass)
        try:
            return await async_fetch_summary(
                session, self.api_url, self.baby_id, self.api_key
            )
        except InvalidAuth as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except BabyLinkError as err:
            raise UpdateFailed(str(err)) from err
