"""Normalize router telemetry without keeping client or device identifiers."""

from dataclasses import dataclass
from ipaddress import IPv4Address


@dataclass(frozen=True)
class Snapshot:
    guest: tuple[bool, bool]
    metrics: dict


def _ip(info):
    try:
        return str(IPv4Address(info["ip_info"]["ip"]))
    except (ValueError, KeyError, TypeError):
        return None


def _wan(data):
    wan = data.get("wan") or {}
    kind = wan.get("dial_type")
    return {
        "wan_ipv4": _ip(wan),
        "lan_ipv4": _ip(data.get("lan")),
        "connection_type": kind if isinstance(kind, str) and kind else None,
    }


def _counts(data):
    rows = data["client_list"]
    if not isinstance(rows, list) or any(
        not isinstance(row, dict) or type(row.get("online")) is not bool for row in rows
    ):
        return {}
    totals = dict(total_clients=0, wired_clients=0, main_clients=0, guest_clients=0,
                  iot_clients=0, other_clients=0)
    networks = {"main": "main_clients", "guest": "guest_clients", "iot": "iot_clients"}
    for row in rows:
        if not row["online"]:
            continue
        totals["total_clients"] += 1
        # The Deco reports Ethernet as interface=main too.
        if row.get("wire_type") == "wired":
            key = "wired_clients"
        elif row.get("wire_type") == "wireless":
            key = networks.get(row.get("interface"), "other_clients")
        else:
            key = "other_clients"
        totals[key] += 1
    return totals


def _resources(rows, master_id):
    if not master_id:
        return {}
    row = next((r for r in rows["device_list"] if r.get("device_id") == master_id), {})
    cpu = row.get("cpu_usage")
    used, total = row.get("memory_usage"), row.get("memory_total")
    result = {}
    if type(cpu) in (float, int) and 0 <= cpu <= 100:
        result["cpu_usage"] = cpu
    if type(used) is int and type(total) is int and 0 <= used <= total and total > 0:
        result["memory_usage"] = round(100 * used / total, 1)
    return result


def read_metrics(client):
    """One local session. Optional endpoints may be absent on older firmware."""
    metrics = {}
    master_id = None
    try:
        nodes = client.get("device_list")["device_list"]
        master = next((n for n in nodes if n.get("role") == "master"), {})
        master_id = master.get("device_id")
        metrics["internet"] = {"online": True, "offline": False}.get(master.get("inet_status"))
    except Exception:
        # Never log raw replies. A missing master must not select a satellite.
        pass
    for name, parse in (
        ("wan_lan_status", _wan),
        ("client_list", _counts),
        ("device_resource_info", lambda data: _resources(data, master_id)),
    ):
        try:
            metrics.update(parse(client.get(name)))
        except Exception:
            # Leave only this group unavailable. Never substitute stale values or zeroes.
            continue
    return metrics
