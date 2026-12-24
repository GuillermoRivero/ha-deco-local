"""Synthetic clients only."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components/deco_local"))
from clients import client_name, mac_address, parse_clients
from monitor import Snapshot

MAC = "02:00:00:00:00:01"


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(mac=MAC, name="UGhvbmU=", online=True, ip="192.0.2.1",
                        wire_type="wireless", interface="guest", linked_device_info={
                            "device_id": "test", "connection_type": ["band5"],
                            "signal_strength": {"band5": -41}, "rx_rate_list": {"band5": 144},
                        })

    def test_wireless(self):
        row = parse_clients([self.row], {"test": "office"}, [])[MAC]
        self.assertEqual(row, dict(online=True, ip="192.0.2.1", name="Phone",
                                   band="5 GHz", network="guest", deco="office",
                                   rssi_dbm=-41, rx_mbps=144))

    def test_identity_across_dhcp(self):
        moved = dict(self.row, mac=MAC.replace(":", "-"), ip="192.0.2.5")
        self.assertEqual(list(parse_clients([moved], {}, [])), [MAC])

    def test_offline(self):
        self.assertEqual(parse_clients([dict(self.row, online=False)], {}, [])[MAC],
                         {"online": False, "name": "Phone"})

    def test_wired(self):
        row = parse_clients([dict(self.row, wire_type="wired")], {}, [])[MAC]
        self.assertEqual(row["network"], "wired")
        self.assertNotIn("band", row)

    def test_partial(self):
        rows = [None, dict(self.row, online="false"), dict(self.row, mac=None)]
        self.assertEqual(parse_clients(rows, {}, None), {})
        row = parse_clients([dict(self.row, ip="0.0.0.0", linked_device_info=None)], {}, [])[MAC]
        self.assertNotIn("ip", row)
        self.assertTrue(row["online"])

    def test_speed_match(self):
        rates = [dict(mac="020000000002", up_speed=12),
                 dict(mac="020000000001", up_speed=0, down_speed=6)]
        row = parse_clients([self.row], {}, rates)[MAC]
        self.assertEqual((row["up_speed"], row["down_speed"]), (0, 6))

    def test_invalid_rates(self):
        for val in (None, -1, True, float("inf"), "12"):
            self.assertNotIn("up_speed", parse_clients(
                [self.row], {}, [dict(mac=MAC, up_speed=val)])[MAC])

    def test_duplicates(self):
        offline = dict(self.row, online=False)
        for rows in ([self.row, offline], [offline, self.row]):
            self.assertTrue(parse_clients(rows, {}, [])[MAC]["online"])

    def test_privacy(self):
        self.assertNotIn(MAC, repr(Snapshot((False, False), {}, {}, {MAC: self.row})))
        self.assertEqual(client_name("Kitchen TV"), "Kitchen TV")
        for value in ("invalid", "ff:ff:ff:ff:ff:ff", "000000000000", None):
            self.assertIsNone(mac_address(value))
