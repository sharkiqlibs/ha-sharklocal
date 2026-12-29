"""Tests for Shark Local sensors."""

from unittest.mock import Mock, patch

from sharklocal import DeviceInfo

from custom_components.shark_local.coordinator import SharkLocal, SharkLocalCoordinator
from custom_components.shark_local.sensor import (
    SharkWifiRssiSensor,
    SharkWifiSsidSensor,
    async_setup_entry,
)


async def test_sensor_entities(hass, mock_entry, fake_client) -> None:
    """Create battery and detailed mode sensors."""
    mock_entry.add_to_hass(hass)
    with patch(
        "custom_components.shark_local._build_runtime_client",
        return_value=fake_client,
    ):
        assert await hass.config_entries.async_setup(mock_entry.entry_id)
        await hass.async_block_till_done()

    sensor_ids = {state.entity_id for state in hass.states.async_all("sensor")}
    battery = next(
        (
            hass.states.get(state_id)
            for state_id in sensor_ids
            if state_id.endswith("_battery")
        ),
        hass.states.get("sensor.battery"),
    )
    mode = next(
        (
            hass.states.get(state_id)
            for state_id in sensor_ids
            if state_id.endswith("_detailed_operating_mode")
        ),
        hass.states.get("sensor.detailed_operating_mode"),
    )
    assert battery is not None
    assert mode is not None
    assert battery.state == "92"


async def test_sensor_setup_without_wifi_action(hass, mock_entry) -> None:
    """Add only core sensors when Wi-Fi is unsupported."""
    mock_entry.runtime_data = type(
        "Runtime",
        (),
        {
            "coordinator": type("Coordinator", (), {"actions": set()})(),
            "device_unique_id": "device-id",
        },
    )()
    add_entities = Mock()

    await async_setup_entry(hass, mock_entry, add_entities)

    assert len(add_entities.call_args.args[0]) == 2


def test_wifi_sensors_without_data(hass, mock_entry, fake_client, fake_status) -> None:
    """Report unavailable Wi-Fi values until metadata is present."""
    coordinator = SharkLocalCoordinator(hass, "192.168.1.50", fake_client)
    coordinator.async_set_updated_data(
        SharkLocal(
            status=fake_status,
            device_info=None,
            wifi=None,
            events=[],
        )
    )

    rssi = SharkWifiRssiSensor(coordinator, mock_entry, "device-id")
    ssid = SharkWifiSsidSensor(coordinator, mock_entry, "device-id")

    assert rssi.native_value is None
    assert ssid.native_value is None


def test_wifi_sensor_values(hass, mock_entry, fake_client, fake_status) -> None:
    """Return normalized Wi-Fi metadata."""
    coordinator = SharkLocalCoordinator(hass, "192.168.1.50", fake_client)
    coordinator.async_set_updated_data(
        SharkLocal(
            status=fake_status,
            device_info=None,
            wifi=DeviceInfo(ssid="robot-net", rssi=-50),
            events=[],
        )
    )

    rssi = SharkWifiRssiSensor(coordinator, mock_entry, "device-id")
    ssid = SharkWifiSsidSensor(coordinator, mock_entry, "device-id")

    assert rssi.native_value == -50
    assert ssid.native_value == "robot-net"
