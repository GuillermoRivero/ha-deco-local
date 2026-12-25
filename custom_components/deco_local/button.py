"""Optional button to restart only the main Deco."""

from homeassistant.components.button import ButtonDeviceClass, ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([RestartMain(entry)])


class RestartMain(CoordinatorEntity, ButtonEntity):
    _attr_has_entity_name = True
    _attr_entity_registry_enabled_default = False
    _attr_translation_key = "restart_main"
    _attr_device_class = ButtonDeviceClass.RESTART
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, entry):
        super().__init__(entry.runtime_data)
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})
        self._attr_unique_id = f"{entry.entry_id}_restart_main"

    async def async_press(self):
        await self.coordinator.restart_main()
