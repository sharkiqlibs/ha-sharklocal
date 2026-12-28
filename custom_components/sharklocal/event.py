"""Event entities for Shark Local."""

from homeassistant.components.event import EventEntity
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
    """Set up Shark Local event entities."""
    runtime = entry.runtime_data
    if "get_events" not in runtime.coordinator.actions:
        return
    async_add_entities(
        [
            SharkVacuumEventEntity(
                runtime.coordinator,
                entry,
                runtime.device_unique_id,
            )
        ]
    )


class SharkVacuumEventEntity(SharkLocalEntity, EventEntity):
    """Emit normalized vacuum events."""

    def __init__(
        self,
        coordinator: SharkLocalCoordinator,
        entry: ConfigEntry,
        device_unique_id: str,
    ) -> None:
        """Initialize event entity."""
        super().__init__(coordinator, entry, device_unique_id, "event", "event")
        self._attr_event_types = ["status_water_tank_removed"]
        self._seen: set[tuple[int, str, str]] = set()

    @property
    def event_types(self) -> list[str]:
        """Return known event types."""
        return self._attr_event_types

    def _handle_coordinator_update(self) -> None:
        """Handle updated coordinator data."""
        self._process_new_events()
        super()._handle_coordinator_update()

    def _process_new_events(self) -> None:
        """Trigger Home Assistant events for newly observed vacuum events."""
        for event in self.coordinator.data.events:
            timestamp = str(event.timestamp)
            key = (event.id, timestamp, event.type)
            if key in self._seen:
                continue
            self._seen.add(key)
            if event.type not in self._attr_event_types:
                self._attr_event_types.append(event.type)

            attributes = {
                "id": event.id,
                "type_id": event.type_id,
                "timestamp": event.timestamp,
                "current_status": event.current_status,
                "source_type": event.source_type,
            }
            if event.type == "status_water_tank_removed":
                attributes["label"] = "Tank or dustbin removed"
            self._trigger_event(event.type, attributes)
