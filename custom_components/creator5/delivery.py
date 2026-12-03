"""Optional alert delivery to one destination chosen in the options; off by default.

Every alert is still fired as `creator5_event`, so custom automations keep working
whether or not a destination is chosen here.
"""

import logging
import re

import probatio as vol
from homeassistant.exceptions import HomeAssistantError

_LOGGER = logging.getLogger(__name__)

OFF = ""
PANEL = "persistent_notification"
MOBILE = re.compile(r"notify\.mobile_app_[a-z0-9_]{1,200}")


def valid_target(value):
    return isinstance(value, str) and (value in (OFF, PANEL) or MOBILE.fullmatch(value) is not None)


def available_targets(hass):
    """Destinations offered in the options: the notification panel and each phone app."""
    targets = {PANEL: "Home Assistant notifications"}
    for service in sorted(hass.services.async_services_for_domain("notify")):
        if service.startswith("mobile_app_"):
            name = service.removeprefix("mobile_app_").replace("_", " ")
            targets[f"notify.{service}"] = f"Phone: {name}"
    return targets


def _call(entry, target, kind, message, image):
    """Service domain, name and data for one alert."""
    if target == PANEL:
        if image:
            # The notification panel cannot load authenticated media; point to it.
            message += " A camera picture was saved in Media → creator5."
        return (
            "persistent_notification",
            "create",
            {
                "title": entry.title,
                "message": message,
                # A repeat of the same alert replaces the previous one.
                "notification_id": f"creator5_{entry.entry_id}_{kind}",
            },
        )
    data = {"title": entry.title, "message": message}
    if image:
        # Android reads `image`; iOS reads `attachment`. Both fetch the media path
        # with the app's own Home Assistant login.
        data["data"] = {"image": image, "attachment": {"url": image, "content-type": "jpeg"}}
    return "notify", target.removeprefix("notify."), data


def wants(options, kind):
    return bool(options["notify_target"]) and kind in options["notify_kinds"]


async def async_deliver(hass, entry, options, kind, message, image):
    """Send one alert; a missing or failing destination is logged, never retried."""
    domain, service, data = _call(entry, options["notify_target"], kind, message, image)
    if not hass.services.has_service(domain, service):
        _LOGGER.warning(
            "Creator 5 alert not sent: %s.%s is not available. Choose another destination "
            "under Configure → Notifications",
            domain,
            service,
        )
        return
    try:
        await hass.services.async_call(domain, service, data, blocking=True)
    except (HomeAssistantError, vol.Invalid) as err:
        _LOGGER.warning("Creator 5 alert could not be sent to %s.%s: %s", domain, service, err)
