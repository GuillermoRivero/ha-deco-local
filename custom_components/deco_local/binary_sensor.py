"""Internet reachability reported by the main Deco."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DOMAIN
from .mesh import MeshEntity, discover


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Internet(entry)] + [Status(entry, key) for key in ("qos", "led", "saturated")])
    discover(entry, async_add_entities, lambda node: [
        NodeConnectivity(entry, node, metric) for metric in ("mesh_link", "internet")
    ])


class Internet(CoordinatorEntity, BinarySensorEntity):
    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_translation_key = "internet"

    def __init__(self, entry):
        super().__init__(entry.runtime_data)
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})
        self._attr_unique_id = f"{entry.entry_id}_internet"

    @property
    def available(self):
        return super().available and self.is_on is not None

    @property
    def is_on(self):
        return self.coordinator.data.metrics.get("internet")


class NodeConnectivity(MeshEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    @property
    def is_on(self):
        return self.node.get(self._attr_translation_key)

    @property
    def extra_state_attributes(self):
        if self._attr_translation_key == "mesh_link":
            return {"connection_type": list(self.node.get("links", ()))}
        return None


class Status(CoordinatorEntity, BinarySensorEntity):
    _attr_has_entity_name = True

    def __init__(self, entry, key):
        super().__init__(entry.runtime_data)
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        if key == "saturated":
            self._attr_device_class = BinarySensorDeviceClass.PROBLEM

    @property
    def available(self):
        return super().available and self.is_on is not None

    @property
    def is_on(self):
        return self.coordinator.data.metrics.get(self._attr_translation_key)

    @property
    def extra_state_attributes(self):
        return self.coordinator.data.metrics.get(self._attr_translation_key + "_details")
