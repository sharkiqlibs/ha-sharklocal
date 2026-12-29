"""Shared test fixtures for Shark Local."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from sharklocal import DeviceInfo, ProbeResult, VacuumEvent, VacuumMode, VacuumStatus

from custom_components.shark_local.const import (
    CONF_MQTT_MAPPING,
    CONF_REST_MAPPING,
    DOMAIN,
)


@pytest.fixture
def fake_status() -> VacuumStatus:
    """Return a normalized status payload."""
    return VacuumStatus(
        mode=VacuumMode.DOCKED,
        battery_level=92,
        charging=True,
    )


@pytest.fixture
def fake_probe() -> ProbeResult:
    """Return a successful probe result."""
    return ProbeResult(
        rest_mapping="sharkiq_v2",
        mqtt_mapping="sharkiq_v1",
        mac_address="aa:bb:cc:dd:ee:ff",
    )


@pytest.fixture
def fake_client(fake_status: VacuumStatus):
    """Return a mock VacuumClient boundary."""
    client = SimpleNamespace()
    client.probe = AsyncMock()
    client.get_status = AsyncMock(return_value=fake_status)
    client.get_device_info = AsyncMock(
        return_value=DeviceInfo(firmware="1.2.3", ip_address="192.168.1.50")
    )
    client.get_wifi_status = AsyncMock(
        return_value=DeviceInfo(
            mac_address="aa:bb:cc:dd:ee:ff",
            ip_address="192.168.1.50",
            ssid="robot-net",
            rssi=-50,
        )
    )
    client.get_events = AsyncMock(
        return_value=[
            VacuumEvent(
                id=1,
                type="status_water_tank_removed",
                type_id=77,
                timestamp={"sec": 1, "nsec": 2},
                current_status="docked",
                source_type="robot",
            )
        ]
    )
    client.start_cleaning = AsyncMock(return_value=True)
    client.stop = AsyncMock(return_value=True)
    client.go_home = AsyncMock(return_value=True)
    client.explore = AsyncMock(return_value=True)
    client.start_monitoring = AsyncMock(return_value=None)
    client.on_status_update = Mock(return_value=None)
    client.close = AsyncMock(return_value=None)
    client.supported_actions = lambda: [
        "get_status",
        "get_robot_id",
        "get_wifi_status",
        "get_events",
        "start_cleaning",
        "stop",
        "go_home",
        "explore",
    ]
    client.transports_for = lambda _action: ["rest", "mqtt"]
    client.active_mqtt_mapping = "sharkiq_v1"
    return client


@pytest.fixture
def mock_entry() -> MockConfigEntry:
    """Return a configured mock config entry."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Shark Vacuum (192.168.1.50)",
        unique_id="mac-aabbccddeeff",
        data={
            "host": "192.168.1.50",
            CONF_REST_MAPPING: "sharkiq_v2",
            CONF_MQTT_MAPPING: "sharkiq_v1",
        },
    )


@pytest.fixture(autouse=True)
def _auto_enable_custom_integrations(enable_custom_integrations) -> None:
    """Enable loading custom integrations for all tests."""


@pytest.fixture(scope="session")
def mock_bluetooth_adapters() -> None:
    """Disable the Home Assistant Bluetooth fixture for this non-Bluetooth integration."""
