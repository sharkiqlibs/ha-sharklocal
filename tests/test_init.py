"""Tests for Shark Local integration setup."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from sharklocal import (
    ActionNotSupportedError,
    ConnectError,
    MappingNotFoundError,
    SharklocalError,
)

from custom_components.shark_local import (
    SharkLocalRuntimeData,
    _build_reprobe_client,
    _build_runtime_client,
    async_reprobe_entry,
    async_setup,
    async_setup_entry,
    async_unload_entry,
)
from custom_components.shark_local.const import DOMAIN
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError


async def test_setup_entry_and_unload(hass, mock_entry, fake_client) -> None:
    """Set up and unload one config entry."""
    mock_entry.add_to_hass(hass)
    with patch(
        "custom_components.shark_local._build_runtime_client",
        return_value=fake_client,
    ):
        assert await hass.config_entries.async_setup(mock_entry.entry_id)
        await hass.async_block_till_done()

    assert mock_entry.runtime_data is not None
    assert await hass.config_entries.async_unload(mock_entry.entry_id)
    await hass.async_block_till_done()
    fake_client.close.assert_awaited()


async def test_setup_entry_stale_mapping_creates_issue(hass, mock_entry) -> None:
    """Fail setup when pinned mapping cannot be loaded."""
    mock_entry.add_to_hass(hass)
    with patch(
        "custom_components.shark_local._build_runtime_client",
        side_effect=MappingNotFoundError("unknown_mapping"),
    ):
        assert not await hass.config_entries.async_setup(mock_entry.entry_id)


async def test_domain_setup_registers_reprobe_service(
    hass, mock_entry, fake_probe, fake_client
) -> None:
    """Re-probe one entry or all entries through the domain service."""
    mock_entry.add_to_hass(hass)
    mock_entry.runtime_data = None
    fake_client.probe.return_value = fake_probe
    assert await async_setup(hass, {})
    assert await async_setup(hass, {})

    with (
        patch(
            "custom_components.shark_local.VacuumClient",
            return_value=fake_client,
        ),
        patch.object(
            hass.config_entries,
            "async_reload",
            AsyncMock(),
        ) as reload_mock,
    ):
        await hass.services.async_call(
            DOMAIN,
            "reprobe",
            {"entry_id": mock_entry.entry_id},
            blocking=True,
        )
        await hass.services.async_call(DOMAIN, "reprobe", {}, blocking=True)

    assert reload_mock.await_count == 2


async def test_reprobe_service_without_entries_fails(hass) -> None:
    """Reject re-probing when no entries are configured."""
    await async_setup(hass, {})

    with pytest.raises(HomeAssistantError, match="No Shark Local entries"):
        await hass.services.async_call(DOMAIN, "reprobe", {}, blocking=True)


@pytest.mark.parametrize(
    "error",
    [
        ConnectError("offline"),
        ActionNotSupportedError("mqtt unavailable"),
        SharklocalError("mqtt failed"),
    ],
)
async def test_setup_ignores_monitoring_errors(
    hass, mock_entry, fake_client, error
) -> None:
    """Keep the entry loaded when optional MQTT monitoring is unavailable."""
    fake_client.start_monitoring.side_effect = error
    mock_entry.add_to_hass(hass)

    with patch(
        "custom_components.shark_local._build_runtime_client",
        return_value=fake_client,
    ):
        assert await hass.config_entries.async_setup(mock_entry.entry_id)
        await hass.async_block_till_done()


async def test_setup_retries_when_first_refresh_fails(
    hass, mock_entry, fake_client
) -> None:
    """Request a retry when the initial connection fails."""
    fake_client.get_status.side_effect = ConnectError("offline")
    mock_entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.shark_local._build_runtime_client",
            return_value=fake_client,
        ),
        patch(
            "custom_components.shark_local.SharkLocalCoordinator.async_config_entry_first_refresh",
            AsyncMock(side_effect=ConnectError("offline")),
        ),
        pytest.raises(ConfigEntryNotReady),
    ):
        await async_setup_entry(hass, mock_entry)


async def test_unload_keeps_runtime_when_platform_unload_fails(
    hass, mock_entry
) -> None:
    """Do not shut down runtime data when a platform remains loaded."""
    shutdown = AsyncMock()
    mock_entry.runtime_data = SharkLocalRuntimeData(
        client=Mock(),
        coordinator=SimpleNamespace(async_shutdown=shutdown),
        device_unique_id=mock_entry.entry_id,
    )

    with patch.object(
        hass.config_entries,
        "async_unload_platforms",
        AsyncMock(return_value=False),
    ):
        assert not await async_unload_entry(hass, mock_entry)

    shutdown.assert_not_awaited()


@pytest.mark.parametrize("domain", [None, "other"])
async def test_reprobe_rejects_unknown_entry(hass, domain) -> None:
    """Reject missing and non-Shark Local entries."""
    if domain is not None:
        MockConfigEntry(domain=domain, entry_id="wrong-domain").add_to_hass(hass)

    with pytest.raises(HomeAssistantError, match="was not found"):
        await async_reprobe_entry(hass, "wrong-domain")


async def test_reprobe_rejects_disconnected_probe(
    hass, mock_entry, fake_probe, fake_client
) -> None:
    """Reject a probe which finds no connected mappings."""
    fake_probe.rest_mapping = None
    fake_probe.mqtt_mapping = None
    fake_client.probe.return_value = fake_probe
    mock_entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.shark_local.VacuumClient",
            return_value=fake_client,
        ),
        pytest.raises(HomeAssistantError, match="no working"),
    ):
        await async_reprobe_entry(hass, mock_entry.entry_id)

    fake_client.close.assert_awaited_once()


async def test_reprobe_shuts_down_existing_runtime(
    hass, mock_entry, fake_probe, fake_client
) -> None:
    """Close the old runtime before replacing mappings."""
    mock_entry.add_to_hass(hass)
    fake_client.probe.return_value = fake_probe
    shutdown = AsyncMock()
    mock_entry.runtime_data = SharkLocalRuntimeData(
        client=Mock(),
        coordinator=SimpleNamespace(async_shutdown=shutdown),
        device_unique_id=mock_entry.entry_id,
    )

    with (
        patch(
            "custom_components.shark_local.VacuumClient",
            return_value=fake_client,
        ),
        patch.object(
            hass.config_entries,
            "async_reload",
            AsyncMock(),
        ),
    ):
        assert await async_reprobe_entry(hass, mock_entry.entry_id) is fake_probe

    shutdown.assert_awaited_once()
    assert mock_entry.data["rest_mapping"] == fake_probe.rest_mapping
    assert mock_entry.data["mqtt_mapping"] == fake_probe.mqtt_mapping
    fake_client.close.assert_awaited_once()


async def test_setup_entry_builds_client_in_executor(
    hass, mock_entry, fake_client
) -> None:
    """Build the runtime client via executor before async setup work."""
    executor = AsyncMock(return_value=fake_client)

    with (
        patch.object(hass, "async_add_executor_job", executor),
        patch.object(
            hass.config_entries,
            "async_forward_entry_setups",
            AsyncMock(return_value=True),
        ),
        patch(
            "custom_components.shark_local.SharkLocalCoordinator.async_config_entry_first_refresh",
            AsyncMock(return_value=None),
        ),
        patch(
            "custom_components.shark_local.SharkLocalCoordinator.async_start_monitoring",
            AsyncMock(return_value=None),
        ),
    ):
        assert await async_setup_entry(hass, mock_entry)

    executor.assert_awaited_once_with(_build_runtime_client, mock_entry)


async def test_reprobe_builds_client_in_executor(
    hass, mock_entry, fake_probe, fake_client
) -> None:
    """Build the probe client via executor before async probing."""
    mock_entry.add_to_hass(hass)
    fake_client.probe.return_value = fake_probe
    executor = AsyncMock(return_value=fake_client)

    with (
        patch(
            "custom_components.shark_local.list_rest_mappings",
            AsyncMock(return_value=["sharkiq_v2", "sharkiq_v1"]),
        ) as rest_mappings,
        patch(
            "custom_components.shark_local.list_mqtt_mappings",
            AsyncMock(return_value=["sharkiq_v1"]),
        ) as mqtt_mappings,
        patch.object(hass, "async_add_executor_job", executor),
        patch.object(
            hass.config_entries,
            "async_reload",
            AsyncMock(),
        ),
    ):
        assert await async_reprobe_entry(hass, mock_entry.entry_id) is fake_probe

    rest_mappings.assert_awaited_once()
    mqtt_mappings.assert_awaited_once()
    executor.assert_awaited_once_with(
        _build_reprobe_client,
        mock_entry.data["host"],
        ["sharkiq_v2", "sharkiq_v1"],
        ["sharkiq_v1"],
    )
