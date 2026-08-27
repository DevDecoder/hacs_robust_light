"""Light platform for Robust Light integration."""
from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_COLOR_MODE,
    ATTR_COLOR_TEMP_KELVIN,
    ATTR_EFFECT,
    ATTR_HS_COLOR,
    ATTR_RGB_COLOR,
    ATTR_RGBW_COLOR,
    ATTR_SUPPORTED_COLOR_MODES,
    ATTR_TRANSITION,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_ENTITY_ID,
    ATTR_SUPPORTED_FEATURES,
    CONF_NAME,
    MATCH_ALL,
    STATE_ON,
    STATE_OFF,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import Event, HomeAssistant, EventStateChangedData, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event, async_call_later
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.restore_state import RestoreEntity

from .const import (
    CONF_BRIGHTNESS_TOLERANCE,
    CONF_HIDE_ORIGINAL,
    CONF_INITIAL_RETRY_DELAY,
    CONF_MAX_RETRIES,
    CONF_SPLIT_COMMANDS,
    CONF_SPLIT_DELAY_MS,
    CONF_TARGET_LIGHT,
    DEFAULT_BRIGHTNESS_TOLERANCE,
    DEFAULT_HIDE_ORIGINAL,
    DEFAULT_INITIAL_RETRY_DELAY,
    DEFAULT_MAX_RETRIES,
    DEFAULT_SPLIT_COMMANDS,
    DEFAULT_SPLIT_DELAY_MS,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Robust Light."""
    target_light = config_entry.data[CONF_TARGET_LIGHT]
    name = config_entry.data.get(CONF_NAME, f"Robust Light {target_light}")

    async_add_entities([RobustLight(config_entry, target_light, name)])


class RobustLight(LightEntity, RestoreEntity):
    """Robust Light wrapper."""

    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(self, config_entry: ConfigEntry, target_light: str, name: str) -> None:
        """Initialize."""
        self._config_entry = config_entry
        self._target_light = target_light

        self._attr_name = name
        self._attr_unique_id = f"robust_{target_light}"
        self._attr_device_info = None

        self._attr_is_on = False
        self._attr_brightness = None
        self._attr_color_mode = None
        self._attr_color_temp_kelvin = None
        self._attr_effect = None
        self._attr_effect_list = None
        self._attr_hs_color = None
        self._attr_max_color_temp_kelvin = None
        self._attr_min_color_temp_kelvin = None
        self._attr_rgb_color = None
        self._attr_rgbw_color = None
        self._attr_rgbww_color = None
        self._attr_supported_color_modes = set()
        self._attr_supported_features = 0

        self._available = False

        self._retry_task: asyncio.Task | None = None

        self._hide_original = config_entry.options.get(CONF_HIDE_ORIGINAL, DEFAULT_HIDE_ORIGINAL)
        self._split_commands = config_entry.options.get(CONF_SPLIT_COMMANDS, DEFAULT_SPLIT_COMMANDS)
        self._split_delay_ms = config_entry.options.get(CONF_SPLIT_DELAY_MS, DEFAULT_SPLIT_DELAY_MS)
        self._max_retries = config_entry.options.get(CONF_MAX_RETRIES, DEFAULT_MAX_RETRIES)
        self._initial_retry_delay = config_entry.options.get(CONF_INITIAL_RETRY_DELAY, DEFAULT_INITIAL_RETRY_DELAY)
        self._brightness_tolerance = config_entry.options.get(CONF_BRIGHTNESS_TOLERANCE, DEFAULT_BRIGHTNESS_TOLERANCE)

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        return self._available

    async def async_added_to_hass(self) -> None:
        """Register callbacks and set up initial state."""
        await super().async_added_to_hass()

        # Hide original entity if configured
        if self._hide_original:
            registry = er.async_get(self.hass)
            if registry.async_get(self._target_light):
                registry.async_update_entity(
                    self._target_light, hidden_by=er.RegistryEntryHider.USER
                )

        # Sync initial state
        state = self.hass.states.get(self._target_light)
        if state:
            self._update_from_state(state)

        # Start tracking state changes
        self.async_on_remove(
            async_track_state_change_event(
                self.hass, [self._target_light], self._async_state_changed
            )
        )

    async def async_will_remove_from_hass(self) -> None:
        """Handle removal."""
        # Unhide original entity if it was hidden by us
        if self._hide_original:
            registry = er.async_get(self.hass)
            entry = registry.async_get(self._target_light)
            if entry and entry.hidden_by == er.RegistryEntryHider.USER:
                registry.async_update_entity(self._target_light, hidden_by=None)

        if self._retry_task:
            self._retry_task.cancel()

    @callback
    def _async_state_changed(self, event: Event[EventStateChangedData]) -> None:
        """Handle target light state changes."""
        new_state = event.data.get("new_state")
        if new_state:
            self._update_from_state(new_state)
            self.async_write_ha_state()

    @callback
    def _update_from_state(self, state: Any) -> None:
        """Update robust light state from target light state."""
        if state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            self._available = False
            return

        self._available = True
        self._attr_is_on = state.state == STATE_ON

        attrs = state.attributes
        self._attr_supported_features = attrs.get(ATTR_SUPPORTED_FEATURES, 0)
        color_modes = attrs.get(ATTR_SUPPORTED_COLOR_MODES)
        if not color_modes:
            color_modes = {ColorMode.ONOFF}
        self._attr_supported_color_modes = set(color_modes)

        self._attr_color_mode = attrs.get(ATTR_COLOR_MODE, ColorMode.ONOFF)
        self._attr_brightness = attrs.get(ATTR_BRIGHTNESS)
        self._attr_color_temp_kelvin = attrs.get(ATTR_COLOR_TEMP_KELVIN)
        self._attr_hs_color = attrs.get(ATTR_HS_COLOR)
        self._attr_rgb_color = attrs.get(ATTR_RGB_COLOR)
        self._attr_rgbw_color = attrs.get(ATTR_RGBW_COLOR)
        self._attr_effect = attrs.get(ATTR_EFFECT)

        self._attr_effect_list = attrs.get("effect_list")
        self._attr_max_color_temp_kelvin = attrs.get("max_color_temp_kelvin")
        self._attr_min_color_temp_kelvin = attrs.get("min_color_temp_kelvin")

    def _cancel_retry_task(self) -> None:
        """Cancel any ongoing retry task."""
        if self._retry_task and not self._retry_task.done():
            self._retry_task.cancel()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off the light."""
        self._cancel_retry_task()

        data = {ATTR_ENTITY_ID: self._target_light}
        if ATTR_TRANSITION in kwargs:
            data[ATTR_TRANSITION] = kwargs[ATTR_TRANSITION]

        await self.hass.services.async_call("light", "turn_off", data, blocking=False)

        # Start monitoring for off state
        self._retry_task = self.hass.async_create_task(
            self._async_monitor_and_retry(False, kwargs)
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on the light."""
        self._cancel_retry_task()

        has_color = any(
            k in kwargs
            for k in (
                ATTR_HS_COLOR,
                ATTR_RGB_COLOR,
                ATTR_RGBW_COLOR,
                ATTR_COLOR_TEMP_KELVIN,
                ATTR_EFFECT,
            )
        )
        has_brightness = ATTR_BRIGHTNESS in kwargs
        transition = kwargs.get(ATTR_TRANSITION, 0)

        # Chunking Pipeline
        if self._split_commands and has_color and has_brightness:
            # 1. Dispatch color command first
            color_kwargs = {k: v for k, v in kwargs.items() if k != ATTR_BRIGHTNESS}
            color_kwargs[ATTR_ENTITY_ID] = self._target_light
            color_kwargs[ATTR_TRANSITION] = 0 # Dispatch color instantly or divided
            await self.hass.services.async_call("light", "turn_on", color_kwargs, blocking=False)

            # 2. Wait
            await asyncio.sleep(self._split_delay_ms / 1000.0)

            # 3. Dispatch brightness command
            brightness_kwargs = {ATTR_ENTITY_ID: self._target_light, ATTR_BRIGHTNESS: kwargs[ATTR_BRIGHTNESS]}
            if ATTR_TRANSITION in kwargs:
                brightness_kwargs[ATTR_TRANSITION] = transition
            await self.hass.services.async_call("light", "turn_on", brightness_kwargs, blocking=False)
        else:
            # Forward full kwargs
            data = {ATTR_ENTITY_ID: self._target_light, **kwargs}
            await self.hass.services.async_call("light", "turn_on", data, blocking=False)

        # Start monitoring for on state
        self._retry_task = self.hass.async_create_task(
            self._async_monitor_and_retry(True, kwargs)
        )

    async def _async_monitor_and_retry(self, expected_on: bool, original_kwargs: dict[str, Any]) -> None:
        """Monitor state and retry if it diverges."""
        transition = original_kwargs.get(ATTR_TRANSITION, 0)

        # In-Flight Fade Checks
        if transition >= 2.0:
            checks = int(transition / 2.0)
            for _ in range(checks):
                await asyncio.sleep(2.0)
                state = self.hass.states.get(self._target_light)
                if not state or state.state == (STATE_ON if expected_on else STATE_OFF):
                    # We might be on track, continue. In a real app we'd check if brightness is changing.
                    pass

        # Wait for fade to finish + buffer
        buffer_time = 1.0 if transition > 0 else 0.5
        remaining_wait = transition - (int(transition / 2.0) * 2.0 if transition >= 2.0 else 0) + buffer_time
        if remaining_wait > 0:
            await asyncio.sleep(remaining_wait)

        for attempt in range(1, self._max_retries + 1):
            state = self.hass.states.get(self._target_light)
            if not state:
                break

            diverged = False
            retry_kwargs = {}

            is_on = state.state == STATE_ON

            if is_on != expected_on:
                diverged = True

            if expected_on and is_on:
                # Check brightness
                if ATTR_BRIGHTNESS in original_kwargs:
                    current_brightness = state.attributes.get(ATTR_BRIGHTNESS)
                    expected_brightness = original_kwargs[ATTR_BRIGHTNESS]
                    if current_brightness is None or abs(current_brightness - expected_brightness) > self._brightness_tolerance:
                        diverged = True
                        retry_kwargs[ATTR_BRIGHTNESS] = expected_brightness

                # Check color (simplified for now, would need deep compare based on mode)
                if ATTR_COLOR_TEMP_KELVIN in original_kwargs:
                    current_ct = state.attributes.get(ATTR_COLOR_TEMP_KELVIN)
                    if current_ct != original_kwargs[ATTR_COLOR_TEMP_KELVIN]:
                        diverged = True
                        retry_kwargs[ATTR_COLOR_TEMP_KELVIN] = original_kwargs[ATTR_COLOR_TEMP_KELVIN]

                if ATTR_RGB_COLOR in original_kwargs:
                     current_rgb = state.attributes.get(ATTR_RGB_COLOR)
                     if current_rgb != original_kwargs[ATTR_RGB_COLOR]:
                         diverged = True
                         retry_kwargs[ATTR_RGB_COLOR] = original_kwargs[ATTR_RGB_COLOR]

                # Add other color modes as needed...

            if not diverged:
                break # Success!

            _LOGGER.warning("RobustLight %s diverged from expected state. Retry %d/%d.", self.entity_id, attempt, self._max_retries)

            # Retry
            retry_data = {ATTR_ENTITY_ID: self._target_light}
            if not expected_on:
                await self.hass.services.async_call("light", "turn_off", retry_data, blocking=False)
            else:
                retry_data.update(retry_kwargs)
                if not retry_kwargs:
                    # If it was just an is_on failure
                    retry_data = {ATTR_ENTITY_ID: self._target_light}
                await self.hass.services.async_call("light", "turn_on", retry_data, blocking=False)

            # Backoff
            delay = self._initial_retry_delay * (2 ** (attempt - 1))
            await asyncio.sleep(delay)
