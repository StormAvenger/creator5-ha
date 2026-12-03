"""Shared identity for entities using the same cached status response."""

from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


class Creator5Entity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, serial, key, name):
        super().__init__(coordinator)
        self._attr_name = name
        self._attr_unique_id = f"{serial}_{key}"
        info = DeviceInfo(
            identifiers={(DOMAIN, serial)}, manufacturer="FlashForge", name="Creator 5"
        )
        # Omit unknown values (e.g. printer off at startup) so the device registry
        # keeps the last reported model and firmware instead of clearing them.
        if coordinator.data.model is not None:
            info["model"] = coordinator.data.model
        if coordinator.data.firmware_version is not None:
            info["sw_version"] = coordinator.data.firmware_version
        self._attr_device_info = info


class Creator5Setting(Creator5Entity):
    """An integration option shown on the device; available while the printer is off."""

    _attr_entity_category = EntityCategory.CONFIG

    @property
    def available(self):
        return True

    def _save(self, key, value):
        try:
            self.coordinator.set_option(key, value)
        except ValueError as err:
            raise HomeAssistantError(str(err)) from err
