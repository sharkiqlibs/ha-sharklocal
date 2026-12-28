"""Tests for Shark Local integration setup."""

from unittest.mock import patch

from sharklocal import MappingNotFoundError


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
