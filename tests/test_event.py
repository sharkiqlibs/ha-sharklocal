"""Tests for Shark Local event entity."""

# ruff: noqa: SLF001

from unittest.mock import Mock, patch

from sharklocal import VacuumEvent

from custom_components.shark_local.coordinator import SharkLocal, SharkLocalCoordinator
from custom_components.shark_local.event import (
    SharkVacuumEventEntity,
    async_setup_entry,
)


async def test_event_entity_exposes_latest_event(hass, mock_entry, fake_client) -> None:
    """Create and update event entity from coordinator events."""
    mock_entry.add_to_hass(hass)
    with patch(
        "custom_components.shark_local._build_runtime_client",
        return_value=fake_client,
    ):
        assert await hass.config_entries.async_setup(mock_entry.entry_id)
        await hass.async_block_till_done()
        await mock_entry.runtime_data.coordinator.async_request_refresh()
        await hass.async_block_till_done()

    event_ids = {state.entity_id for state in hass.states.async_all("event")}
    state = next(
        (
            hass.states.get(state_id)
            for state_id in event_ids
            if state_id.endswith("_vacuum_event")
        ),
        hass.states.get("event.vacuum_event"),
    )
    assert state is not None
    assert state.attributes["event_type"] == "status_water_tank_removed"
    assert state.attributes["label"] == "Tank or dustbin removed"


async def test_event_setup_skips_unsupported_action(hass, mock_entry) -> None:
    """Do not add an event entity when event retrieval is unavailable."""
    mock_entry.runtime_data = type(
        "Runtime",
        (),
        {"coordinator": type("Coordinator", (), {"actions": set()})()},
    )()
    add_entities = Mock()

    await async_setup_entry(hass, mock_entry, add_entities)

    add_entities.assert_not_called()


def test_event_entity_processes_new_and_duplicate_events(
    hass, mock_entry, fake_client, fake_status
) -> None:
    """Track event types and trigger each distinct event once."""
    coordinator = SharkLocalCoordinator(hass, "192.168.1.50", fake_client)
    known = fake_client.get_events.return_value[0]
    unknown = VacuumEvent(
        id=2,
        type="status_custom",
        type_id=8,
        timestamp={"sec": 3},
        current_status="idle",
        source_type="robot",
    )
    coordinator.async_set_updated_data(
        SharkLocal(
            status=fake_status,
            device_info=None,
            wifi=None,
            events=[known, unknown],
        )
    )
    entity = SharkVacuumEventEntity(coordinator, mock_entry, "device-id")
    entity._trigger_event = Mock()

    entity._process_new_events()
    entity._process_new_events()

    assert entity.event_types == ["status_water_tank_removed", "status_custom"]
    assert entity._trigger_event.call_count == 2
    assert entity._trigger_event.call_args_list[0].args[1]["label"]
    assert "label" not in entity._trigger_event.call_args_list[1].args[1]
