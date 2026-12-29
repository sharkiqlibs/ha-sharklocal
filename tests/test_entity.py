"""Tests for shared Shark Local entities."""

from unittest.mock import patch

import pytest
from sharklocal import DeviceInfo

from custom_components.shark_local.coordinator import SharkLocal, SharkLocalCoordinator
from custom_components.shark_local.entity import SharkLocalEntity


@pytest.mark.parametrize(
    ("wifi", "device_info", "expected_connections", "expected_version"),
    [
        (None, None, set(), None),
        (
            DeviceInfo(mac_address=None),
            DeviceInfo(firmware="1.2.3"),
            set(),
            "1.2.3",
        ),
        (
            DeviceInfo(mac_address="invalid"),
            None,
            {("mac", "invalid")},
            None,
        ),
        (
            DeviceInfo(mac_address="AA:BB:CC:DD:EE:FF"),
            DeviceInfo(firmware="1.2.3"),
            {("mac", "aa:bb:cc:dd:ee:ff")},
            "1.2.3",
        ),
    ],
)
def test_device_info(
    hass,
    mock_entry,
    fake_client,
    fake_status,
    wifi,
    device_info,
    expected_connections,
    expected_version,
) -> None:
    """Build device metadata for all optional data states."""
    coordinator = SharkLocalCoordinator(hass, "192.168.1.50", fake_client)
    coordinator.async_set_updated_data(
        SharkLocal(
            status=fake_status,
            device_info=device_info,
            wifi=wifi,
            events=[],
        )
    )
    entity = SharkLocalEntity(
        coordinator,
        mock_entry,
        "device-id",
        "shared",
        "shared",
    )

    info = entity.device_info

    assert info["connections"] == expected_connections
    assert info["sw_version"] == expected_version
    assert info["configuration_url"] == "http://192.168.1.50"


def test_device_info_ignores_unformattable_mac(
    hass, mock_entry, fake_client, fake_status
) -> None:
    """Omit a connection when Home Assistant cannot normalize the MAC."""
    coordinator = SharkLocalCoordinator(hass, "192.168.1.50", fake_client)
    coordinator.async_set_updated_data(
        SharkLocal(
            status=fake_status,
            device_info=None,
            wifi=DeviceInfo(mac_address="invalid"),
            events=[],
        )
    )
    entity = SharkLocalEntity(
        coordinator,
        mock_entry,
        "device-id",
        "shared",
        "shared",
    )

    with patch(
        "custom_components.shark_local.entity.format_mac",
        return_value=None,
    ):
        assert entity.device_info["connections"] == set()
