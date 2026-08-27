"""Tests for the Robust Light entity."""
from unittest.mock import patch

from homeassistant.components.light import ATTR_BRIGHTNESS, ATTR_RGB_COLOR, ATTR_TRANSITION
from homeassistant.const import ATTR_ENTITY_ID, STATE_ON, STATE_OFF
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.robust_light.const import DOMAIN, CONF_TARGET_LIGHT, CONF_NAME, CONF_SPLIT_COMMANDS, CONF_SPLIT_DELAY_MS

async def test_entity_creation(hass: HomeAssistant):
    """Test that the entity is created and mirrors state."""
    hass.states.async_set("light.test_light", STATE_ON, {ATTR_BRIGHTNESS: 128})

    config_entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_TARGET_LIGHT: "light.test_light", CONF_NAME: "My Robust Light"},
        options={},
    )
    config_entry.add_to_hass(hass)

    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()

    robust_state = hass.states.get("light.my_robust_light")
    assert robust_state
    assert robust_state.state == STATE_ON

    # We must trigger an update for attributes to propagate in the test
    entity = hass.data["light"].get_entity("light.my_robust_light")
    assert entity.brightness == 128

async def test_chunking(hass: HomeAssistant):
    """Test that commands are split."""
    hass.states.async_set("light.test_light", STATE_OFF)

    config_entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_TARGET_LIGHT: "light.test_light"},
        options={CONF_SPLIT_COMMANDS: True, CONF_SPLIT_DELAY_MS: 10},
    )
    config_entry.add_to_hass(hass)

    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()

    # Need to call the entity directly to intercept its internal async_call to the target light
    entity_id = "light.robust_light_light_test_light"
    # Wait for entity setup to complete
    await hass.async_block_till_done()

    # The internal services call will use the real service registry if we patch globally,
    # so we'll patch the entity's turn_on to just mock the service call it makes
    entity = hass.data["light"].get_entity(entity_id)

    from unittest.mock import AsyncMock, patch

    # We need to mock asyncio.sleep so we don't actually wait in the test
    with patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
        # We can mock the function at the entity level or just stub the service registry
        mock_services = AsyncMock()
        mock_services.async_call = AsyncMock()

        # Keep original hass reference but override services
        with patch.object(entity, "hass") as mock_hass:
            mock_hass.services = mock_services
            # Ensure other hass attributes are still accessible if needed
            mock_hass.states = hass.states
            mock_hass.async_create_task = hass.async_create_task

            await entity.async_turn_on(brightness=255, rgb_color=(255, 0, 0))
            await hass.async_block_till_done()

            # Should be called at least twice (color then brightness)
            # The retry logic may add more calls, but the first two should be our chunked command
            calls_to_target = mock_services.async_call.call_args_list
            assert len(calls_to_target) >= 2

            # Color call
            color_call_args = calls_to_target[0][0]
            assert color_call_args[0] == "light"
            assert color_call_args[1] == "turn_on"
            assert ATTR_RGB_COLOR in color_call_args[2]
            assert ATTR_BRIGHTNESS not in color_call_args[2]
            assert color_call_args[2][ATTR_ENTITY_ID] == "light.test_light"

            # Brightness call
            brightness_call_args = calls_to_target[1][0]
            assert brightness_call_args[0] == "light"
            assert brightness_call_args[1] == "turn_on"
            assert ATTR_BRIGHTNESS in brightness_call_args[2]
            assert ATTR_RGB_COLOR not in brightness_call_args[2]
            assert brightness_call_args[2][ATTR_ENTITY_ID] == "light.test_light"
