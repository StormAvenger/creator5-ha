"""Auto-clear setting, and opt-in auto-shutdown configuration (never powers off directly)."""

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory

from .const import CONF_SERIAL
from .control import Creator5Control
from .entity import Creator5Setting


async def async_setup_entry(hass, entry, async_add_entities):
    c, serial = entry.runtime_data, entry.data[CONF_SERIAL]
    entities = [Creator5AutoClear(c, serial)]
    if c.options["printer_controls"]:
        entities.append(Creator5Shutdown(c, serial))
    async_add_entities(entities)


class Creator5AutoClear(Creator5Setting, SwitchEntity):
    """The auto-clear option as a toggle; changing it sends no printer command."""

    _attr_icon = "mdi:timer-check-outline"

    def __init__(self, coordinator, serial):
        super().__init__(coordinator, serial, "auto_clear", "Auto-clear bed")

    @property
    def is_on(self):
        return self.coordinator.options["auto_dismiss_completion"]

    async def async_turn_on(self, **kwargs):
        self._save("auto_dismiss_completion", True)

    async def async_turn_off(self, **kwargs):
        self._save("auto_dismiss_completion", False)


class Creator5Shutdown(Creator5Control, SwitchEntity):
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator, serial):
        super().__init__(
            coordinator,
            serial,
            "auto_shutdown_control",
            "Auto shutdown",
            "printer_controls",
            ("ready",),
        )

    @property
    def is_on(self):
        return self.coordinator.data.open_state("autoShutdown")

    async def async_turn_on(self, **kwargs):
        await self._run("set_auto_shutdown", enabled=True)

    async def async_turn_off(self, **kwargs):
        await self._run("set_auto_shutdown", enabled=False)
