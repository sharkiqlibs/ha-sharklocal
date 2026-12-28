"""Binary sensors for Shark Local."""

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import SharkLocalEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Shark Local binary sensors."""
    runtime = entry.runtime_data
    async_add_entities(
        [
            SharkChargingBinarySensor(
                runtime.coordinator, entry, runtime.device_unique_id
            ),
            SharkCleaningBinarySensor(
                runtime.coordinator, entry, runtime.device_unique_id
            ),
        ]
    )


class SharkChargingBinarySensor(SharkLocalEntity, BinarySensorEntity):
    """Charging state sensor."""

    _attr_device_class = BinarySensorDeviceClass.BATTERY_CHARGING

    def __init__(self, coordinator, entry, device_unique_id: str) -> None:
        """Initialize charging sensor."""
        super().__init__(coordinator, entry, device_unique_id, "charging", "charging")

    @property
    def is_on(self) -> bool | None:
        """Return charging status."""
        return self.coordinator.data.status.charging


class SharkCleaningBinarySensor(SharkLocalEntity, BinarySensorEntity):
    """Cleaning state sensor."""

    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(self, coordinator, entry, device_unique_id: str) -> None:
        """Initialize cleaning sensor."""
        super().__init__(coordinator, entry, device_unique_id, "cleaning", "cleaning")

    @property
    def is_on(self) -> bool:
        """Return cleaning status."""
        return self.coordinator.data.status.is_cleaning
