"""Native power and source selection."""
from homeassistant.components.media_player import (
    MediaPlayerEntity, MediaPlayerDeviceClass, MediaPlayerEntityFeature, MediaPlayerState,
)
from homeassistant.exceptions import HomeAssistantError

from .entity import SyncBoxEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([SyncBoxPlayer(entry.runtime_data)])


class SyncBoxPlayer(SyncBoxEntity, MediaPlayerEntity):
    _attr_name = None
    _attr_device_class = MediaPlayerDeviceClass.RECEIVER
    _attr_supported_features = (
        MediaPlayerEntityFeature.TURN_ON | MediaPlayerEntityFeature.TURN_OFF
        | MediaPlayerEntityFeature.SELECT_SOURCE
    )

    def __init__(self, controller):
        super().__init__(controller, "player")

    @property
    def state(self):
        if self.controller.power is None:
            return None
        return MediaPlayerState.ON if self.controller.power else MediaPlayerState.OFF

    @property
    def source(self):
        return self.controller.names.get(self.controller.source)

    @property
    def source_list(self):
        return list(self.controller.names.values())

    async def async_turn_on(self):
        await self.controller.set_power(True)

    async def async_turn_off(self):
        await self.controller.set_power(False)

    async def async_select_source(self, source):
        for port, name in self.controller.names.items():
            if name == source:
                await self.controller.set_source(port)
                return
        raise HomeAssistantError("Unknown HDMI source")
