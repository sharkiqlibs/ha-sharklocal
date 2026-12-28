"""Button entities for Shark Local."""

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import async_reprobe_entry
from .entity import SharkLocalEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Shark Local buttons."""
    runtime = entry.runtime_data
    entities: list[Entity] = [
        SharkReprobeButton(runtime.coordinator, entry, runtime.device_unique_id),
    ]
    if "explore" in runtime.coordinator.actions:
        entities.append(
            SharkExploreButton(runtime.coordinator, entry, runtime.device_unique_id)
        )
    async_add_entities(entities)


class SharkExploreButton(SharkLocalEntity, ButtonEntity):
    """Run exploration mode."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, entry, device_unique_id: str) -> None:
        """Initialize explore button."""
        super().__init__(coordinator, entry, device_unique_id, "explore", "explore")

    async def async_press(self) -> None:
        """Start exploration."""
        await self.coordinator.client.explore()
        await self.coordinator.async_request_refresh()


class SharkReprobeButton(SharkLocalEntity, ButtonEntity):
    """Re-probe mappings for the configured device."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, entry, device_unique_id: str) -> None:
        """Initialize re-probe button."""
        super().__init__(coordinator, entry, device_unique_id, "reprobe", "reprobe")

    async def async_press(self) -> None:
        """Re-probe mappings and reload the entry."""
        await async_reprobe_entry(self.hass, self._entry.entry_id)
