"""Config flow for Robust Light integration."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector
import homeassistant.helpers.config_validation as cv

from .const import (
    DOMAIN,
    CONF_TARGET_LIGHT,
    CONF_NAME,
    CONF_HIDE_ORIGINAL,
    CONF_SPLIT_COMMANDS,
    CONF_SPLIT_DELAY_MS,
    CONF_MAX_RETRIES,
    CONF_INITIAL_RETRY_DELAY,
    CONF_BRIGHTNESS_TOLERANCE,
    DEFAULT_HIDE_ORIGINAL,
    DEFAULT_SPLIT_COMMANDS,
    DEFAULT_SPLIT_DELAY_MS,
    DEFAULT_MAX_RETRIES,
    DEFAULT_INITIAL_RETRY_DELAY,
    DEFAULT_BRIGHTNESS_TOLERANCE,
)

_LOGGER = logging.getLogger(__name__)


class RobustLightConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Robust Light."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Create the options flow."""
        return RobustLightOptionsFlow(config_entry)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.FlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            target_light = user_input[CONF_TARGET_LIGHT]
            await self.async_set_unique_id(target_light)
            self._abort_if_unique_id_configured()

            # Attempt to get the friendly name of the target entity to set as default name
            name = user_input.get(CONF_NAME)
            if not name:
                target_state = self.hass.states.get(target_light)
                if target_state:
                    name = f"{target_state.name} Robust"
                else:
                    name = f"Robust Light ({target_light})"

            return self.async_create_entry(title=name, data=user_input)

        data_schema = vol.Schema(
            {
                vol.Required(CONF_TARGET_LIGHT): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="light")
                ),
                vol.Optional(CONF_NAME): cv.string,
            }
        )

        return self.async_show_form(
            step_id="user", data_schema=data_schema, errors=errors
        )


class RobustLightOptionsFlow(config_entries.OptionsFlow):
    """Handle options flow for Robust Light."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize options flow."""
        self.config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.FlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        options = self.config_entry.options

        data_schema = vol.Schema(
            {
                vol.Optional(
                    CONF_HIDE_ORIGINAL,
                    default=options.get(CONF_HIDE_ORIGINAL, DEFAULT_HIDE_ORIGINAL),
                ): cv.boolean,
                vol.Optional(
                    CONF_SPLIT_COMMANDS,
                    default=options.get(CONF_SPLIT_COMMANDS, DEFAULT_SPLIT_COMMANDS),
                ): cv.boolean,
                vol.Optional(
                    CONF_SPLIT_DELAY_MS,
                    default=options.get(CONF_SPLIT_DELAY_MS, DEFAULT_SPLIT_DELAY_MS),
                ): vol.All(vol.Coerce(int), vol.Range(min=20, max=1000)),
                vol.Optional(
                    CONF_MAX_RETRIES,
                    default=options.get(CONF_MAX_RETRIES, DEFAULT_MAX_RETRIES),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=10)),
                vol.Optional(
                    CONF_INITIAL_RETRY_DELAY,
                    default=options.get(CONF_INITIAL_RETRY_DELAY, DEFAULT_INITIAL_RETRY_DELAY),
                ): vol.All(vol.Coerce(float), vol.Range(min=0.1, max=5.0)),
                vol.Optional(
                    CONF_BRIGHTNESS_TOLERANCE,
                    default=options.get(CONF_BRIGHTNESS_TOLERANCE, DEFAULT_BRIGHTNESS_TOLERANCE),
                ): vol.All(vol.Coerce(int), vol.Range(min=0, max=15)),
            }
        )

        return self.async_show_form(step_id="init", data_schema=data_schema)
