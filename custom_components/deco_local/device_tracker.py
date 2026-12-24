"""Opt-in local presence for clients known to the Deco."""

from homeassistant.components.device_tracker.config_entry import ScannerEntity
from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .mesh import ROOMS_ES


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    seen = set()

    @callback
    def discover():
        if not coordinator.last_update_success:
            return
        new = coordinator.data.clients.keys() - seen
        if new:
            async_add_entities([DecoTracker(entry, mac) for mac in sorted(new)])
            seen.update(new)

    discover()
    entry.async_on_unload(coordinator.async_add_listener(discover))


class DecoTracker(CoordinatorEntity, ScannerEntity):
    _attr_entity_registry_enabled_default = False

    def __init__(self, entry, mac):
        super().__init__(entry.runtime_data)
        self._attr_mac_address = mac
        self._key = f"{entry.entry_id}_client_{mac.replace(':', '')}"
        self._attr_name = self.hostname or f"Deco {mac[-8:]}"
        self._attr_device_info = dr.DeviceInfo(
            connections={(dr.CONNECTION_NETWORK_MAC, mac)}, name=self._attr_name
        )

    @property
    def unique_id(self):
        return self._key

    @property
    def client(self):
        return self.coordinator.data.clients.get(self.mac_address, {})

    @property
    def available(self):
        return super().available and "online" in self.client

    @property
    def is_connected(self):
        return self.client.get("online", False)

    @property
    def hostname(self):
        return self.client.get("name")

    @property
    def ip_address(self):
        return self.client.get("ip")

    @property
    def extra_state_attributes(self):
        attrs = {k: v for k, v in self.client.items() if k not in ("name", "online", "ip")}
        if room := attrs.get("deco"):
            label = room.replace("_", " ").title()
            attrs["deco"] = ROOMS_ES.get(room, label) if self.hass.config.language.startswith("es") else label
        return attrs
