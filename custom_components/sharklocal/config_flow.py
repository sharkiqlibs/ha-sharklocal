"""Config flow for Shark Local."""

import ipaddress
import json
import logging
import re
from typing import Any

import probatio

from homeassistant.config_entries import ConfigFlow
from homeassistant.const import CONF_HOST
from homeassistant.helpers.device_registry import format_mac
from sharklocal import (
    ActionNotSupportedError,
    ConnectError,
    DeviceInfo,
    MappingNotFoundError,
    ProbeResult,
    SharklocalError,
    VacuumClient,
    list_mqtt_mappings,
    list_rest_mappings,
)
from sharklocal.__main__ import run_test_logic

from .const import (
    CONF_MQTT_MAPPING,
    CONF_REPROBE,
    CONF_REST_MAPPING,
    DEFAULT_NAME,
    DOMAIN,
    HOST_UNIQUE_ID_PREFIX,
    ISSUE_TRACKER,
    MAC_UNIQUE_ID_PREFIX,
)

_LOGGER = logging.getLogger(__name__)
_IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")


class SharkLocalConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a Shark Local config flow."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize config flow state."""
        self._diagnostic_report = ""

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        """Handle the initial setup step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            host = str(user_input[CONF_HOST]).strip()
            if not host or not _is_valid_host(host):
                errors["base"] = "invalid_host"
            else:
                try:
                    probe, _device_info, wifi = await _async_probe_host(host)
                except ConnectError:
                    errors["base"] = "cannot_connect"
                except SharklocalError:
                    errors["base"] = "cannot_connect"
                else:
                    if not probe.is_connected:
                        self._diagnostic_report = await _async_sanitized_diagnostics(
                            host
                        )
                        errors["base"] = "cannot_connect"
                    else:
                        unique_id = _build_unique_id(
                            host, wifi.mac_address if wifi else None
                        )
                        await self.async_set_unique_id(unique_id)
                        self._abort_if_unique_id_configured()
                        return self.async_create_entry(
                            title=f"{DEFAULT_NAME} ({host})",
                            data={
                                CONF_HOST: host,
                                CONF_REST_MAPPING: probe.rest_mapping,
                                CONF_MQTT_MAPPING: probe.mqtt_mapping,
                            },
                        )

        return self.async_show_form(
            step_id="user",
            data_schema=probatio.Schema({probatio.Required(CONF_HOST): str}),
            errors=errors,
            description_placeholders={
                "example": "192.168.1.50",
                "issue_tracker": ISSUE_TRACKER,
                "diagnostic_report": self._diagnostic_report,
            },
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None):
        """Handle reconfiguration for host and mapping changes."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            host = str(user_input[CONF_HOST]).strip()
            reprobe = bool(user_input.get(CONF_REPROBE, False))
            if not host or not _is_valid_host(host):
                errors["base"] = "invalid_host"
            else:
                data_updates: dict[str, Any] = {CONF_HOST: host}
                if reprobe:
                    try:
                        probe, _device_info, _wifi = await _async_probe_host(host)
                    except ConnectError, SharklocalError:
                        errors["base"] = "cannot_connect"
                    else:
                        if not probe.is_connected:
                            errors["base"] = "cannot_connect"
                        else:
                            data_updates[CONF_REST_MAPPING] = probe.rest_mapping
                            data_updates[CONF_MQTT_MAPPING] = probe.mqtt_mapping
                if not errors:
                    return self.async_update_reload_and_abort(
                        entry,
                        data_updates=data_updates,
                    )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                probatio.Schema(
                    {
                        probatio.Required(CONF_HOST): str,
                        probatio.Optional(CONF_REPROBE, default=False): bool,
                    }
                ),
                {
                    CONF_HOST: entry.data[CONF_HOST],
                    CONF_REPROBE: False,
                },
            ),
            errors=errors,
            description_placeholders={
                "issue_tracker": ISSUE_TRACKER,
            },
        )


async def _async_probe_host(
    host: str,
) -> tuple[ProbeResult, DeviceInfo | None, DeviceInfo | None]:
    """Probe a host and return mapping plus optional metadata."""
    client = VacuumClient(
        host,
        rest_mappings=list_rest_mappings(),
        mqtt_mappings=list_mqtt_mappings(),
    )
    try:
        probe = await client.probe()
        if not probe.is_connected:
            return probe, None, None

        actions = set(client.supported_actions())
        device_info: DeviceInfo | None = None
        wifi: DeviceInfo | None = None

        if "get_robot_id" in actions:
            try:
                device_info = await client.get_device_info()
            except ActionNotSupportedError:
                device_info = None
        if "get_wifi_status" in actions:
            try:
                wifi = await client.get_wifi_status()
            except ActionNotSupportedError:
                wifi = None
        return probe, device_info, wifi
    finally:
        await client.close()


def _is_valid_host(host: str) -> bool:
    """Return whether host is valid for local setup."""
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


def _build_unique_id(host: str, mac_address: str | None) -> str:
    """Build a stable unique id from normalized MAC or host fallback."""
    if mac_address:
        normalized_mac = format_mac(mac_address)
        if normalized_mac:
            return f"{MAC_UNIQUE_ID_PREFIX}-{normalized_mac.lower()}"
    return f"{HOST_UNIQUE_ID_PREFIX}-{host.lower()}"


async def _async_sanitized_diagnostics(host: str) -> str:
    """Collect and sanitize a library diagnostic report."""
    try:
        report = await run_test_logic(host, test_commands=False)
    except (ConnectError, MappingNotFoundError, SharklocalError) as err:
        return f"Diagnostic generation failed: {err}"

    encoded = json.dumps(report, sort_keys=True, default=str)
    sanitized = encoded.replace(host, "<redacted-host>")
    sanitized = _IP_RE.sub("<redacted-ip>", sanitized)
    _LOGGER.debug("Shark Local setup diagnostics: %s", sanitized)
    return sanitized
