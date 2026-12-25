"""Router and client metrics from the shared TMP snapshot."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, SIGNAL_STRENGTH_DECIBELS_MILLIWATT, UnitOfDataRate
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DOMAIN
from .mesh import MeshEntity, ClientEntity, discover_inventory
from .monitor import link_metrics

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
    async_add_entities(TrafficSensor(entry, key) for key in (
        "uptime", "reserved", "blocked", "total_up", "total_down",
        "up_limit", "down_limit", "up_load", "down_load", "daily", "monthly"
    ))
    discover_inventory(entry, async_add_entities, lambda key: [
        NodeRate(entry, key, metric) for metric in ("up_speed", "down_speed")
    ])
    discover_inventory(entry, async_add_entities, lambda mac: [
        ClientRate(entry, mac, metric) for metric in ("up_speed", "down_speed")
    ], clients=True)

    coordinator = entry.runtime_data
    known = set()

    @callback
    def discover_links():
        if not coordinator.last_update_success:
            return
        supported = {(key, metric) for key, node in coordinator.data.nodes.items()
                     if key != "main" for metric in link_metrics(node)}
        new = supported - known
        if new:
            async_add_entities([LinkSensor(entry, key, metric) for key, metric in sorted(new)])
            known.update(new)

    discover_links()
    entry.async_on_unload(coordinator.async_add_listener(discover_links))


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
        if metric.startswith("level_"):
            self._attr_icon = "mdi:wifi"
            self._attr_state_class = None
        elif metric.startswith("signal"):
            self._attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
            self._attr_native_unit_of_measurement = SIGNAL_STRENGTH_DECIBELS_MILLIWATT
        else:
            self._attr_device_class = SensorDeviceClass.DATA_RATE
            self._attr_native_unit_of_measurement = UnitOfDataRate.MEGABITS_PER_SECOND
            self._attr_icon = "mdi:download" if metric.startswith("rx") else "mdi:upload"

    @property
    def native_value(self):
        return self.node.get(self._attr_translation_key)


class TrafficSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry, key):
        super().__init__(entry.runtime_data)
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        if key.startswith("total_") or key.endswith("_limit"):
            self._attr_device_class = SensorDeviceClass.DATA_RATE
            self._attr_native_unit_of_measurement = (
                UnitOfDataRate.KILOBYTES_PER_SECOND if key.startswith("total_")
                else UnitOfDataRate.MEGABITS_PER_SECOND
            )
        elif key.endswith("_load"):
            self._attr_native_unit_of_measurement = PERCENTAGE
            self._attr_suggested_display_precision = 1
        elif key == "uptime":
            self._attr_device_class = SensorDeviceClass.DURATION
            self._attr_native_unit_of_measurement = "s"
        elif key in ("daily", "monthly"):
            self._attr_device_class = SensorDeviceClass.DATA_SIZE
            self._attr_native_unit_of_measurement = "GB"
            self._attr_state_class = SensorStateClass.TOTAL_INCREASING
            self._attr_suggested_display_precision = 3

    @property
    def available(self):
        return super().available and self.native_value is not None

    @property
    def native_value(self):
        return self.coordinator.data.metrics.get(self._attr_translation_key)

    @property
    def extra_state_attributes(self):
        return self.coordinator.data.metrics.get(self._attr_translation_key + "_details")


class NodeRate(MeshEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.DATA_RATE
    _attr_native_unit_of_measurement = UnitOfDataRate.KILOBYTES_PER_SECOND
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self):
        return self.node.get(self._attr_translation_key)


class ClientRate(ClientEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.DATA_RATE
    _attr_native_unit_of_measurement = UnitOfDataRate.KILOBYTES_PER_SECOND
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self):
        return self.client.get(self._attr_translation_key)
