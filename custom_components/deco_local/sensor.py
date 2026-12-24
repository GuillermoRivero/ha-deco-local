"""Router and client metrics from the shared TMP snapshot."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, SIGNAL_STRENGTH_DECIBELS_MILLIWATT, UnitOfDataRate
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DOMAIN
from .mesh import MeshEntity, discover

ICONS = {
    "connection_type": "mdi:wan",
    "wan_ipv4": "mdi:ip-network-outline",
    "lan_ipv4": "mdi:lan",
    "memory_usage": "mdi:memory",
    "cpu_usage": "mdi:chip",
    "total_clients": "mdi:devices",
    "main_clients": "mdi:wifi",
    "wired_clients": "mdi:ethernet",
    "guest_clients": "mdi:account-multiple",
    "iot_clients": "mdi:home-automation",
    "other_clients": "mdi:help-network-outline",
}


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(RouterSensor(entry, key) for key in ICONS)
    discover(entry, async_add_entities, lambda node: [
        LinkSensor(entry, node, f"{kind}_{band}")
        for band in ("2_4", "5") for kind in ("signal", "rx", "tx")
    ])


class RouterSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, entry, key):
        super().__init__(entry.runtime_data)
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_icon = ICONS[key]
        if key.endswith("_usage"):
            self._attr_native_unit_of_measurement = PERCENTAGE
        if key.endswith(("_usage", "_clients")):
            self._attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def available(self):
        return super().available and self.native_value is not None

    @property
    def native_value(self):
        return self.coordinator.data.metrics.get(self._attr_translation_key)


class LinkSensor(MeshEntity, SensorEntity):
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry, key, metric):
        super().__init__(entry, key, metric)
        if metric.startswith("signal"):
            self._attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
            self._attr_native_unit_of_measurement = SIGNAL_STRENGTH_DECIBELS_MILLIWATT
        else:
            self._attr_device_class = SensorDeviceClass.DATA_RATE
            self._attr_native_unit_of_measurement = UnitOfDataRate.MEGABITS_PER_SECOND
            self._attr_icon = "mdi:download" if metric.startswith("rx") else "mdi:upload"

    @property
    def native_value(self):
        return self.node.get(self._attr_translation_key)
