"""Shared device identity and push-based entity updates."""
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, MODEL


class SyncBoxEntity(Entity):
    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(self, controller, suffix):
        self.controller = controller
        self._attr_unique_id = f"{controller.address}_{suffix}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, controller.address)},
            connections={(CONNECTION_BLUETOOTH, controller.address)},
            manufacturer="Govee", model=MODEL, name="Govee AI Sync Box")

    @property
    def available(self):
        return self.controller.available

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(self.controller.listen(self.async_write_ha_state))
