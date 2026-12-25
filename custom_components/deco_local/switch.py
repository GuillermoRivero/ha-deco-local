"""One combined guest network, including partial states."""

from homeassistant.components.switch import SwitchEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DOMAIN
from .client import Change
from .mesh import ClientEntity, discover_inventory
from .policy import Policy


async def async_setup_entry(hass, entry, async_add_entities):
    discover_inventory(entry, async_add_entities, lambda mac: [
        ClientControl(entry, mac, key) for key in ("blocked", "priority")
    ], clients=True)
    async_add_entities([GuestSwitch(entry)] + [
        BandSwitch(entry, network, band)
        for network in ("guest", "host") for band in (0, 1)
    ])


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


class BandSwitch(CoordinatorEntity, SwitchEntity):
    _attr_has_entity_name = True
    _attr_icon = "mdi:wifi"

    def __init__(self, entry, network, band):
        super().__init__(entry.runtime_data)
        self.network = network
        self.band = band
        self._attr_entity_registry_enabled_default = network == "guest"
        self._attr_translation_key = f"{network}_{'5' if band else '2_4'}"
        self._attr_unique_id = f"{entry.entry_id}_{self._attr_translation_key}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    @property
    def available(self):
        return super().available and self.is_on is not None

    @property
    def is_on(self):
        values = getattr(self.coordinator.data, self.network)
        return values[self.band] if values is not None else None

    async def async_turn_on(self, **kwargs):
        await self.coordinator.set_band(Change(self.network, True, self.band))

    async def async_turn_off(self, **kwargs):
        await self.coordinator.set_band(Change(self.network, False, self.band))


class ClientControl(ClientEntity, SwitchEntity):
    @property
    def is_on(self):
        return self.client.get(self._attr_translation_key)

    async def async_turn_on(self, **kwargs):
        await self.coordinator.set_policy(Policy(self.mac, self._attr_translation_key, True))

    async def async_turn_off(self, **kwargs):
        await self.coordinator.set_policy(Policy(self.mac, self._attr_translation_key, False))
