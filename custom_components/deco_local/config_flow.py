"""Configure the main Deco over the LAN."""

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType

from . import DEFAULT_INTERVAL, DOMAIN
from .client import LoginError, Router, RouterError, local_address


class DecoFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return DecoOptionsFlow()

    async def async_step_user(self, user_input=None):
        return await self._form("user", user_input)

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        return await self._form("reauth_confirm", user_input)

    async def _form(self, step, user_input):
        entry = self._get_reauth_entry() if step == "reauth_confirm" else None
        errors = {}
        if user_input is not None:
            data = dict(user_input)
            try:
                data["host"] = local_address(data["host"])
                data["email"] = data["email"].strip()
                await self.async_set_unique_id(data["host"])
                if entry:
                    self._abort_if_unique_id_mismatch()
                else:
                    self._abort_if_unique_id_configured()
                await self.hass.async_add_executor_job(Router(**data).run)
            except ValueError:
                errors["host"] = "invalid_host"
            except LoginError:
                errors["base"] = "invalid_auth"
            except RouterError:
                errors["base"] = "cannot_connect"
            else:
                if entry:
                    return self.async_update_reload_and_abort(entry, data=data)
                return self.async_create_entry(title="Deco Local", data=data)
        schema = vol.Schema({
            vol.Required("host"): str,
            vol.Required("email"): TextSelector(TextSelectorConfig(type=TextSelectorType.EMAIL)),
            vol.Required("password"): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
        })
        values = user_input or (entry.data if entry else {})
        return self.async_show_form(
            step_id=step, errors=errors,
            data_schema=self.add_suggested_values_to_schema(
                schema, {k: values[k] for k in ("host", "email") if k in values}
            ),
        )


class DecoOptionsFlow(config_entries.OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        current = self.config_entry.options.get("scan_interval", DEFAULT_INTERVAL)
        schema = vol.Schema({
            vol.Required("scan_interval", default=current): vol.All(
                vol.Coerce(int), vol.Range(min=60, max=3600)
            ),
            vol.Required("saturation_threshold", default=self.config_entry.options.get(
                "saturation_threshold", 85)): vol.All(vol.Coerce(int), vol.Range(min=1, max=100)),
        })
        errors = {}
        if user_input is not None:
            try:
                data = schema(user_input)
            except vol.Invalid as err:
                if "saturation_threshold" in err.path:
                    errors["saturation_threshold"] = "invalid_threshold"
                else:
                    errors["scan_interval"] = "invalid_interval"
            else:
                return self.async_create_entry(data=data)
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
