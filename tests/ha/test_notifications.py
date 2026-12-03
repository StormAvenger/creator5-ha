"""Notification delivery chosen in the options: off by default, one destination."""

import logging
from unittest.mock import patch

import pytest
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.creator5.const import DOMAIN
from custom_components.creator5.creator5py import PrinterStatus
from custom_components.creator5.diagnostics import async_get_config_entry_diagnostics
from custom_components.creator5.settings import validated_options

DATA = {"host": "10.0.0.42", "serial_number": "SYNTHETIC-SN", "check_code": "synthetic-code"}
BASE = {"status": "ready", "model": "Creator 5 Pro", "errorCode": ""}
PHONE = "notify.mobile_app_synthetic_phone"


@pytest.fixture
def printer():
    state = dict(BASE)

    async def get_status():
        return PrinterStatus(dict(state))

    with (
        patch("custom_components.creator5.Creator5Client.get_status", side_effect=get_status),
        patch(
            "custom_components.creator5.Creator5Client._request",
            side_effect=AssertionError("Test attempted printer I/O"),
        ),
    ):
        yield state


@pytest.fixture
def received(hass):
    """Record calls to a synthetic phone and to the notification panel."""
    calls = {"phone": [], "panel": [], "events": []}
    hass.services.async_register(
        "notify", "mobile_app_synthetic_phone", lambda call: calls["phone"].append(call.data)
    )
    hass.services.async_register(
        "persistent_notification", "create", lambda call: calls["panel"].append(call.data)
    )
    hass.bus.async_listen("creator5_event", lambda event: calls["events"].append(event.data))
    return calls


async def setup(hass, options=None):
    entry = MockConfigEntry(
        domain=DOMAIN, data=DATA, options=options or {}, minor_version=2, title="Demo printer"
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def poll(hass, entry, state, **fields):
    state.update(fields)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done(wait_background_tasks=True)


async def finish_print(hass, entry, state):
    await poll(hass, entry, state, status="printing", printFileName="a.3mf", printDuration=60)
    await poll(hass, entry, state, status="completed")


async def test_notifications_are_off_by_default(hass, printer, received):
    entry = await setup(hass)
    assert entry.runtime_data.options["notify_target"] == ""
    await finish_print(hass, entry, printer)
    # The event still fires for custom automations; nothing is delivered.
    assert [event["kind"] for event in received["events"]] == ["completed"]
    assert received["phone"] == [] and received["panel"] == []
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_phone_gets_only_the_selected_alerts(hass, printer, received):
    entry = await setup(hass, {"notify_target": PHONE, "notify_kinds": ["error"]})
    await finish_print(hass, entry, printer)
    assert received["events"] and received["phone"] == []
    await poll(hass, entry, printer, status="error", errorCode="E0001")
    assert len(received["phone"]) == 1
    sent = received["phone"][0]
    assert sent["title"] == "Demo printer"
    assert sent["message"].startswith("E0001")
    assert "data" not in sent  # no picture attached
    assert received["panel"] == []
    report = await async_get_config_entry_diagnostics(hass, entry)
    assert report["notifications"] == "phone"
    assert "synthetic" not in str(report["notifications"])
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_panel_alert_replaces_its_previous_copy_and_mentions_picture(hass, printer, received):
    entry = await setup(
        hass, {"notify_target": "persistent_notification", "notify_kinds": ["completed"]}
    )
    await finish_print(hass, entry, printer)
    assert received["panel"] == [
        {
            "title": "Demo printer",
            "message": "Printer reports the print completed.",
            "notification_id": f"creator5_{entry.entry_id}_completed",
        }
    ]
    assert received["phone"] == []
    received["panel"].clear()
    image = f"/media/local/creator5/{entry.entry_id}/20261202-120000-completed.jpg"
    entry.runtime_data.alerts._fire("completed", "Done.", image)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert received["panel"][0]["message"] == (
        "Done. A camera picture was saved in Media → creator5."
    )
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_phone_alert_attaches_the_picture(hass, printer, received):
    entry = await setup(hass, {"notify_target": PHONE, "notify_kinds": ["completed"]})
    image = f"/media/local/creator5/{entry.entry_id}/20261202-120000-completed.jpg"
    entry.runtime_data.alerts._fire("completed", "Done.", image)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert received["phone"] == [
        {
            "title": "Demo printer",
            "message": "Done.",
            "data": {"image": image, "attachment": {"url": image, "content-type": "jpeg"}},
        }
    ]
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_missing_phone_is_logged_not_fatal(hass, printer, caplog):
    entry = await setup(
        hass, {"notify_target": "notify.mobile_app_removed_phone", "notify_kinds": ["completed"]}
    )
    with caplog.at_level(logging.WARNING):
        await finish_print(hass, entry, printer)
    assert "notify.mobile_app_removed_phone is not available" in caplog.text
    assert entry.runtime_data.data.state == "completed"
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize(
    "options",
    [
        {"notify_target": "light.turn_on"},
        {"notify_target": "notify.notify"},
        {"notify_target": "notify.mobile_app_Phone"},
        {"notify_target": None},
        {"notify_kinds": ["completed", "layer_changed"]},
        {"notify_kinds": "completed"},
        {"notify_kinds": [["completed"]]},
    ],
)
def test_invalid_notification_options_are_rejected(options):
    with pytest.raises(ValueError):
        validated_options(options, DATA["host"])


def test_notification_kinds_are_stored_in_order_without_duplicates():
    options = validated_options({"notify_kinds": ["error", "completed", "error"]}, DATA["host"])
    assert options["notify_kinds"] == ["completed", "error"]
    assert validated_options({}, DATA["host"])["notify_kinds"] == [
        "completed",
        "bed_cooled",
        "error",
        "offline",
    ]


async def test_options_form_offers_phones_and_changes_apply_without_reload(
    hass, printer, received, sectioned
):
    entry = await setup(hass)
    original = entry.runtime_data
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    target = flow["data_schema"].schema["notifications"].schema.schema
    selector = next(value for key, value in target.items() if str(key) == "notify_target")
    offered = {option["value"]: option["label"] for option in selector.config["options"]}
    assert offered == {
        "": "Off (no notifications)",
        "persistent_notification": "Home Assistant notifications",
        PHONE: "Phone: synthetic phone",
    }
    result = await hass.config_entries.options.async_configure(
        flow["flow_id"],
        user_input=sectioned(flow, notify_target=PHONE, notify_kinds=["completed"]),
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    # Only notification choices changed, so monitoring was not restarted.
    assert entry.runtime_data is original
    await finish_print(hass, entry, printer)
    assert len(received["phone"]) == 1
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_unavailable_saved_phone_stays_visible_in_the_form(hass, printer):
    entry = await setup(hass, {"notify_target": "notify.mobile_app_old_phone"})
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    fields = flow["data_schema"].schema["notifications"].schema.schema
    selector = next(value for key, value in fields.items() if str(key) == "notify_target")
    labels = {option["value"]: option["label"] for option in selector.config["options"]}
    assert labels["notify.mobile_app_old_phone"].endswith("(not available)")
    assert await hass.config_entries.async_unload(entry.entry_id)
