"""Blocking TMP operations. Only guest.enable is writable."""

from dataclasses import dataclass, field
from ipaddress import IPv4Address, IPv4Network
from time import sleep

BANDS = ("band2_4", "band5_1")
LAN = tuple(map(IPv4Network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))


class RouterError(Exception):
    """No credentials or raw router responses in errors."""


class LoginError(RouterError):
    """Authentication rejected."""


def local_address(host):
    address = IPv4Address(host.strip())
    if not any(address in net for net in LAN):
        raise ValueError("Private IPv4 address required")
    return str(address)


def read_bands(client):
    data = client.get("wifi_bands_info")
    values = tuple(data[b]["guest"]["enable"] for b in BANDS)
    if any(type(value) is not bool for value in values):
        raise RouterError("Invalid guest state")
    return values


def exchange(client, target=None):
    """Read before changing anything and verify over the same session."""
    before = read_bands(client)
    if target is None:
        return before
    if type(target) is not bool:
        raise ValueError("Expected a boolean")
    if before == (target, target):
        return before
    client.set(
        "guest_network_set",
        {band: {"guest": {"enable": target}} for band in BANDS},
        confirm=True,
        allow_unverified=True,  # Only this operation was tested on the X55 V3.
    )
    for _ in range(3):
        sleep(1)
        after = read_bands(client)
        if after == (target, target):
            return after
    raise RouterError("Guest state not confirmed")


@dataclass(frozen=True)
class Router:
    host: str
    email: str = field(repr=False)
    password: str = field(repr=False)

    def run(self, target=None, monitor=False):
        from deco_local.tmp import DecoClient
        from paramiko import AuthenticationException

        client = DecoClient(local_address(self.host), self.email, self.password, timeout=6)
        try:
            client.connect(attempts=1)
            guest = exchange(client, target)
            if monitor:
                from .monitor import Snapshot, read_metrics

                nodes = {}
                from .clients import parse_clients

                inventory = {}
                metrics = read_metrics(client, nodes, inventory)
                speeds = []
                if inventory.get("rows"):
                    try:
                        speeds = client.get("client_list_speed")["client_list_speed"]
                    except Exception:
                        # Some firmware lacks the optional traffic endpoint.
                        pass
                clients = parse_clients(inventory.get("rows", []), inventory.get("rooms", {}), speeds)
                return Snapshot(guest, metrics, nodes, clients)
            return guest
        except AuthenticationException:
            raise LoginError("Authentication rejected") from None
        except Exception:
            raise RouterError("Cannot confirm guest state") from None
        finally:
            client.close()
