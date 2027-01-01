"""One binary sensor per verified HDMI input."""
from homeassistant.components.binary_sensor import BinarySensorEntity
from .entity import SyncBoxEntity
from .protocol import PORTS, signal_present


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([HDMISignal(entry.runtime_data, port) for port in PORTS])


class HDMISignal(SyncBoxEntity, BinarySensorEntity):
    _attr_icon = "mdi:video-input-hdmi"

    def __init__(self, controller, port):
        super().__init__(controller, f"hdmi_{port}_signal")
        self.port = port
        self._attr_name = f"HDMI {port} signal"

    @property
    def is_on(self):
        mask = self.controller.mask
        return None if mask is None else signal_present(mask, self.port)
