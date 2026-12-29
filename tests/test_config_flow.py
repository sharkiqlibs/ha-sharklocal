"""Tests for Shark Local config flow."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest
from sharklocal import (
    ActionNotSupportedError,
    ConnectError,
    MappingNotFoundError,
    SharklocalError,
)

from custom_components.shark_local.config_flow import (
    SharkLocalConfigFlow,
    _async_probe_host,
    _async_sanitized_diagnostics,
    _build_probe_client,
    _build_unique_id,
    _is_valid_host,
)
from custom_components.shark_local.const import (
    CONF_MQTT_MAPPING,
    CONF_REPROBE,
    CONF_REST_MAPPING,
    DOMAIN,
)
from homeassistant import config_entries
from homeassistant.const import CONF_HOST


@pytest.fixture(autouse=True)
def mock_runtime_client(fake_client):
    """Keep config-entry setup mocked for config-flow tests."""
    with patch(
        "custom_components.shark_local._build_runtime_client",
        return_value=fake_client,
    ):
        yield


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
            AsyncMock(return_value=["sharkiq_v2", "sharkiq_v1"]),
        ),
        patch(
            "custom_components.shark_local.config_flow.list_mqtt_mappings",
            AsyncMock(return_value=["sharkiq_v1"]),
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


async def test_user_flow_accepts_hostname(hass, fake_probe, fake_client) -> None:
    """Accept local DNS hostnames."""
    fake_client.probe.return_value = fake_probe
    with patch(
        "custom_components.shark_local.config_flow.VacuumClient",
        return_value=fake_client,
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_USER},
            data={CONF_HOST: "vacuum-example.lan"},
        )

    assert result["type"] == "create_entry"
    assert result["data"]["host"] == "vacuum-example.lan"


async def test_user_flow_mqtt_only_probe_succeeds(hass, fake_client) -> None:
    """Allow setup when only MQTT mapping is reachable."""
    fake_client.probe.return_value = SimpleNamespace(
        is_connected=True,
        rest_mapping=None,
        mqtt_mapping="sharkiq_v1",
    )
    with patch(
        "custom_components.shark_local.config_flow.VacuumClient",
        return_value=fake_client,
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_USER},
            data={CONF_HOST: "192.168.1.50"},
        )

    assert result["type"] == "create_entry"
    assert result["data"]["rest_mapping"] is None
    assert result["data"]["mqtt_mapping"] == "sharkiq_v1"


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
            AsyncMock(return_value=["sharkiq_v2"]),
        ),
        patch(
            "custom_components.shark_local.config_flow.list_mqtt_mappings",
            AsyncMock(return_value=["sharkiq_v1"]),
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


async def test_user_flow_shows_initial_form(hass) -> None:
    """Show an unsubmitted setup form."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_USER},
    )

    assert result["type"] == "form"
    assert result["errors"] == {}


@pytest.mark.parametrize("error", [ConnectError("offline"), SharklocalError("bad")])
async def test_user_flow_handles_probe_errors(hass, error) -> None:
    """Show a connect error when probing raises."""
    with patch(
        "custom_components.shark_local.config_flow._async_probe_host",
        AsyncMock(side_effect=error),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_USER},
            data={CONF_HOST: "192.168.1.50"},
        )

    assert result["errors"] == {"base": "cannot_connect"}


async def test_user_flow_falls_back_to_host_unique_id(
    hass, fake_probe, fake_client
) -> None:
    """Use the host when probe metadata has no MAC address."""
    fake_client.probe.return_value = fake_probe
    fake_client.supported_actions = Mock(return_value={"get_robot_id"})
    fake_client.get_device_info.return_value = None

    with patch(
        "custom_components.shark_local.config_flow.VacuumClient",
        return_value=fake_client,
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_USER},
            data={CONF_HOST: "192.168.1.50"},
        )

    assert result["type"] == "create_entry"
    assert result["result"].unique_id == "host-192.168.1.50"


async def test_reconfigure_updates_host_without_probe(hass, mock_entry) -> None:
    """Update only the host when mapping reprobe is disabled."""
    mock_entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={
            "source": config_entries.SOURCE_RECONFIGURE,
            "entry_id": mock_entry.entry_id,
        },
        data={CONF_HOST: "192.168.1.51", CONF_REPROBE: False},
    )

    assert result["type"] == "abort"
    assert mock_entry.data[CONF_HOST] == "192.168.1.51"
    assert mock_entry.data[CONF_REST_MAPPING] == "sharkiq_v2"


