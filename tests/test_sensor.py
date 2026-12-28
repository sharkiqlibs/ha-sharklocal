"""Tests for Shark Local sensors."""

from unittest.mock import patch


async def test_sensor_entities(hass, mock_entry, fake_client) -> None:
    """Create battery and detailed mode sensors."""
    mock_entry.add_to_hass(hass)
    with patch(
        "custom_components.shark_local._build_runtime_client",
        return_value=fake_client,
    ):
        assert await hass.config_entries.async_setup(mock_entry.entry_id)
        await hass.async_block_till_done()

    battery = hass.states.get("sensor.battery")
    mode = hass.states.get("sensor.detailed_operating_mode")
    assert battery is not None
    assert mode is not None
    assert battery.state == "92"
