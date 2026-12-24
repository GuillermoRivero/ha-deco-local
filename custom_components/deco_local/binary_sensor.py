"""Internet reachability reported by the main Deco."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Internet(entry)])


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