async def test_reconfigure_shows_form_and_rejects_host(hass, mock_entry) -> None:
    """Show the reconfigure form and reject malformed hosts."""
    mock_entry.add_to_hass(hass)
    context = {
        "source": config_entries.SOURCE_RECONFIGURE,
        "entry_id": mock_entry.entry_id,
    }

    with patch.object(
        SharkLocalConfigFlow,
        "add_suggested_values_to_schema",
        lambda self, schema, suggested: schema,
    ):
        initial = await hass.config_entries.flow.async_init(DOMAIN, context=context)
        invalid = await hass.config_entries.flow.async_init(
            DOMAIN,
            context=context,
            data={CONF_HOST: "bad host"},
        )

    assert initial["type"] == "form"
    assert invalid["errors"] == {"base": "invalid_host"}


@pytest.mark.parametrize(
    ("side_effect", "connected"),
    [
        (ConnectError("offline"), None),
        (SharklocalError("failed"), None),
        (None, False),
        (None, True),
    ],
)
async def test_reconfigure_reprobe_outcomes(
    hass, mock_entry, fake_probe, side_effect, connected
) -> None:
    """Handle failed, disconnected, and successful re-probes."""
    mock_entry.add_to_hass(hass)
    if connected is False:
        fake_probe.rest_mapping = None
        fake_probe.mqtt_mapping = None
    result_probe = (fake_probe, None, None)

    with (
        patch(
            "custom_components.shark_local.config_flow._async_probe_host",
            AsyncMock(side_effect=side_effect, return_value=result_probe),
        ),
        patch.object(
            SharkLocalConfigFlow,
            "add_suggested_values_to_schema",
            lambda self, schema, suggested: schema,
        ),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={
                "source": config_entries.SOURCE_RECONFIGURE,
                "entry_id": mock_entry.entry_id,
            },
            data={CONF_HOST: "192.168.1.51", CONF_REPROBE: True},
        )

    if connected:
        assert result["type"] == "abort"
        assert mock_entry.data[CONF_REST_MAPPING] == fake_probe.rest_mapping
        assert mock_entry.data[CONF_MQTT_MAPPING] == fake_probe.mqtt_mapping
    else:
        assert result["errors"] == {"base": "cannot_connect"}


async def test_probe_host_returns_disconnected_probe(
    hass, fake_probe, fake_client
) -> None:
    """Stop after a disconnected probe and always close the client."""
    fake_probe.rest_mapping = None
    fake_probe.mqtt_mapping = None
    fake_client.probe.return_value = fake_probe

    with patch(
        "custom_components.shark_local.config_flow.VacuumClient",
        return_value=fake_client,
    ):
        probe, device_info, wifi = await _async_probe_host(hass, "192.168.1.50")

    assert probe is fake_probe
    assert device_info is wifi is None
    fake_client.close.assert_awaited_once()


async def test_probe_host_without_optional_actions(
    hass, fake_probe, fake_client
) -> None:
    """Return a connected probe when no optional metadata is available."""
    fake_client.probe.return_value = fake_probe
    fake_client.supported_actions = Mock(return_value=set())

    with patch(
        "custom_components.shark_local.config_flow.VacuumClient",
        return_value=fake_client,
    ):
        probe, device_info, wifi = await _async_probe_host(hass, "192.168.1.50")

    assert probe is fake_probe
    assert device_info is wifi is None


@pytest.mark.parametrize(
    "missing_action",
    ["get_robot_id", "get_wifi_status"],
)
async def test_probe_host_ignores_unsupported_details(
    hass, fake_probe, fake_client, missing_action
) -> None:
    """Continue when one optional metadata action is unsupported."""
    fake_client.probe.return_value = fake_probe
    fake_client.supported_actions = Mock(
        return_value={"get_robot_id", "get_wifi_status"}
    )
    getattr(
        fake_client,
        "get_device_info" if missing_action == "get_robot_id" else "get_wifi_status",
    ).side_effect = ActionNotSupportedError("unsupported")

    with patch(
        "custom_components.shark_local.config_flow.VacuumClient",
        return_value=fake_client,
    ):
        probe, device_info, wifi = await _async_probe_host(hass, "192.168.1.50")

    assert probe is fake_probe
    if missing_action == "get_robot_id":
        assert device_info is None
        assert wifi is not None
    else:
        assert device_info is not None
        assert wifi is None


