"""Local TMP adapter. No configuration or credentials in exceptions."""

from dataclasses import dataclass, field
from ipaddress import IPv4Address, IPv4Network
from time import sleep

BANDS = ("band2_4", "band5_1")
LAN = tuple(map(IPv4Network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))


class RouterError(Exception):
    """Connection or readback failed."""


class LoginError(RouterError):
    """Authentication rejected."""


class Applying(RouterError):
    """The library refused to connect before any command was sent."""


class LastBand(RouterError):
    """Leave a main network available."""


def local_address(host):
    address = IPv4Address(host.strip())
    if not any(address in net for net in LAN):
        raise ValueError("Private IPv4 address required")
    return str(address)


def flags(data, network):
    try:
        values = tuple(data[b][network]["enable"] for b in BANDS)
    except (KeyError, TypeError):
        return None
    return values if all(type(v) is bool for v in values) else None


@dataclass(frozen=True)
class Change:
    network: str
    enable: bool
    band: int | None = None

    def desired(self, before):
        if self.network not in ("guest", "host") or type(self.enable) is not bool:
            raise ValueError("Invalid change")
        if self.band is None and self.network == "guest":
            return (self.enable, self.enable)
        if type(self.band) is not int or self.band not in (0, 1):
            raise ValueError("Select exactly one band")
        after = list(before)
        after[self.band] = self.enable
        if self.network == "host" and not any(after):
            raise LastBand()
        return tuple(after)


def exchange(client, target=None, data=None):
    """Read both flags before writing. Never repeat an unconfirmed write."""
    if data is None:
        data = client.get("wifi_bands_info")
    change = target if isinstance(target, Change) else Change("guest", target)
    before = flags(data, change.network)
    if before is None:
        raise RouterError("Invalid band state")
    if target is None:
        return before
    expected = change.desired(before)
    if before == expected:
        return before
    # In deco-local 1.1.0 guest_network_set maps to TMP WIRELESS_SET (0x4008).
    # Send only enable flags. Never echo SSIDs, passwords or radio settings.
    payload = {
        band: {change.network: {"enable": expected[i]}}
        for i, band in enumerate(BANDS) if change.band is None or i == change.band
    }
    client.set("guest_network_set", payload, confirm=True, allow_unverified=True)
    for _ in range(3):
        sleep(1)
        if flags(client.get("wifi_bands_info"), change.network) == expected:
            return expected
    raise RouterError("Band state not confirmed")


def snapshot(client, data):
    from .clients import parse_clients
    from .monitor import Snapshot, read_metrics

    guest = exchange(client, data=data)
    nodes, inventory = {}, {}
    metrics = read_metrics(client, nodes, inventory)
    speeds = []
    if inventory.get("rows"):
        try:
            speeds = client.get("client_list_speed")["client_list_speed"]
        except Exception:
            pass
    clients = parse_clients(inventory.get("rows", []), inventory.get("rooms", {}), speeds)
    from .traffic import read_traffic
    read_traffic(client, inventory, metrics, nodes, clients)
    return Snapshot(guest, metrics, nodes, clients, flags(data, "host"))


@dataclass(frozen=True)
class Router:
    host: str
    email: str = field(repr=False)
    password: str = field(repr=False)

    def run(self, target=None, monitor=False):
        from deco_local.tmp import DecoClient, busy
        from paramiko import AuthenticationException
        from .policy import Policy, PolicyError, apply_policy

        client = DecoClient(local_address(self.host), self.email, self.password, timeout=6)
        try:
            try:
                client.connect(attempts=1)
            except busy.Busy:
                raise Applying() from None
            if isinstance(target, Policy):
                apply_policy(client, target)
                sleep(1)
                return snapshot(client, client.get("wifi_bands_info"))
            if target == "reboot":
                from .restart import reboot_main
                return reboot_main(client)
            if monitor:
                return snapshot(client, client.get("wifi_bands_info"))
            return exchange(client, target)
        except AuthenticationException:
            raise LoginError("Authentication rejected") from None
        except (LastBand, Applying, PolicyError):
            raise
        except Exception:
            raise RouterError("Cannot confirm Deco state") from None
        finally:
            client.close()
