"""The Shark Local integration."""

from dataclasses import dataclass
import logging
from typing import Any

from sharklocal import (
    ActionNotSupportedError,
    ConnectError,
    MappingNotFoundError,
    ProbeResult,
    SharklocalError,
    VacuumClient,
    list_mqtt_mappings,
    list_rest_mappings,
)

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import (
    ConfigEntryError,
    ConfigEntryNotReady,
    HomeAssistantError,
)
from homeassistant.helpers import issue_registry as ir

from .const import (
    CONF_MQTT_MAPPING,
    CONF_REST_MAPPING,
    DOMAIN,
    ISSUE_TRACKER,
    SERVICE_REPROBE,
)
from .coordinator import SharkLocalCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: tuple[Platform, ...] = (
    Platform.VACUUM,
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.EVENT,
)

SERVICE_ATTR_ENTRY_ID = "entry_id"


@dataclass(slots=True)
class SharkLocalRuntimeData:
    """Runtime data for one configured Shark Local entry."""

    client: VacuumClient
    coordinator: SharkLocalCoordinator
    device_unique_id: str

    async def async_shutdown(self) -> None:
        """Close all owned runtime resources."""
        await self.coordinator.async_shutdown()


type SharkLocalConfigEntry = ConfigEntry[SharkLocalRuntimeData]


async def async_setup(hass: HomeAssistant, _config: dict[str, Any]) -> bool:
    """Set up the Shark Local domain."""

    async def async_handle_reprobe(call: ServiceCall) -> None:
        entry_id = call.data.get(SERVICE_ATTR_ENTRY_ID)
        if entry_id:
            await async_reprobe_entry(hass, str(entry_id))
            return

        entries = hass.config_entries.async_entries(DOMAIN)
        if not entries:
            raise HomeAssistantError("No Shark Local entries are configured")
        for entry in entries:
            await async_reprobe_entry(hass, entry.entry_id)

    if not hass.services.has_service(DOMAIN, SERVICE_REPROBE):
        hass.services.async_register(DOMAIN, SERVICE_REPROBE, async_handle_reprobe)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: SharkLocalConfigEntry) -> bool:
    """Set up Shark Local from a config entry."""
    host = entry.data[CONF_HOST]

    try:
        client = await hass.async_add_executor_job(_build_runtime_client, entry)
    except MappingNotFoundError as err:
        _create_mapping_not_found_issue(hass, entry, err)
        raise ConfigEntryError(str(err)) from err

    coordinator = SharkLocalCoordinator(hass, host, client)
    try:
        await coordinator.async_config_entry_first_refresh()
    except ConnectError as err:
        raise ConfigEntryNotReady(str(err)) from err

    entry.runtime_data = SharkLocalRuntimeData(
        client=client,
        coordinator=coordinator,
        device_unique_id=entry.unique_id or entry.entry_id,
    )

    try:
        await coordinator.async_start_monitoring()
    except ConnectError, ActionNotSupportedError, SharklocalError:
        _LOGGER.debug("MQTT monitoring unavailable for entry %s", entry.entry_id)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SharkLocalConfigEntry) -> bool:
    """Unload a Shark Local config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        await entry.runtime_data.async_shutdown()
    return unload_ok


async def async_reprobe_entry(hass: HomeAssistant, entry_id: str) -> ProbeResult:
    """Probe mappings again for one entry and reload the runtime client."""
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain != DOMAIN:
        raise HomeAssistantError(f"Entry '{entry_id}' was not found for {DOMAIN}")

    host = entry.data[CONF_HOST]
    rest_mappings = await list_rest_mappings()
    mqtt_mappings = await list_mqtt_mappings()
    client = await hass.async_add_executor_job(
        _build_reprobe_client,
        host,
        rest_mappings,
        mqtt_mappings,
    )
    try:
        probe = await client.probe()
        if not probe.is_connected:
            raise HomeAssistantError("Re-probe found no working REST or MQTT mapping")

        runtime_data = getattr(entry, "runtime_data", None)
        if isinstance(runtime_data, SharkLocalRuntimeData):
            await runtime_data.async_shutdown()

        hass.config_entries.async_update_entry(
            entry,
            data={
                **entry.data,
                CONF_REST_MAPPING: probe.rest_mapping,
                CONF_MQTT_MAPPING: probe.mqtt_mapping,
            },
        )
    finally:
        await client.close()

    await hass.config_entries.async_reload(entry.entry_id)
    return probe


def _build_runtime_client(entry: ConfigEntry) -> VacuumClient:
    """Create a runtime client pinned to stored mapping ids."""
    return VacuumClient(
        entry.data[CONF_HOST],
        rest_mappings=entry.data.get(CONF_REST_MAPPING),
        mqtt_mappings=entry.data.get(CONF_MQTT_MAPPING),
    )


def _build_reprobe_client(
    host: str,
    rest_mappings: list[str],
    mqtt_mappings: list[str],
) -> VacuumClient:
    """Create a probe client using discovered mappings."""
    return VacuumClient(
        host,
        rest_mappings=rest_mappings,
        mqtt_mappings=mqtt_mappings,
    )


def _create_mapping_not_found_issue(
    hass: HomeAssistant,
    entry: ConfigEntry,
    error: MappingNotFoundError,
) -> None:
    """Create a fixable repair issue when stored mappings are stale."""
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"mapping_not_found_{entry.entry_id}",
        is_fixable=True,
        severity=ir.IssueSeverity.ERROR,
        translation_key="mapping_not_found",
        translation_placeholders={"error": str(error)},
        learn_more_url=ISSUE_TRACKER,
    )
