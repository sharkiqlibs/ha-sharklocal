"""Tests for Shark Local config flow."""

from unittest.mock import AsyncMock, patch

from custom_components.shark_local.const import DOMAIN
from homeassistant import config_entries
from homeassistant.const import CONF_HOST


async def test_user_flow_success(hass, fake_probe, fake_client) -> None:
    """Create an entry when host probe succeeds."""
    fake_client.probe.return_value = fake_probe
    with (
        patch(
            "custom_components.shark_local.config_flow.VacuumClient",
            return_value=fake_client,
        ),
        patch(
            "custom_components.shark_local.config_flow.list_rest_mappings",
            return_value=["sharkiq_v2", "sharkiq_v1"],
        ),
        patch(
            "custom_components.shark_local.config_flow.list_mqtt_mappings",
            return_value=["sharkiq_v1"],
        ),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_USER},
            data={CONF_HOST: "192.168.1.50"},
        )

    assert result["type"] == "create_entry"
    assert result["data"]["host"] == "192.168.1.50"
    assert result["data"]["rest_mapping"] == "sharkiq_v2"
    assert result["data"]["mqtt_mapping"] == "sharkiq_v1"


async def test_user_flow_rejects_invalid_host(hass) -> None:
    """Reject malformed host values."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_USER},
        data={CONF_HOST: "bad host"},
    )

    assert result["type"] == "form"
    assert result["errors"] == {"base": "invalid_host"}


async def test_user_flow_collects_diagnostics_when_probe_fails(
    hass, fake_probe, fake_client
) -> None:
    """Show connect error and run diagnostics when probe finds no mapping."""
    fake_probe.rest_mapping = None
    fake_probe.mqtt_mapping = None
    fake_client.probe.return_value = fake_probe

    with (
        patch(
            "custom_components.shark_local.config_flow.VacuumClient",
            return_value=fake_client,
        ),
        patch(
            "custom_components.shark_local.config_flow.list_rest_mappings",
            return_value=["sharkiq_v2"],
        ),
        patch(
            "custom_components.shark_local.config_flow.list_mqtt_mappings",
            return_value=["sharkiq_v1"],
        ),
        patch(
            "custom_components.shark_local.config_flow.run_test_logic",
            AsyncMock(return_value={"host": "192.168.1.50"}),
        ),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_USER},
            data={CONF_HOST: "192.168.1.50"},
        )

    assert result["type"] == "form"
    assert result["errors"] == {"base": "cannot_connect"}
