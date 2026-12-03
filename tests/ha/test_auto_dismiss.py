"""Optional automatic dismissal of the print-complete screen."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.creator5.const import DOMAIN
from custom_components.creator5.creator5py import PrinterError, PrinterStatus
from custom_components.creator5.creator5py.client import ControlError
from custom_components.creator5.diagnostics import async_get_config_entry_diagnostics
from custom_components.creator5.settings import validated_options

DATA = {"host": "10.0.0.42", "serial_number": "SYNTHETIC-SN", "check_code": "synthetic-code"}
BASE = {"status": "ready", "model": "Creator 5 Pro", "errorCode": ""}
ENABLED = {"auto_dismiss_completion": True, "auto_dismiss_minutes": 5}


@pytest.fixture
def printer():
    state = dict(BASE)

    async def get_status():
        return PrinterStatus(dict(state))

    async def dismiss():
        state["status"] = "ready"
        return PrinterStatus(dict(state))

    with (
        patch("custom_components.creator5.Creator5Client.get_status", side_effect=get_status),
        patch(
            "custom_components.creator5.Creator5Client.dismiss_completion", side_effect=dismiss
        ) as dismiss_mock,
    ):
        yield state, dismiss_mock


async def setup(hass, options):
    entry = MockConfigEntry(domain=DOMAIN, data=DATA, options=options, minor_version=2)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def poll(hass, entry, state, **fields):
    state.update(fields)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done(wait_background_tasks=True)


async def wait(hass, freezer, seconds):
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass, datetime.now(UTC))
    await hass.async_block_till_done(wait_background_tasks=True)


async def finish_print(hass, entry, state):
    await poll(hass, entry, state, status="printing", printFileName="a.3mf", printDuration=60)
    await poll(hass, entry, state, status="completed")


async def test_dismisses_once_after_the_configured_delay(hass, freezer, printer):
    state, dismiss = printer
    entry = await setup(hass, ENABLED)
    await finish_print(hass, entry, state)
    await wait(hass, freezer, 5 * 60 - 2)
    dismiss.assert_not_awaited()
    await wait(hass, freezer, 3)
    dismiss.assert_awaited_once()
    assert entry.runtime_data.data.state == "ready"
    await wait(hass, freezer, 60 * 60)
    dismiss.assert_awaited_once()
    report = await async_get_config_entry_diagnostics(hass, entry)
    assert "auto_dismiss_completion" in report["control_scope"]
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_off_by_default_never_dismisses(hass, freezer, printer):
    state, dismiss = printer
    entry = await setup(hass, {})
    await finish_print(hass, entry, state)
    await wait(hass, freezer, 6 * 60 * 60)
    dismiss.assert_not_awaited()
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize(
    "fields",
    [
        {"status": "ready"},  # someone pressed the button on the printer
        {"status": "printing", "printFileName": "b.3mf", "printDuration": 0},  # new job
    ],
)
async def test_leaving_the_completed_screen_cancels_the_countdown(hass, freezer, printer, fields):
    state, dismiss = printer
    entry = await setup(hass, ENABLED)
    await finish_print(hass, entry, state)
    await wait(hass, freezer, 60)
    await poll(hass, entry, state, **fields)
    await wait(hass, freezer, 60 * 60)
    dismiss.assert_not_awaited()
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_failure_is_not_retried_for_the_same_completion(hass, freezer, printer):
    state, dismiss = printer
    working = dismiss.side_effect
    dismiss.side_effect = ControlError("request", "Control request failed; outcome unconfirmed")
    entry = await setup(hass, ENABLED)
    await finish_print(hass, entry, state)
    await wait(hass, freezer, 5 * 60 + 1)
    dismiss.assert_awaited_once()
    for _ in range(5):
        await poll(hass, entry, state)  # still on the completed screen
        await wait(hass, freezer, 10 * 60)
    dismiss.assert_awaited_once()
    # The next completion gets its own single attempt.
    dismiss.side_effect = working
    await poll(hass, entry, state, status="ready")
    await finish_print(hass, entry, state)
    await wait(hass, freezer, 5 * 60 + 1)
    assert dismiss.await_count == 2
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_offline_at_due_time_sends_nothing_and_restarts_countdown(hass, freezer, printer):
    state, dismiss = printer
    entry = await setup(hass, ENABLED)
    await finish_print(hass, entry, state)
    with patch(
        "custom_components.creator5.Creator5Client.get_status",
        new=AsyncMock(side_effect=PrinterError("Off")),
    ):
        for _ in range(3):
            await entry.runtime_data.async_refresh()
        await wait(hass, freezer, 5 * 60 + 1)
    dismiss.assert_not_awaited()
    await poll(hass, entry, state)  # back online, still completed
    await wait(hass, freezer, 5 * 60 + 1)
    dismiss.assert_awaited_once()
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_completed_screen_seen_at_startup_is_dismissed_after_delay(hass, freezer, printer):
    state, dismiss = printer
    state["status"] = "completed"
    entry = await setup(hass, ENABLED)
    await wait(hass, freezer, 5 * 60 + 1)
    dismiss.assert_awaited_once()
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize(
    "options",
    [
        {"auto_dismiss_minutes": 0},
        {"auto_dismiss_minutes": 241},
        {"auto_dismiss_minutes": 2.5},
        {"auto_dismiss_completion": "yes"},
    ],
)
def test_invalid_auto_dismiss_options(options):
    with pytest.raises(ValueError):
        validated_options(options, DATA["host"])


SWITCH = "switch.creator_5_auto_clear_bed"
DELAY = "number.creator_5_auto_clear_bed_delay"


async def test_toggle_and_delay_entities_save_options_without_reload(hass, freezer, printer):
    state, dismiss = printer
    entry = await setup(hass, {})
    original = entry.runtime_data
    assert hass.states.get(SWITCH).state == "off"
    assert hass.states.get(DELAY).state == "10"
    await hass.services.async_call(
        "number", "set_value", {"entity_id": DELAY, "value": 3}, blocking=True
    )
    await hass.services.async_call("switch", "turn_on", {"entity_id": SWITCH}, blocking=True)
    await hass.async_block_till_done()
    assert entry.options["auto_dismiss_completion"] is True
    assert entry.options["auto_dismiss_minutes"] == 3
    assert hass.states.get(SWITCH).state == "on"
    assert hass.states.get(DELAY).state == "3"
    # Applied in place: monitoring was not restarted and no command was sent.
    assert entry.runtime_data is original
    dismiss.assert_not_awaited()
    await finish_print(hass, entry, state)
    await wait(hass, freezer, 3 * 60 + 1)
    dismiss.assert_awaited_once()
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_switching_on_while_completed_counts_from_then(hass, freezer, printer):
    state, dismiss = printer
    entry = await setup(hass, {"auto_dismiss_minutes": 2})
    await finish_print(hass, entry, state)
    await wait(hass, freezer, 30 * 60)
    dismiss.assert_not_awaited()
    await hass.services.async_call("switch", "turn_on", {"entity_id": SWITCH}, blocking=True)
    await hass.async_block_till_done()
    await wait(hass, freezer, 2 * 60 - 2)
    dismiss.assert_not_awaited()
    await wait(hass, freezer, 3)
    dismiss.assert_awaited_once()
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_changing_delay_mid_countdown_keeps_its_start(hass, freezer, printer):
    state, dismiss = printer
    entry = await setup(hass, {**ENABLED, "auto_dismiss_minutes": 10})
    await finish_print(hass, entry, state)
    await wait(hass, freezer, 3 * 60)
    await hass.services.async_call(
        "number", "set_value", {"entity_id": DELAY, "value": 5}, blocking=True
    )
    await hass.async_block_till_done()
    await wait(hass, freezer, 2 * 60 - 2)
    dismiss.assert_not_awaited()
    await wait(hass, freezer, 3)
    dismiss.assert_awaited_once()
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_switching_off_mid_countdown_cancels_it(hass, freezer, printer):
    state, dismiss = printer
    entry = await setup(hass, ENABLED)
    await finish_print(hass, entry, state)
    await hass.services.async_call("switch", "turn_off", {"entity_id": SWITCH}, blocking=True)
    await hass.async_block_till_done()
    await wait(hass, freezer, 60 * 60)
    dismiss.assert_not_awaited()
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_settings_stay_usable_while_the_printer_is_off(hass, printer):
    state, _dismiss = printer
    entry = await setup(hass, {})
    with patch(
        "custom_components.creator5.Creator5Client.get_status",
        side_effect=PrinterError("offline"),
    ):
        for _ in range(4):
            await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
    assert hass.states.get("sensor.creator_5_state").state == "unavailable"
    assert hass.states.get(SWITCH).state == "off"
    await hass.services.async_call("switch", "turn_on", {"entity_id": SWITCH}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(SWITCH).state == "on"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_delay_rejects_fractional_minutes(hass, printer):
    from homeassistant.exceptions import HomeAssistantError

    entry = await setup(hass, {})
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            "number", "set_value", {"entity_id": DELAY, "value": 2.5}, blocking=True
        )
    assert entry.options.get("auto_dismiss_minutes", 10) == 10
    assert await hass.config_entries.async_unload(entry.entry_id)
