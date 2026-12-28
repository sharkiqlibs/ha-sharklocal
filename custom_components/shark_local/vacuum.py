"""Vacuum entities for Shark Local."""

from sharklocal import VacuumMode

from homeassistant.components.vacuum import StateVacuumEntity, VacuumEntityFeature
from homeassistant.components.vacuum.const import VacuumActivity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import SharkLocalCoordinator
from .entity import SharkLocalEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up vacuum entities for one Shark Local entry."""
    runtime = entry.runtime_data
    async_add_entities(
        [
            SharkLocalVacuum(
                runtime.coordinator,
                entry,
                runtime.device_unique_id,
            )
        ]
    )


class SharkLocalVacuum(SharkLocalEntity, StateVacuumEntity):
    """Represent one Shark vacuum."""

    _attr_supported_features = VacuumEntityFeature(0)

    def __init__(
        self,
        coordinator: SharkLocalCoordinator,
        entry: ConfigEntry,
        device_unique_id: str,
    ) -> None:
        """Initialize the vacuum entity."""
        super().__init__(coordinator, entry, device_unique_id, "vacuum", "vacuum")
        self._set_supported_features()

    @property
    def activity(self) -> VacuumActivity | None:
        """Return the vacuum activity."""
        mode = self.coordinator.data.status.mode
        if mode in {VacuumMode.CLEANING, VacuumMode.EXPLORING}:
            return VacuumActivity.CLEANING
        if mode in {VacuumMode.RETURNING_TO_DOCK, VacuumMode.DOCKING}:
            return VacuumActivity.RETURNING
        if mode is VacuumMode.DOCKED:
            return VacuumActivity.DOCKED
        if mode is VacuumMode.IDLE:
            return VacuumActivity.IDLE
        return None

    async def async_start(self) -> None:
        """Start cleaning."""
        await self.coordinator.client.start_cleaning()
        await self.coordinator.async_request_refresh()

    async def async_pause(self) -> None:
        """Pause cleaning."""
        await self.coordinator.client.stop()
        await self.coordinator.async_request_refresh()

    async def async_return_to_base(self, **kwargs: object) -> None:
        """Return the vacuum to the dock."""
        del kwargs
        await self.coordinator.client.go_home()
        await self.coordinator.async_request_refresh()

    async def async_stop(self, **kwargs: object) -> None:
        """Stop cleaning."""
        del kwargs
        await self.coordinator.client.stop()
        await self.coordinator.async_request_refresh()

    def _set_supported_features(self) -> None:
        """Map library actions to vacuum features."""
        features = VacuumEntityFeature(0)
        actions = self.coordinator.actions
        if "start_cleaning" in actions:
            features |= VacuumEntityFeature.START
        if "stop" in actions:
            features |= VacuumEntityFeature.PAUSE
        if "go_home" in actions:
            features |= VacuumEntityFeature.RETURN_HOME
        self._attr_supported_features = features
