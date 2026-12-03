"""Troubleshooting from cached readings only; never request printer data."""

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .settings import CONTROL_GROUPS


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Exclude config, raw payloads, free-form strings and identifiers by design."""
    coordinator = getattr(entry, "runtime_data", None)
    status = coordinator.data if coordinator is not None else None
    return {
        "read_only": False,
        "control_scope": ["chamber_light"]
        + [
            group
            for group in (*CONTROL_GROUPS, "file_controls", "auto_dismiss_completion")
            if entry.options.get(group) is True
        ],
        # Destination type only; phone names are never exported.
        "notifications": (
            "off"
            if not entry.options.get("notify_target")
            else "panel"
            if entry.options["notify_target"] == "persistent_notification"
            else "phone"
        ),
        "last_control_failure_stage": (
            coordinator.last_control_failure_stage if coordinator is not None else None
        ),
        "last_update_success": (
            coordinator.last_update_success if coordinator is not None else None
        ),
        "poll_seconds": coordinator.normal_interval.total_seconds()
        if coordinator is not None
        else None,
        "current_poll_seconds": coordinator.update_interval.total_seconds()
        if coordinator is not None
        else None,
        "consecutive_failures": (
            coordinator.consecutive_failures if coordinator is not None else None
        ),
        "last_successful_update": (
            coordinator.last_successful_update.isoformat()
            if coordinator is not None and coordinator.last_successful_update is not None
            else None
        ),
        "cached_readings": (
            {
                "progress_percent": status.progress_percent,
                "bed_c": status.number("platTemp"),
                "chamber_c": status.number("chamberTemp"),
                "remaining_seconds": status.nonnegative("estimatedTime")
                if status.state in ("printing", "paused", "pause")
                else None,
                "tool_temperatures_c": [status.nozzle_temperature(i) for i in range(4)],
                "tool_targets_c": [status.nozzle_temperature(i, target=True) for i in range(4)],
            }
            if status is not None
            else None
        ),
    }
