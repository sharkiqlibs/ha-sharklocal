"""Tests for Shark Local event entity."""

from unittest.mock import patch


async def test_event_entity_exposes_latest_event(hass, mock_entry, fake_client) -> None:
    """Create and update event entity from coordinator events."""
    mock_entry.add_to_hass(hass)
    with patch(
        "custom_components.shark_local._build_runtime_client",
        return_value=fake_client,
    ):
        assert await hass.config_entries.async_setup(mock_entry.entry_id)
        await hass.async_block_till_done()
        await mock_entry.runtime_data.coordinator.async_request_refresh()
        await hass.async_block_till_done()

    entity_id = "event.vacuum_event"
    state = hass.states.get(entity_id)
    assert state is not None
    assert state.attributes["event_type"] == "status_water_tank_removed"
    assert state.attributes["label"] == "Tank or dustbin removed"
