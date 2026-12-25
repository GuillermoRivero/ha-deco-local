"""Narrow, one-client TMP commands. Never change global access mode or QoS."""

from dataclasses import dataclass

from .clients import mac_address
from .restart import send_request


class PolicyError(Exception):
    """Fixed messages only. No raw device data."""


@dataclass(frozen=True)
class Policy:
    mac: str
    kind: str
    enabled: bool

    def __post_init__(self):
        if not mac_address(self.mac) or self.mac != mac_address(self.mac):
            raise ValueError("Invalid MAC")
        if self.kind not in ("blocked", "priority") or type(self.enabled) is not bool:
            raise ValueError("Invalid policy")


def records(client, key):
    rows = client.get(key)["client_list"]
    if not isinstance(rows, list):
        raise PolicyError("Missing client list")
    result = {}
    for row in rows:
        if key == "blocked_list" and isinstance(row, str):
            row = {"mac": row}
        mac = mac_address(row.get("mac"))
        if not mac or mac in result:
            raise PolicyError("Invalid or ambiguous device record")
        result[mac] = row
    return result


def apply_policy(client, change):
    mac = change.mac
    blocked = records(client, "blocked_list")
    if change.kind == "blocked":
        if (mac in blocked) == change.enabled:
            return
        if not change.enabled:
            send_request(client, 0x4019, "unblock", {"client_list": [blocked[mac]["mac"]]})
            return
        if client.get("access_control_mode").get("access_control_mode") != "block_list":
            raise PolicyError("Deco block-list mode is required")
    elif mac in blocked:
        raise PolicyError("Unblock the client before changing its priority")

    rows = records(client, "client_list")
    if mac not in rows:
        raise PolicyError("Client no longer listed")
    row = rows[mac]
    entry = {"mac": row["mac"], "name": row.get("name") or "",
             "client_type": row.get("client_type") or "other"}
    if change.kind == "blocked":
        local_ip = client._ssh.sock.getsockname()[0]
        nodes = client.get("device_list")["device_list"]
        if not nodes or any(not mac_address(n.get("mac")) or mac_address(n["mac"]) == mac for n in nodes):
            raise PolicyError("Cannot block a Deco or unidentified mesh node")
        if not any(r.get("ip") == local_ip and r.get("online") is True for r in rows.values()):
            raise PolicyError("Cannot identify the Home Assistant host")
        if row.get("ip") == local_ip:
            raise PolicyError("Cannot block Home Assistant")
        send_request(client, 0x4017, "block", {"client_list": [entry]})
    else:
        if row.get("enable_priority") is change.enabled:
            return
        qos = client.get("qos_bandwidth")
        if change.enabled and (qos.get("enable") is not True or qos.get("has_set_bandwidth") is not True):
            raise PolicyError("First configure the Deco QoS bandwidth")
        entry.update(space_id=row.get("space_id"), enable_priority=change.enabled,
                     time_period=-1, remain_time=-1)
        send_request(client, 0x4013, "set", {"client_list": [entry]})
