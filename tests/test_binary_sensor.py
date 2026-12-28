"""Tests for Shark Local binary sensors."""

from unittest.mock import patch


async def test_binary_sensors(hass, mock_entry, fake_client) -> None:
    """Create charging and cleaning binary sensors."""
    mock_entry.add_to_hass(hass)
    with patch(
        "custom_components.shark_local._build_runtime_client",
        return_value=fake_client,
    ):
        assert await hass.config_entries.async_setup(mock_entry.entry_id)
        await hass.async_block_till_done()

    charging = hass.states.get("binary_sensor.charging")
    cleaning = hass.states.get("binary_sensor.cleaning")
    assert charging is not None
    assert cleaning is not None
