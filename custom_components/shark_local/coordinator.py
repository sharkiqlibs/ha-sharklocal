"""Coordinator for Shark Local runtime data."""

from dataclasses import dataclass
from datetime import UTC, datetime
import logging

from sharklocal import (
    ActionNotSupportedError,
    CommandError,
    ConnectError,
    DeviceInfo,
    SharklocalError,
    VacuumClient,
    VacuumEvent,
    VacuumStatus,
)

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DETAILS_UPDATE_INTERVAL, STATUS_UPDATE_INTERVAL

_LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class SharkLocal:
    """Normalized runtime data for one configured vacuum."""

    status: VacuumStatus
    device_info: DeviceInfo | None
    wifi: DeviceInfo | None
    events: list[VacuumEvent]


class SharkLocalCoordinator(DataUpdateCoordinator[SharkLocal]):
    """Coordinate Shark Local updates from one client."""

    def __init__(
        self,
        hass: HomeAssistant,
        host: str,
        client: VacuumClient,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"Shark Local ({host})",
            update_interval=STATUS_UPDATE_INTERVAL,
            update_method=self._async_update_data,
        )
        self.host = host
        self.client = client
        self._actions = set(client.supported_actions())
        self._device_info: DeviceInfo | None = None
        self._wifi: DeviceInfo | None = None
        self._events: list[VacuumEvent] = []
        self._event_keys: set[tuple[int, str, str]] = set()
        self._last_details_update: datetime | None = None

    @property
    def actions(self) -> set[str]:
        """Return supported actions for this runtime client."""
        return self._actions

    async def async_start_monitoring(self) -> None:
        """Start MQTT status monitoring when available."""
        if self.client.active_mqtt_mapping is None:
            return
        self.client.on_status_update(self._handle_status_update)
        await self.client.start_monitoring()

    async def async_shutdown(self) -> None:
        """Close all client resources."""
        await super().async_shutdown()
        await self.client.close()

    def _handle_status_update(self, status: VacuumStatus) -> None:
        """Process incoming MQTT status updates."""
        self.hass.add_job(self._async_apply_status_update(status))

    async def _async_apply_status_update(self, status: VacuumStatus) -> None:
        """Apply one status update to coordinator state."""
        self.async_set_updated_data(
            SharkLocal(
                status=status,
                device_info=self._device_info,
                wifi=self._wifi,
                events=self._events,
            )
        )

    async def _async_update_data(self) -> SharkLocal:
        """Fetch all runtime state from the active mappings."""
        try:
            status = await self.client.get_status()
            await self._async_refresh_details_if_due()
        except (ConnectError, CommandError, ActionNotSupportedError) as err:
            raise UpdateFailed(str(err)) from err
        except SharklocalError as err:
            raise UpdateFailed(str(err)) from err

        return SharkLocal(
            status=status,
            device_info=self._device_info,
            wifi=self._wifi,
            events=self._events,
        )

    async def _async_refresh_details_if_due(self) -> None:
        """Refresh non-status data on a slower cadence."""
        now = datetime.now(tz=UTC)
        if (
            self._last_details_update is not None
            and now - self._last_details_update < DETAILS_UPDATE_INTERVAL
        ):
            return

        if "get_robot_id" in self._actions:
            try:
                self._device_info = await self.client.get_device_info()
            except ActionNotSupportedError:
                self._actions.discard("get_robot_id")

        if "get_wifi_status" in self._actions:
            try:
                self._wifi = await self.client.get_wifi_status()
            except ActionNotSupportedError:
                self._actions.discard("get_wifi_status")

        if "get_events" in self._actions:
            try:
                events = await self.client.get_events()
            except ActionNotSupportedError:
                self._actions.discard("get_events")
            else:
                self._events = self._deduplicate_events(events)

        self._last_details_update = now

    def _deduplicate_events(self, events: list[VacuumEvent]) -> list[VacuumEvent]:
        """Return a stable event list deduplicated by id, type, and timestamp."""
        merged: list[VacuumEvent] = [*self._events]
        for event in events:
            timestamp = str(event.timestamp)
            key = (event.id, timestamp, event.type)
            if key in self._event_keys:
                continue
            self._event_keys.add(key)
            merged.append(event)
        return merged
