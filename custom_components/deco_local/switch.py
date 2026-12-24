"""One combined guest network, including partial states."""

from homeassistant.components.switch import SwitchEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([GuestSwitch(entry)])


class GuestSwitch(CoordinatorEntity, SwitchEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "guest"
    _attr_icon = "mdi:wifi"

    def __init__(self, entry):
        super().__init__(entry.runtime_data)
        self._attr_unique_id = f"{entry.entry_id}_guest"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)}, name=entry.title, manufacturer="TP-Link"
        )

    @property
    def is_on(self):
        return any(self.coordinator.data.guest)

    @property
    def extra_state_attributes(self):
        low, high = self.coordinator.data.guest
        return {"guest_2_4_ghz": low, "guest_5_ghz": high, "partial": low != high}

    async def async_turn_on(self, **kwargs):
        await self.coordinator.set_guest(True)

    async def async_turn_off(self, **kwargs):
        await self.coordinator.set_guest(False)
