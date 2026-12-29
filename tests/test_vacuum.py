"""Tests for Shark Local vacuum entity."""

from unittest.mock import patch

import pytest
from sharklocal import VacuumMode, VacuumStatus

from custom_components.shark_local.coordinator import SharkLocal, SharkLocalCoordinator
from custom_components.shark_local.vacuum import SharkLocalVacuum
from homeassistant.components.vacuum import VacuumEntityFeature
from homeassistant.components.vacuum.const import VacuumActivity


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

    await hass.services.async_call(
        "vacuum",
        "pause",
        {"entity_id": vacuum_state.entity_id},
        blocking=True,
    )
    await hass.services.async_call(
        "vacuum",
        "return_to_base",
        {"entity_id": vacuum_state.entity_id},
        blocking=True,
    )
    vacuum = SharkLocalVacuum(
        mock_entry.runtime_data.coordinator,
        mock_entry,
        mock_entry.runtime_data.device_unique_id,
    )
    await vacuum.async_stop()

    fake_client.stop.assert_awaited()
    fake_client.go_home.assert_awaited_once()


@pytest.mark.parametrize(
    ("mode", "activity"),
    [
        (VacuumMode.CLEANING, VacuumActivity.CLEANING),
        (VacuumMode.EXPLORING, VacuumActivity.CLEANING),
        (VacuumMode.RETURNING_TO_DOCK, VacuumActivity.RETURNING),
        (VacuumMode.DOCKING, VacuumActivity.RETURNING),
        (VacuumMode.DOCKED, VacuumActivity.DOCKED),
        (VacuumMode.IDLE, VacuumActivity.IDLE),
        (VacuumMode.UNKNOWN, None),
    ],
)
def test_vacuum_activity_modes(hass, mock_entry, fake_client, mode, activity) -> None:
    """Map every library mode to a Home Assistant activity."""
    coordinator = SharkLocalCoordinator(hass, "192.168.1.50", fake_client)
    coordinator.async_set_updated_data(
        SharkLocal(
            status=VacuumStatus(mode=mode),
            device_info=None,
            wifi=None,
            events=[],
        )
    )
    vacuum = SharkLocalVacuum(coordinator, mock_entry, "device-id")

    assert vacuum.activity is activity


@pytest.mark.parametrize(
    ("actions", "expected"),
    [
        ([], VacuumEntityFeature(0)),
        (["start_cleaning"], VacuumEntityFeature.START),
        (["stop"], VacuumEntityFeature.PAUSE),
        (["go_home"], VacuumEntityFeature.RETURN_HOME),
        (
            ["start_cleaning", "stop", "go_home"],
            VacuumEntityFeature.START
            | VacuumEntityFeature.PAUSE
            | VacuumEntityFeature.RETURN_HOME,
        ),
    ],
)
def test_vacuum_supported_features(
    hass, mock_entry, fake_client, actions, expected
) -> None:
    """Advertise each action as a Home Assistant vacuum feature."""
    fake_client.supported_actions = lambda: actions
    coordinator = SharkLocalCoordinator(hass, "192.168.1.50", fake_client)
    vacuum = SharkLocalVacuum(coordinator, mock_entry, "device-id")

    assert vacuum.supported_features == expected
