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

    entity_ids = {state.entity_id for state in hass.states.async_all("binary_sensor")}
    assert any(
        entity_id == "binary_sensor.charging" or entity_id.endswith("_charging")
        for entity_id in entity_ids
    )
    assert any(
        entity_id == "binary_sensor.cleaning" or entity_id.endswith("_cleaning")
        for entity_id in entity_ids
    )
