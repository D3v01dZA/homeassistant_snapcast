"""Config flow for the FFmpeg Pipe integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers import config_validation as cv

from .const import (
    CONF_CHANNELS,
    CONF_EXTRA_ARGS,
    CONF_FFMPEG_BIN,
    CONF_OUTPUT,
    CONF_OUTPUT_FORMAT,
    CONF_SAMPLE_RATE,
    DEFAULT_CHANNELS,
    DEFAULT_EXTRA_ARGS,
    DEFAULT_FFMPEG_BIN,
    DEFAULT_NAME,
    DEFAULT_OUTPUT,
    DEFAULT_OUTPUT_FORMAT,
    DEFAULT_SAMPLE_RATE,
    DOMAIN,
)


def _options_schema(defaults: dict[str, Any]) -> vol.Schema:
    """Build the schema for the fields that can be (re)configured."""
    return vol.Schema(
        {
            vol.Required(
                CONF_OUTPUT,
                default=defaults.get(CONF_OUTPUT, DEFAULT_OUTPUT),
            ): cv.string,
            vol.Required(
                CONF_FFMPEG_BIN,
                default=defaults.get(CONF_FFMPEG_BIN, DEFAULT_FFMPEG_BIN),
            ): cv.string,
            vol.Required(
                CONF_SAMPLE_RATE,
                default=defaults.get(CONF_SAMPLE_RATE, DEFAULT_SAMPLE_RATE),
            ): vol.All(vol.Coerce(int), vol.Range(min=8000, max=192000)),
            vol.Required(
                CONF_CHANNELS,
                default=defaults.get(CONF_CHANNELS, DEFAULT_CHANNELS),
            ): vol.All(vol.Coerce(int), vol.Range(min=1, max=8)),
            vol.Required(
                CONF_OUTPUT_FORMAT,
                default=defaults.get(CONF_OUTPUT_FORMAT, DEFAULT_OUTPUT_FORMAT),
            ): cv.string,
            vol.Optional(
                CONF_EXTRA_ARGS,
                default=defaults.get(CONF_EXTRA_ARGS, DEFAULT_EXTRA_ARGS),
            ): cv.string,
        }
    )


class FFmpegPipeConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the UI config flow for FFmpeg Pipe."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        if user_input is not None:
            return self.async_create_entry(
                title=user_input[CONF_NAME], data=user_input
            )

        schema = vol.Schema(
            {vol.Required(CONF_NAME, default=DEFAULT_NAME): cv.string}
        ).extend(_options_schema({}).schema)

        return self.async_show_form(step_id="user", data_schema=schema)

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: ConfigEntry,
    ) -> FFmpegPipeOptionsFlow:
        """Get the options flow for this handler."""
        return FFmpegPipeOptionsFlow()


class FFmpegPipeOptionsFlow(OptionsFlow):
    """Handle options for an existing entry (also lets you rename the player)."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        if user_input is not None:
            name = user_input.pop(CONF_NAME)
            # Persist the (possibly changed) name on the entry title/data.
            self.hass.config_entries.async_update_entry(
                self.config_entry,
                title=name,
                data={**self.config_entry.data, CONF_NAME: name},
            )
            return self.async_create_entry(title="", data=user_input)

        current = {**self.config_entry.data, **self.config_entry.options}
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_NAME, default=current.get(CONF_NAME, DEFAULT_NAME)
                ): cv.string
            }
        ).extend(_options_schema(current).schema)

        return self.async_show_form(step_id="init", data_schema=schema)
