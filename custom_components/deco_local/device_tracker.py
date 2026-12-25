"""Opt-in local presence for clients known to the Deco."""

from homeassistant.components.device_tracker import BaseScannerEntity, ScannerEntity, SourceType
from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .mesh import ROOMS_ES, identifier
from .clients import mac_address


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    seen = set()
    mesh_seen = set()

    @callback
    def discover():
        if not coordinator.last_update_success:
            return
        for key in coordinator.data.nodes.keys() - mesh_seen:
            async_add_entities([NodeTracker(entry, key)])
            mesh_seen.add(key)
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
            if not any(n.get("custom_room") and n.get("room") == room
                       for n in self.coordinator.data.nodes.values()):
                attrs["deco"] = ROOMS_ES.get(room, label) if self.hass.config.language.startswith("es") else label
        return attrs


class NodeTracker(CoordinatorEntity, BaseScannerEntity):
    """Track the Deco's LAN presence independently of its WAN status."""

    _attr_has_entity_name = True
    _attr_translation_key = "node"
    _attr_source_type = SourceType.ROUTER
    _attr_entity_registry_enabled_default = True

    def __init__(self, entry, key):
        super().__init__(entry.runtime_data)
        self.key = key
        self._attr_device_info = dr.DeviceInfo(identifiers={identifier(entry, key)})
        self._attr_unique_id = f"{entry.entry_id}_node_{key}"

    @property
    def node(self):
        return self.coordinator.data.nodes.get(self.key, {})

    @property
    def available(self):
        return super().available and self.node.get("mesh_link") is not None

    @property
    def is_connected(self):
        return self.node.get("mesh_link") is True

    @property
    def extra_state_attributes(self):
        node = self.node
        parent = self.coordinator.data.nodes.get(node.get("parent"), {})
        attrs = {
            "ip": node.get("ip") if self.is_connected else None,
            "mac": mac_address(node.get("mac")),
            "host_name": node.get("room"),
            "role": node.get("role"),
            "device_model": node.get("model"),
            "is_main_router": self.key == "main",
            "connection_type": list(node.get("links", ())),
            "parent_mac": mac_address(parent.get("mac")),
        }
        return {key: value for key, value in attrs.items() if value is not None}
