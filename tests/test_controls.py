"""Offline checks for band changes, node presence and restart framing."""

import json
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components/deco_local"))
from client import BANDS, Change, LastBand, RouterError, exchange, flags
from monitor import mesh_nodes
from restart import main_payload, reboot_main


def wifi(low, high):
    return {key: {"host": {"enable": value}, "guest": {"enable": False}}
            for key, value in zip(BANDS, (low, high))}


@patch("client.sleep", return_value=None)
class ControlTests(unittest.TestCase):
    def test_guest_one_band(self, _):
        c = Mock()
        after = wifi(True, False)
        after["band5_1"]["guest"]["enable"] = True
        c.get.side_effect = [wifi(True, False), after]
        self.assertEqual(exchange(c, Change("guest", True, 1)), (False, True))
        c.set.assert_called_once_with("guest_network_set", {"band5_1": {"guest": {"enable": True}}},
                                      confirm=True, allow_unverified=True)

    def test_host_one_band(self, _):
        c = Mock()
        c.get.side_effect = [wifi(True, True), wifi(False, True)]
        self.assertEqual(exchange(c, Change("host", False, 0)), (False, True))
        self.assertEqual(c.set.call_args.args[1], {"band2_4": {"host": {"enable": False}}})

    def test_guard_last_band(self, _):
        for band in (0, 1):
            c = Mock()
            c.get.return_value = wifi(band == 0, band == 1)
            with self.assertRaises(LastBand):
                exchange(c, Change("host", False, band))
            c.set.assert_not_called()

    def test_missing_main_flags(self, _):
        c = Mock()
        c.get.return_value = wifi(True, False)
        del c.get.return_value["band5_1"]["host"]
        self.assertIsNone(flags(c.get.return_value, "host"))
        self.assertEqual(exchange(c), (False, False))
        with self.assertRaises(RouterError):
            exchange(c, Change("host", True, 1))
        c.set.assert_not_called()

    def test_no_bulk_host_write(self, _):
        for band in (None, -1, True, 2):
            with self.assertRaises(ValueError):
                Change("host", True, band).desired((True, False))

    def test_sibling_mismatch(self, _):
        c = Mock()
        c.get.side_effect = [wifi(True, False)] + [wifi(False, True)] * 3
        with self.assertRaises(RouterError):
            exchange(c, Change("host", True, 1))
        self.assertEqual(c.set.call_count, 1)

    def test_master_lan_without_wan(self, _):
        node = mesh_nodes([{"role": "master", "inet_status": "offline", "ip": "192.0.2.1"}])
        self.assertTrue(node["main"]["mesh_link"])
        self.assertEqual(node["main"]["ip"], "192.0.2.1")


class RebootTests(unittest.TestCase):
    master = {"role": "master", "device_id": "router"}
    sat = {"role": "slave", "device_id": "other"}

    def test_only_main(self):
        self.assertEqual(main_payload([self.sat, self.master]), {
            "operation": "reboot", "params": {"device_list": [{"device_id": "router"}]}})

    def test_ambiguous(self):
        for rows in ([], [self.sat], [self.master] * 2, [{"role": "master"}]):
            with self.assertRaises(ValueError):
                main_payload(rows)

    def test_single_frame(self):
        for error in (0, 1):
            tmp = Mock(PT_RESP=2, PT_PUSH=1)
            tmp._recv_tmp_packet.return_value = struct.pack(">BBHBBHIII", 0, 0, 0x4016, 2,
                                                           error, 4, 0, 0, 0)
            client = Mock(_txid=3, _seq=1)
            client.get.return_value = {"device_list": [self.master, self.sat]}
            with patch.dict(sys.modules, {"deco_local": Mock(tmp=tmp)}):
                if error:
                    with self.assertRaises(ValueError):
                        reboot_main(client)
                else:
                    reboot_main(client)
            client._chan.sendall.assert_called_once()
            self.assertEqual(json.loads(tmp._biz_wrap.call_args.args[3])["operation"], "reboot")
            tmp.busy.begin.assert_called_once()
