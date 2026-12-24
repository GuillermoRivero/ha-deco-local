"""Normalize TMP client data. Only explicitly reported states imply presence."""

from base64 import b64decode
from ipaddress import IPv4Address
from math import isfinite
import re


def mac_address(value):
    if not isinstance(value, str):
        return None
    raw = value.strip().replace("-", "").replace(":", "").lower()
    if not re.fullmatch("[0-9a-f]{12}", raw) or raw == "0" * 12 or int(raw[:2], 16) & 1:
        return None
    return ":".join(raw[i:i + 2] for i in range(0, 12, 2))


def client_name(value):
    if not isinstance(value, str):
        return None
    value = value.strip()
    try:
        decoded = b64decode(value, validate=True).decode().strip()
        if decoded and decoded.isprintable():
            value = decoded
    except ValueError:
        pass
    return value[:100] if value and value.isprintable() else None


def _valid(value):
    return type(value) in (int, float) and 0 <= value < 2**63 and isfinite(value)


def parse_clients(rows, nodes, speeds):
    """Match by MAC, never by IP or by the position of a row."""
    rates = {}
    if isinstance(speeds, list):
        for row in speeds:
            if isinstance(row, dict) and (mac := mac_address(row.get("mac"))):
                rates[mac] = row
    result = {}
    for row in rows:
        if not isinstance(row, dict) or type(row.get("online")) is not bool:
            continue
        mac = mac_address(row.get("mac"))
        if not mac or mac in result and result[mac]["online"]:
            continue
        item = result[mac] = {"online": row["online"], "name": client_name(row.get("name"))}
        if not row["online"]:
            continue
        try:
            ip = IPv4Address(str(row.get("ip")))
            if not ip.is_unspecified and not ip.is_multicast:
                item["ip"] = str(ip)
        except ValueError:
            pass
        if row.get("wire_type") == "wired":
            item["network"] = "wired"
        elif row.get("interface") in ("main", "guest", "iot"):
            item["network"] = row["interface"]
        for key in ("up_speed", "down_speed"):
            value = rates.get(mac, {}).get(key)
            if _valid(value):
                item[key] = value
        link = row.get("linked_device_info")
        if not isinstance(link, dict):
            continue
        node_id = link.get("device_id")
        if isinstance(node_id, str) and nodes.get(node_id):
            item["deco"] = nodes[node_id]
        links = link.get("connection_type")
        if item.get("network") == "wired" or not isinstance(links, list):
            continue
        for key, label in (("band2_4", "2.4 GHz"), ("band5", "5 GHz"),
                           ("band5_1", "5 GHz"), ("band6", "6 GHz")):
            if key not in links:
                continue
            item["band"] = label
            for field, attr in (("rx_rate_list", "rx_mbps"), ("tx_rate_list", "tx_mbps"),
                                ("signal_strength", "rssi_dbm")):
                values = link.get(field)
                val = values.get(key) if isinstance(values, dict) else None
                if attr == "rssi_dbm":
                    if type(val) in (int, float) and -127 <= val < 0:
                        item[attr] = val
                elif _valid(val) and val:
                    item[attr] = val
            break
    return result
