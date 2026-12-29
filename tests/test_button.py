"""Tests for Shark Local buttons."""

from unittest.mock import Mock, patch

from custom_components.shark_local.button import async_setup_entry


async def test_explore_and_reprobe_buttons(hass, mock_entry, fake_client) -> None:
    """Create buttons and execute explore press."""
    mock_entry.add_to_hass(hass)
    with (
        patch(
            "custom_components.shark_local._build_runtime_client",
            return_value=fake_client,
        ),
        patch(
            "custom_components.shark_local.button.async_reprobe_entry"
        ) as reprobe_mock,
    ):
        assert await hass.config_entries.async_setup(mock_entry.entry_id)
        await hass.async_block_till_done()

        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": "button.explore"},
            blocking=True,
        )
        fake_client.explore.assert_awaited()

        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": "button.re_probe"},
            blocking=True,
        )
        reprobe_mock.assert_awaited_once()


async def test_button_setup_without_explore_action(hass, mock_entry) -> None:
    """Add only the re-probe button when exploration is unsupported."""
    mock_entry.runtime_data = type(
        "Runtime",
        (),
        {
            "coordinator": type("Coordinator", (), {"actions": set()})(),
            "device_unique_id": "device-id",
        },
    )()
    add_entities = Mock()

    await async_setup_entry(hass, mock_entry, add_entities)

    assert len(add_entities.call_args.args[0]) == 1
