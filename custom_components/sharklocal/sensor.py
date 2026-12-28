"""Sensor entities for Shark Local."""

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import SharkLocalEntity

MODE_OPTIONS = [
    "unknown",
    "cleaning",
    "returning_to_dock",
    "docking",
    "docked",
    "idle",
    "exploring",
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Shark Local sensors."""
    runtime = entry.runtime_data
    entities: list[Entity] = [
        SharkBatterySensor(runtime.coordinator, entry, runtime.device_unique_id),
        SharkDetailedModeSensor(runtime.coordinator, entry, runtime.device_unique_id),
    ]
    if "get_wifi_status" in runtime.coordinator.actions:
        entities.append(
            SharkWifiRssiSensor(runtime.coordinator, entry, runtime.device_unique_id)
        )
        entities.append(
            SharkWifiSsidSensor(runtime.coordinator, entry, runtime.device_unique_id)
        )
    async_add_entities(entities)


class SharkBatterySensor(SharkLocalEntity, SensorEntity):
    """Battery level sensor."""

    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = "%"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator, entry, device_unique_id: str) -> None:
        """Initialize battery sensor."""
        super().__init__(coordinator, entry, device_unique_id, "battery", "battery")

    @property
    def native_value(self) -> int | None:
        """Return battery percentage."""
        return self.coordinator.data.status.battery_level


class SharkDetailedModeSensor(SharkLocalEntity, SensorEntity):
    """Detailed operating mode sensor."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = MODE_OPTIONS

    def __init__(self, coordinator, entry, device_unique_id: str) -> None:
        """Initialize detailed mode sensor."""
        super().__init__(
            coordinator,
            entry,
            device_unique_id,
            "detailed_mode",
            "detailed_mode",
        )

    @property
    def native_value(self) -> str:
        """Return the normalized operating mode."""
        return self.coordinator.data.status.mode.value


class SharkWifiRssiSensor(SharkLocalEntity, SensorEntity):
    """Wi-Fi signal strength sensor."""

    _attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False
    _attr_native_unit_of_measurement = "dBm"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator, entry, device_unique_id: str) -> None:
        """Initialize RSSI sensor."""
        super().__init__(
            coordinator,
            entry,
            device_unique_id,
            "wifi_rssi",
            "wifi_rssi",
        )

    @property
    def native_value(self) -> int | None:
        """Return RSSI value."""
        if self.coordinator.data.wifi is None:
            return None
        return self.coordinator.data.wifi.rssi


class SharkWifiSsidSensor(SharkLocalEntity, SensorEntity):
    """Wi-Fi SSID sensor."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator, entry, device_unique_id: str) -> None:
        """Initialize SSID sensor."""
        super().__init__(
            coordinator,
            entry,
            device_unique_id,
            "wifi_ssid",
            "wifi_ssid",
        )

    @property
    def native_value(self) -> str | None:
        """Return Wi-Fi SSID."""
        if self.coordinator.data.wifi is None:
            return None
        return self.coordinator.data.wifi.ssid
