"""Normalize router telemetry and mesh links from one local session."""

from base64 import b64decode
from dataclasses import dataclass, field
from hashlib import sha256
from math import isfinite
from ipaddress import IPv4Address


@dataclass(frozen=True)
class Snapshot:
    guest: tuple[bool, bool]
    metrics: dict = field(repr=False)
    nodes: dict = field(default_factory=dict, repr=False)
    clients: dict = field(default_factory=dict, repr=False)
    host: tuple[bool, bool] | None = None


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


def read_metrics(client, mesh=None, inventory=None):
    """One local session. Optional endpoints may be absent on older firmware."""
    metrics = {}
    master_id = None
    try:
        nodes = client.get("device_list")["device_list"]
        master = next((n for n in nodes if isinstance(n, dict) and n.get("role") == "master"), {})
        master_id = master.get("device_id")
        metrics["internet"] = {"online": True, "offline": False}.get(master.get("inet_status"))
        if mesh is not None:
            mesh.update(mesh_nodes(nodes))
        if inventory is not None:
            inventory["master"] = master_id
            inventory["runtime"] = master.get("runtime")
            inventory["rooms"] = {
                n["device_id"]: room_name(n) for n in nodes
                if isinstance(n, dict) and isinstance(n.get("device_id"), str)
            }
    except Exception:
        # Never log raw replies. A missing master must not select a satellite.
        pass
    for name, parse in (
        ("wan_lan_status", _wan),
        ("client_list", _counts),
        ("device_resource_info", lambda data: _resources(data, master_id)),
    ):
        try:
            data = client.get(name)
            metrics.update(parse(data))
            if inventory is not None and name == "client_list" and isinstance(data.get(name), list):
                inventory["rows"] = data[name]
        except Exception:
            # Leave only this group unavailable. Never substitute stale values or zeroes.
            continue
    return metrics


BANDS = {"band2_4": "2_4", "band5": "5"}


def _number(value, signal=False):
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    if not isfinite(number):
        return None
    if signal:
        return number if -127 <= number < 0 else None
    return number if number > 0 else None


def _identifier(value):
    if not isinstance(value, str) or not value.strip():
        return None
    return sha256(value.encode()).hexdigest()[:24]


def _text(value):
    return value.strip()[:100] if isinstance(value, str) and value.strip() else None


def room_name(row):
    """Custom room names are normally UTF-8 encoded as Base64 on TMP."""
    nickname = _text(row.get("nickname"))
    if not nickname or nickname.casefold() != "custom":
        return nickname
    raw = row.get("custom_nickname")
    if not isinstance(raw, str) or not raw.strip():
        return None
    raw = raw.strip()
    try:
        label = b64decode(raw, validate=True).decode("utf-8").strip()
    except ValueError:
        label = raw
    return _text(label) if label.isprintable() else None


def link_metrics(node):
    """Only expose values supported by the current firmware."""
    return {key for key, value in node.items()
            if key.startswith(("signal_", "level_", "rx_", "tx_")) and value is not None}


def mesh_nodes(rows):
    """Key satellites by stable identity, independent of order, IP and room."""
    result = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        role = row.get("role")
        if role not in ("master", "slave"):
            continue
        key = "main" if role == "master" else _identifier(row.get("device_id"))
        if not key or key in result:
            continue
        node = result[key] = {
            "room": room_name(row),
            "custom_room": str(row.get("nickname")).casefold() == "custom",
            "model": _text(row.get("device_model")),
            "hardware": _text(row.get("hardware_ver")),
            "firmware": _text(row.get("software_ver")),
        }
        node["role"] = role
        mac = _text(row.get("mac"))
        if mac and len(mac.replace("-", "").replace(":", "")) == 12:
            node["mac"] = mac
        node["ip"] = _ip({"ip_info": row})
        if role == "master":
            node["mesh_link"] = True
            continue
        parent = _identifier(row.get("parent_device_id"))
        node["parent"] = parent if parent != key else None
        node["mesh_link"] = {"connected": True, "disconnected": False}.get(
            _text(row.get("group_status"))
        )
        node["internet"] = {"online": True, "offline": False}.get(
            _text(row.get("inet_status"))
        )
        if node["mesh_link"] is False:
            node["internet"] = False
            continue
        links = row.get("connection_type")
        if isinstance(links, list):
            node["links"] = tuple(item for item in links if isinstance(item, str))
        for band, suffix in BANDS.items():
            if isinstance(links, list) and band not in links:
                continue
            for field, metric in (("signal_strength", "signal"), ("rx_rate_list", "rx"),
                                  ("tx_rate_list", "tx")):
                values = row.get(field)
                if isinstance(values, dict):
                    node[f"{metric}_{suffix}"] = _number(values.get(band), metric == "signal")
            levels = row.get("signal_level")
            if not isinstance(row.get("signal_strength"), dict) and isinstance(levels, dict):
                level = _number(levels.get(band))
                if level is not None and level.is_integer():
                    node[f"level_{suffix}"] = int(level)
    return result
