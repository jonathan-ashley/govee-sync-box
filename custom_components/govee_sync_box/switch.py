"""Persisted automatic input switching option."""
from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from .entity import SyncBoxEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([AutoSwitch(entry.runtime_data)])


class AutoSwitch(SyncBoxEntity, SwitchEntity):
    _attr_name = "Automatic input switching"
    _attr_icon = "mdi:source-branch"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, controller):
        super().__init__(controller, "auto_switch")

    @property
    def available(self):
        return True  # This is a local configuration switch, not device state.

    @property
    def is_on(self):
        return self.controller.policy.enabled

    async def async_turn_on(self, **kwargs):
        self.controller.set_auto(True)

    async def async_turn_off(self, **kwargs):
        self.controller.set_auto(False)
