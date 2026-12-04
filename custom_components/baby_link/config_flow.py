"""Config flow for Baby Link integration."""
from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import BabyNotFound, CannotConnect, InvalidAuth, async_fetch_summary
from .const import (
    CONF_API_KEY,
    CONF_API_URL,
    CONF_BABY_ID,
    DEFAULT_API_URL,
    DEFAULT_NAME,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)

PASSWORD_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_API_URL, default=DEFAULT_API_URL): str,
        vol.Required(CONF_BABY_ID): str,
        vol.Required(CONF_API_KEY): PASSWORD_SELECTOR,
    }
)

STEP_REAUTH_DATA_SCHEMA = vol.Schema({vol.Required(CONF_API_KEY): PASSWORD_SELECTOR})


async def validate_input(hass: HomeAssistant, data: Mapping[str, Any]) -> dict[str, Any]:
    """Validate that the URL, baby ID and API key work against the API."""
    session = async_get_clientsession(hass)
    result = await async_fetch_summary(
        session, data[CONF_API_URL], data[CONF_BABY_ID], data[CONF_API_KEY]
    )
    name = result.get("name") if isinstance(result, dict) else None
    return {"title": name or DEFAULT_NAME}


async def _errors_for(hass: HomeAssistant, data: Mapping[str, Any]) -> tuple[dict[str, str], dict[str, Any] | None]:
    """Run validation and map failures to form error keys."""
    try:
        info = await validate_input(hass, data)
    except InvalidAuth:
        return {"base": "invalid_auth"}, None
    except BabyNotFound:
        return {"base": "baby_not_found"}, None
    except CannotConnect as err:
        _LOGGER.error("Failed to connect to Baby Link API: %s", err)
        return {"base": "cannot_connect"}, None
    except Exception:  # pylint: disable=broad-except
        _LOGGER.exception("Unexpected exception")
        return {"base": "unknown"}, None
    return {}, info


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Baby Link."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            # Prevent adding the exact same Baby ID twice
            await self.async_set_unique_id(user_input[CONF_BABY_ID])
            self._abort_if_unique_id_configured()

            errors, info = await _errors_for(self.hass, user_input)
            if info is not None:
                return self.async_create_entry(title=info["title"], data=user_input)

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                STEP_USER_DATA_SCHEMA, user_input
            ),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Start re-authentication when the API rejects the key."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a new API key and keep the existing entry and entities."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            data = {**entry.data, CONF_API_KEY: user_input[CONF_API_KEY]}
            errors, info = await _errors_for(self.hass, data)
            if info is not None:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_API_KEY: user_input[CONF_API_KEY]}
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=STEP_REAUTH_DATA_SCHEMA,
            description_placeholders={"name": entry.title},
            errors=errors,
        )
