"""Tests for Shark Local coordinator behavior."""

# ruff: noqa: SLF001

from unittest.mock import Mock

import pytest
from sharklocal import (
    ActionNotSupportedError,
    CommandError,
    ConnectError,
    SharklocalError,
    VacuumMode,
    VacuumStatus,
)

from custom_components.shark_local.coordinator import SharkLocalCoordinator
from homeassistant.helpers.update_coordinator import UpdateFailed


async def test_coordinator_first_refresh(hass, fake_client) -> None:
    """Fetch normalized state on first refresh."""
    coordinator = SharkLocalCoordinator(hass, "192.168.1.50", fake_client)
    await coordinator.async_refresh()

    assert coordinator.data.status.battery_level == 92
    assert coordinator.data.wifi is not None
    assert coordinator.data.events


async def test_coordinator_deduplicates_events(hass, fake_client) -> None:
    """Deduplicate events by id, type, and timestamp."""
    coordinator = SharkLocalCoordinator(hass, "192.168.1.50", fake_client)
    await coordinator.async_refresh()
    before = len(coordinator.data.events)
    await coordinator.async_request_refresh()
    assert len(coordinator.data.events) == before
    await coordinator.async_shutdown()


async def test_coordinator_monitoring_paths(hass, fake_client) -> None:
    """Skip unavailable MQTT and register available status updates."""
    coordinator = SharkLocalCoordinator(hass, "192.168.1.50", fake_client)
    fake_client.active_mqtt_mapping = None
    await coordinator.async_start_monitoring()
    fake_client.on_status_update.assert_not_called()

    fake_client.active_mqtt_mapping = "sharkiq_v1"
    await coordinator.async_start_monitoring()
    callback = fake_client.on_status_update.call_args.args[0]
    await coordinator.async_refresh()
    callback(VacuumStatus(mode=VacuumMode.CLEANING))
    await hass.async_block_till_done()

    assert coordinator.data.status.mode is VacuumMode.CLEANING


async def test_coordinator_shutdown_closes_client(hass, fake_client) -> None:
    """Close the client when runtime shuts down."""
    coordinator = SharkLocalCoordinator(hass, "192.168.1.50", fake_client)
    await coordinator.async_shutdown()
    fake_client.close.assert_awaited_once()


@pytest.mark.parametrize(
    "error",
    [
        ConnectError("offline"),
        CommandError("failed"),
        ActionNotSupportedError("unsupported"),
        SharklocalError("library error"),
    ],
)
async def test_coordinator_wraps_update_errors(hass, fake_client, error) -> None:
    """Translate all client update errors to coordinator failures."""
    fake_client.get_status.side_effect = error
    coordinator = SharkLocalCoordinator(hass, "192.168.1.50", fake_client)

    with pytest.raises(UpdateFailed, match=str(error)):
        await coordinator._async_update_data()


@pytest.mark.parametrize(
    ("action", "method"),
    [
        ("get_robot_id", "get_device_info"),
        ("get_wifi_status", "get_wifi_status"),
        ("get_events", "get_events"),
    ],
)
async def test_coordinator_removes_unsupported_detail_actions(
    hass, fake_client, action, method
) -> None:
    """Stop requesting detail methods the client cannot support."""
    coordinator = SharkLocalCoordinator(hass, "192.168.1.50", fake_client)
    getattr(fake_client, method).side_effect = ActionNotSupportedError(action)

    await coordinator._async_refresh_details_if_due()

    assert action not in coordinator.actions


async def test_coordinator_refreshes_details_only_when_due(hass, fake_client) -> None:
    """Avoid repeated detail requests before the slow interval elapses."""
    coordinator = SharkLocalCoordinator(hass, "192.168.1.50", fake_client)
    await coordinator._async_refresh_details_if_due()
    await coordinator._async_refresh_details_if_due()

    fake_client.get_device_info.assert_awaited_once()
    fake_client.get_wifi_status.assert_awaited_once()
    fake_client.get_events.assert_awaited_once()


async def test_coordinator_skips_unavailable_detail_actions(hass, fake_client) -> None:
    """Do not call detail APIs absent from the advertised action set."""
    fake_client.supported_actions = Mock(return_value=[])
    coordinator = SharkLocalCoordinator(hass, "192.168.1.50", fake_client)

    await coordinator._async_refresh_details_if_due()

    fake_client.get_device_info.assert_not_awaited()
    fake_client.get_wifi_status.assert_not_awaited()
    fake_client.get_events.assert_not_awaited()


async def test_coordinator_deduplicates_direct_event_lists(hass, fake_client) -> None:
    """Cover duplicate and distinct event merge paths."""
    coordinator = SharkLocalCoordinator(hass, "192.168.1.50", fake_client)
    event = fake_client.get_events.return_value[0]

    coordinator._events = coordinator._deduplicate_events([event])
    assert coordinator._deduplicate_events([event]) == [event]
