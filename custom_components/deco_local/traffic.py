"""Read-only TMP telemetry. Rates are reported in KB/s, QoS limits in Kbps."""

from math import isfinite


def valid(value):
    return type(value) in (float, int) and 0 <= value < 2**53 and isfinite(value)


def optional(client, key):
    try:
        data = client.get(key)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def read_traffic(client, inventory, metrics, nodes, clients):
    from .clients import mac_address, client_name
    from .monitor import _identifier

    master = inventory.get("master")
    if valid(inventory.get("runtime")):
        metrics["uptime"] = inventory["runtime"]
    speeds = optional(client, "device_list_speed").get("device_list_speed")
    for row in speeds if isinstance(speeds, list) else ():
        if not isinstance(row, dict) or not row.get("device_id"):
            continue
        key = "main" if row["device_id"] == master else _identifier(row["device_id"])
        if key in nodes and nodes[key].get("mesh_link"):
            for name in ("up_speed", "down_speed"):
                if valid(row.get(name)):
                    nodes[key][name] = row[name]

    qos = optional(client, "qos_bandwidth")
    if type(qos.get("enable")) is bool:
        metrics["qos"] = qos["enable"]
    if qos.get("has_set_bandwidth") is True:
        for direction in ("up", "down"):
            rate = qos.get(direction + "stream_bandwidth")
            if valid(rate) and rate > 0:
                metrics[direction + "_limit"] = rate / 1024

    led = optional(client, "led_schedule")
    if type(led.get("enable")) is bool:
        metrics["led"] = led["enable"]
    schedule = {}
    if type(led.get("enable_night_mode")) is bool:
        schedule["night_mode"] = led["enable_night_mode"]
    for key in ("time_begin", "time_end"):
        value = led.get(key)
        if type(value) is int and 0 <= value < 1440:
            schedule[key] = f"{value // 60:02}:{value % 60:02}"
    metrics["led_details"] = schedule
    for name, endpoint, field in (("reserved", "reservations", "reservation_list"),
                                  ("blocked", "blocked_list", "client_list")):
        records = optional(client, endpoint).get(field)
        if not isinstance(records, list):
            continue
        mapped = {}
        for record in records:
            if isinstance(record, str) and name == "blocked":
                record = {"mac": record}
            if not isinstance(record, dict) or not (mac := mac_address(record.get("mac"))):
                break
            mapped[mac] = record
        else:
            metrics[name] = len(mapped)
            metrics[name + "_details"] = {"devices": [
                {"mac": mac, "name": clients.get(mac, {}).get("name") or client_name(r.get("name")),
                 **({"ip": r.get("ip")} if name == "reserved" else {})}
                for mac, r in sorted(mapped.items())
            ]}
            if name == "blocked":
                for mac, record in mapped.items():
                    clients.setdefault(mac, {"name": client_name(record.get("name"))})
            for mac, item in clients.items():
                item[name] = mac in mapped
    for raw in inventory.get("rows", []):
        if not isinstance(raw, dict):
            continue
        mac = mac_address(raw.get("mac"))
        if mac in clients and type(raw.get("enable_priority")) is bool:
            clients[mac]["priority"] = raw["enable_priority"]

    active = [(mac, row) for mac, row in clients.items() if row.get("online")]
    if metrics.get("total_clients") != len(active):
        return
    for direction in ("up", "down"):
        key = direction + "_speed"
        if not all(valid(r.get(key)) for _, r in active):
            continue
        total = sum(r[key] for _, r in active)
        metrics["total_" + direction] = total
        limit = metrics.get(direction + "_limit")
        if limit:
            metrics[direction + "_load"] = total * 8 / (limit * 1024) * 100
        metrics["top_" + direction] = [
            {"name": r.get("name") or mac, "kb_s": r[key]}
            for mac, r in sorted(active, key=lambda x: -x[1][key])[:3] if r[key] > 0
        ]


class Usage:
    """Integrate adjacent samples across local calendar boundaries."""

    def __init__(self, saved, interval, threshold):
        self.saved = saved or {}
        self.interval = interval
        self.threshold = threshold
        self.previous = None
        self.high = 0

    def sample(self, metrics, now):
        previous = self.previous
        elapsed = now.timestamp() - previous[0] if previous else 0
        contiguous = 0 < elapsed <= self.interval * 1.75
        if not contiguous:
            self.high = 0
        loads = [metrics.get(k) for k in ("up_load", "down_load")]
        if all(valid(v) for v in loads):
            peak = max(loads)
            self.high = self.high + 1 if peak >= self.threshold else 0
            metrics["saturated"] = self.high >= 2
            metrics["saturated_details"] = {
                "threshold_pct": self.threshold, "direction": "up" if loads[0] > loads[1] else "down",
                "top_upload": metrics.get("top_up", []), "top_download": metrics.get("top_down", []),
            }
        else:
            self.high = 0

        if not all(valid(metrics.get("total_" + k)) for k in ("up", "down")):
            self.previous = None
            return
        rate = metrics["total_up"] + metrics["total_down"]
        midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
        for key, start in (("daily", midnight), ("monthly", midnight.replace(day=1))):
            stamp = start.date().isoformat()
            if self.saved.get(key + "_start") != stamp:
                self.saved[key + "_start"] = stamp
                self.saved[key] = 0.0
            if contiguous:
                seconds = min(elapsed, now.timestamp() - start.timestamp())
                start_rate = rate + (previous[1] - rate) * seconds / elapsed
                self.saved[key] += (rate + start_rate) * 0.5 * seconds / 1_000_000
            metrics[key] = round(self.saved[key], 6)
        self.previous = (now.timestamp(), rate)
