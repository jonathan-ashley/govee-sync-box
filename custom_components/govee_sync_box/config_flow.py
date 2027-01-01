"""Bluetooth discovery and UI configuration."""
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.components import bluetooth
from homeassistant.core import callback
from .const import DOMAIN, DEFAULT_NAMES
from .policy import parse_ports


def supported(info):
    return info.name.upper().startswith("GOVEE_H6604")


class SyncBoxConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_bluetooth(self, discovery_info):
        if not supported(discovery_info):
            return self.async_abort(reason="unsupported")
        await self.async_set_unique_id(discovery_info.address.upper())
        self._abort_if_unique_id_configured()
        self._address = discovery_info.address.upper()
        self.context["title_placeholders"] = {"name": discovery_info.name}
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="Govee AI Sync Box",
                                           data={"address": self._address})
        return self.async_show_form(step_id="confirm", data_schema=vol.Schema({}))

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            await self.async_set_unique_id(user_input["address"])
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title="Govee AI Sync Box", data=user_input)
        configured = {e.unique_id for e in self._async_current_entries()}
        devices = {i.address.upper(): f"{i.name} ({i.address})"
                   for i in bluetooth.async_discovered_service_info(self.hass, connectable=True)
                   if supported(i) and i.address.upper() not in configured}
        if not devices:
            return self.async_abort(reason="no_devices")
        return self.async_show_form(step_id="user", data_schema=vol.Schema({
            vol.Required("address"): vol.In(devices),
        }))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return SyncBoxOptions()


class SyncBoxOptions(config_entries.OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                for key in ("activation", "returns"):
                    parse_ports(user_input[key])
                parse_ports(user_input["priority"], all_ports=True)
            except ValueError:
                errors["base"] = "invalid_ports"
            names = [user_input[f"name_{p}"].strip() for p in DEFAULT_NAMES]
            if not all(names) or len(set(n.casefold() for n in names)) != 4:
                errors["base"] = "invalid_names"
            if not errors:
                user_input.update({f"name_{p}": names[p-1] for p in DEFAULT_NAMES})
                return self.async_create_entry(data=user_input)
        schema = vol.Schema({
            **{vol.Required(f"name_{p}", default=name): str for p, name in DEFAULT_NAMES.items()},
            vol.Required("auto", default=False): bool,
            vol.Required("mode", default="recent"): vol.In({"recent": "Most recently activated", "priority": "Input priority"}),
            vol.Required("activation", default="1,2,3,4"): str,
            vol.Required("returns", default="1,2,3,4"): str,
            vol.Required("priority", default="1,2,3,4"): str,
            vol.Required("fallback", default=1): vol.In({p: f"HDMI {p}" for p in DEFAULT_NAMES}),
            vol.Required("gain_delay", default=3): vol.All(vol.Coerce(int), vol.Range(min=1, max=60)),
            vol.Required("loss_delay", default=8): vol.All(vol.Coerce(int), vol.Range(min=1, max=120)),
        })
        return self.async_show_form(step_id="init", errors=errors,
                                    data_schema=self.add_suggested_values_to_schema(
                                        schema, user_input or self.config_entry.options))