@pytest.mark.parametrize(
    ("mac_address", "host", "expected"),
    [
        ("AA:BB:CC:DD:EE:FF", "example.invalid", "mac-aa:bb:cc:dd:ee:ff"),
        (None, "example.invalid", "host-example.invalid"),
        (None, "vacuum-example.lan", "host-vacuum-example.lan"),
    ],
)
def test_unique_id_helpers(mac_address, host, expected) -> None:
    """Build stable unique IDs and validate host inputs."""
    assert _build_unique_id(host, mac_address) == expected
    assert _is_valid_host("192.168.1.50")
    assert _is_valid_host("example.invalid")
    assert _is_valid_host("vacuum-example.lan")
    assert not _is_valid_host("bad host")
    assert not _is_valid_host("-badhost")


@pytest.mark.parametrize(
    "error",
    [
        ConnectError("offline"),
        MappingNotFoundError("missing"),
        SharklocalError("failed"),
    ],
)
async def test_diagnostics_handles_library_errors(error) -> None:
    """Return a sanitized diagnostic failure message."""
    with patch(
        "custom_components.shark_local.config_flow.run_test_logic",
        AsyncMock(side_effect=error),
    ):
        report = await _async_sanitized_diagnostics("192.168.1.50")

    assert report == f"Diagnostic generation failed: {error}"


async def test_diagnostics_redacts_host_and_other_ips() -> None:
    """Redact the configured host and all embedded addresses."""
    with patch(
        "custom_components.shark_local.config_flow.run_test_logic",
        AsyncMock(
            return_value={
                "host": "192.168.1.50",
                "gateway": "10.0.0.1",
            }
        ),
    ):
        report = await _async_sanitized_diagnostics("192.168.1.50")

    assert "<redacted-host>" in report
    assert "<redacted-ip>" in report
    assert "192.168.1.50" not in report


async def test_probe_host_builds_client_in_executor(
    hass, fake_probe, fake_client
) -> None:
    """Create the client in the executor before async probing."""
    fake_client.probe.return_value = fake_probe
    executor = AsyncMock(return_value=fake_client)

    with patch.object(hass, "async_add_executor_job", executor):
        probe, _, _ = await _async_probe_host(
            hass,
            "192.168.1.50",
            rest_mappings=["sharkiq_v2"],
            mqtt_mappings=["sharkiq_v1"],
        )

    assert probe is fake_probe
    executor.assert_awaited_once_with(
        _build_probe_client,
        "192.168.1.50",
        ["sharkiq_v2"],
        ["sharkiq_v1"],
    )


async def test_mapping_lists_are_cached_within_one_flow(
    hass, fake_probe, fake_client
) -> None:
    """Cache mapping discovery across retries in the same flow."""
    fake_client.probe.side_effect = [
        SimpleNamespace(is_connected=False, rest_mapping=None, mqtt_mapping=None),
        fake_probe,
    ]

    with (
        patch(
            "custom_components.shark_local.config_flow.VacuumClient",
            return_value=fake_client,
        ),
        patch(
            "custom_components.shark_local.config_flow.list_rest_mappings",
            AsyncMock(return_value=["sharkiq_v2", "sharkiq_v1"]),
        ) as rest_mappings,
        patch(
            "custom_components.shark_local.config_flow.list_mqtt_mappings",
            AsyncMock(return_value=["sharkiq_v1"]),
        ) as mqtt_mappings,
        patch(
            "custom_components.shark_local.config_flow._async_sanitized_diagnostics",
            AsyncMock(return_value="diagnostics"),
        ),
    ):
        initial = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_USER},
        )
        flow_id = initial["flow_id"]
        first = await hass.config_entries.flow.async_configure(
            flow_id,
            user_input={CONF_HOST: "192.168.1.50"},
        )
        second = await hass.config_entries.flow.async_configure(
            flow_id,
            user_input={CONF_HOST: "192.168.1.50"},
        )

    assert first["type"] == "form"
    assert first["errors"] == {"base": "cannot_connect"}
    assert second["type"] == "create_entry"
    rest_mappings.assert_awaited_once()
    mqtt_mappings.assert_awaited_once()
