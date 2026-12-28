"""Tests for Shark Local vacuum entity."""

from unittest.mock import patch

from sharklocal import VacuumMode, VacuumStatus


async def test_vacuum_state_mapping(hass, mock_entry, fake_client) -> None:
    """Map all library modes to Home Assistant states."""
    fake_client.get_status.return_value = VacuumStatus(mode=VacuumMode.CLEANING)
    mock_entry.add_to_hass(hass)
    with patch(
        "custom_components.shark_local._build_runtime_client",
        return_value=fake_client,
    ):
        assert await hass.config_entries.async_setup(mock_entry.entry_id)
        await hass.async_block_till_done()

    state = next(iter(hass.states.async_all("vacuum")), None)
    assert state is not None
    assert state.state == "cleaning"


async def test_vacuum_commands_refresh(hass, mock_entry, fake_client) -> None:
    """Call command methods through the client."""
    mock_entry.add_to_hass(hass)
    with patch(
        "custom_components.shark_local._build_runtime_client",
        return_value=fake_client,
    ):
        assert await hass.config_entries.async_setup(mock_entry.entry_id)
        await hass.async_block_till_done()

    vacuum_state = next(iter(hass.states.async_all("vacuum")), None)
    assert vacuum_state is not None
    await hass.services.async_call(
        "vacuum",
        "start",
        {"entity_id": vacuum_state.entity_id},
        blocking=True,
    )
    fake_client.start_cleaning.assert_awaited()
