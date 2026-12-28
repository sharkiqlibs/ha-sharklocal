"""Shared Shark Local entities."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import (
    CONNECTION_NETWORK_MAC,
    DeviceInfo,
    format_mac,
)
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import SharkLocalCoordinator


class SharkLocalEntity(CoordinatorEntity[SharkLocalCoordinator], Entity):
    """Base entity for Shark Local platforms."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: SharkLocalCoordinator,
        entry: ConfigEntry,
        device_unique_id: str,
        unique_id_suffix: str,
        translation_key: str,
    ) -> None:
        """Initialize entity defaults."""
        super().__init__(coordinator)
        self._entry = entry
        self._device_unique_id = device_unique_id
        self._attr_unique_id = f"{device_unique_id}_{unique_id_suffix}"
        self._attr_translation_key = translation_key

    @property
    def device_info(self) -> DeviceInfo:
        """Return Home Assistant device metadata."""
        shark_data = self.coordinator.data
        connections: set[tuple[str, str]] = set()
        if shark_data.wifi and shark_data.wifi.mac_address:
            normalized_mac = format_mac(shark_data.wifi.mac_address)
            if normalized_mac:
                connections.add((CONNECTION_NETWORK_MAC, normalized_mac))

        model = None
        sw_version = None
        if shark_data.device_info:
            sw_version = shark_data.device_info.firmware

        return DeviceInfo(
            identifiers={(DOMAIN, self._device_unique_id)},
            connections=connections,
            configuration_url=f"http://{self.coordinator.host}",
            manufacturer=MANUFACTURER,
            model=model,
            name=None,
            sw_version=sw_version,
        )
