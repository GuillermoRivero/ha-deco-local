"""Register mesh devices and discover new satellites on subsequent polls."""

from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DOMAIN

ROOMS_ES = {
    "kitchen": "Cocina", "bedroom": "Dormitorio", "living_room": "Salón",
    "office": "Despacho", "garage": "Garaje", "hallway": "Pasillo",
    "dining_room": "Comedor", "garden": "Jardín", "study": "Estudio",
    "bathroom": "Baño", "basement": "Sótano", "main_bedroom": "Dormitorio principal",
}


def identifier(entry, key):
    return (DOMAIN, entry.entry_id if key == "main" else f"{entry.entry_id}_{key}")


@callback
def register_devices(hass, entry):
    """Keep the original main device. Only touch the registry on topology changes."""
    registry = dr.async_get(hass)
    coordinator = entry.runtime_data
    previous = {}

    @callback
    def sync():
        if not coordinator.last_update_success:
            return
        nodes = coordinator.data.nodes
        if not nodes:
            return
        pending = dict(nodes)
        registered = {}
        # Register parents first, even if TMP lists their children first.
        while pending:
            ready = [key for key, n in pending.items() if n.get("parent") not in pending]
            if not ready:
                ready = list(pending)  # malformed cycle, fall back to the main device
            if "main" in ready:
                ready.remove("main")
                ready.insert(0, "main")
            for key in ready:
                n = pending.pop(key)
                room = n.get("room") or ""
                label = room.replace("_", " ").title()
                if hass.config.language.startswith("es"):
                    label = ROOMS_ES.get(room, label)
                if n.get("custom_room"):
                    label = room
                parent = registered.get(n.get("parent"), registered.get("main"))
                info = {
                    "config_entry_id": entry.entry_id,
                    "identifiers": {identifier(entry, key)},
                    "manufacturer": "TP-Link",
                    "name": entry.title if key == "main" else f"Deco Local {label or key[:6]}",
                }
                if key != "main":
                    if parent:
                        info["via_device_id"] = parent
                    if label:
                        info["suggested_area"] = label
                for field, attr in (("model", "model"), ("firmware", "sw_version"),
                                    ("hardware", "hw_version")):
                    if n.get(field):
                        info[attr] = n[field]
                if key not in previous or previous[key][0] != info:
                    device = registry.async_get_or_create(**info)
                    previous[key] = (info, device.id)
                registered[key] = previous[key][1]

    sync()
    entry.async_on_unload(coordinator.async_add_listener(sync))


@callback
def discover(entry, add, factory):
    coordinator = entry.runtime_data
    seen = set()

    @callback
    def check():
        if not coordinator.last_update_success:
            return
        for key in coordinator.data.nodes:
            if key != "main" and key not in seen:
                add(factory(key))
                seen.add(key)

    check()
    entry.async_on_unload(coordinator.async_add_listener(check))


class MeshEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, entry, key, metric):
        super().__init__(entry.runtime_data)
        self.node_key = key
        self._attr_device_info = dr.DeviceInfo(identifiers={identifier(entry, key)})
        self._attr_unique_id = f"{entry.entry_id}_{key}_{metric}"
        self._attr_translation_key = metric

    @property
    def node(self):
        return self.coordinator.data.nodes.get(self.node_key, {})

    @property
    def available(self):
        return super().available and self.node.get(self._attr_translation_key) is not None


@callback
def discover_inventory(entry, add, factory, *, clients=False):
    """Discover current and future devices without an extra poll."""
    coordinator = entry.runtime_data
    known = set()

    @callback
    def sync():
        if not coordinator.last_update_success:
            return
        inventory = coordinator.data.clients if clients else coordinator.data.nodes
        new = inventory.keys() - known
        if new:
            add([entity for key in sorted(new) for entity in factory(key)])
            known.update(new)

    sync()
    entry.async_on_unload(coordinator.async_add_listener(sync))


class ClientEntity(CoordinatorEntity):
    _attr_has_entity_name = True
    _attr_entity_registry_enabled_default = False

    def __init__(self, entry, mac, key):
        super().__init__(entry.runtime_data)
        self.mac = mac
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_client_{mac.replace(':', '')}_{key}"
        self._attr_device_info = dr.DeviceInfo(
            connections={(dr.CONNECTION_NETWORK_MAC, mac)},
            name=self.client.get("name") or f"Deco {mac[-8:]}",
        )

    @property
    def client(self):
        return self.coordinator.data.clients.get(self.mac, {})

    @property
    def available(self):
        return super().available and self.client.get(self._attr_translation_key) is not None
