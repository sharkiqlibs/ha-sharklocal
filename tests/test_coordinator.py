"""Tests for Shark Local coordinator behavior."""

from custom_components.shark_local.coordinator import SharkLocalCoordinator


async def test_coordinator_first_refresh(hass, fake_client) -> None:
    """Fetch normalized state on first refresh."""
    coordinator = SharkLocalCoordinator(hass, "192.168.1.50", fake_client)
    await coordinator.async_refresh()

    assert coordinator.data.status.battery_level == 92
    assert coordinator.data.wifi is not None
    assert coordinator.data.events


async def test_coordinator_deduplicates_events(hass, fake_client) -> None:
    """Deduplicate events by id, type, and timestamp."""
    coordinator = SharkLocalCoordinator(hass, "192.168.1.50", fake_client)
    await coordinator.async_refresh()
    before = len(coordinator.data.events)
    await coordinator.async_request_refresh()
    assert len(coordinator.data.events) == before
