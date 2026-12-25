"""Offline traffic, access and priority checks using synthetic clients."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch

pkg = types.ModuleType("deco_test")
pkg.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components/deco_local")]
sys.modules[pkg.__name__] = pkg
from deco_test.traffic import Usage, read_traffic
from deco_test.policy import Policy, PolicyError, apply_policy

HA = "02:00:00:00:00:01"
MAC = "02:00:00:00:00:02"
NODE = "02:00:00:00:00:03"


class TestUsage(unittest.TestCase):
    def setUp(self):
        self.usage = Usage({}, 120, 85)
        self.now = datetime(2026, 12, 31, 23, 59, tzinfo=timezone.utc)

    def sample(self, offset, load=90, rate=1000):
        m = {"up_load": load, "down_load": 3, "total_up": rate, "total_down": 0}
        self.usage.sample(m, self.now + timedelta(seconds=offset))
        return m

    def test_saturation(self):
        self.assertFalse(self.sample(0)["saturated"])
        self.assertTrue(self.sample(120, 85)["saturated"])
        self.assertFalse(self.sample(240, 40)["saturated"])

    def test_rollover(self):
        self.sample(0)
        data = self.sample(120)
        self.assertEqual(data["daily"], 0.06)
        self.assertEqual(data["monthly"], 0.06)

    def test_partial_midnight(self):
        self.sample(0, rate=0)
        self.assertEqual(self.sample(120, rate=1200)["daily"], 0.054)

    def test_missing(self):
        self.sample(0)
        self.usage.sample({}, self.now + timedelta(seconds=60))
        m = self.sample(120)
        self.assertFalse(m["saturated"])
        self.assertEqual(m["daily"], 0)

    def test_gap(self):
        self.sample(0)
        self.assertFalse(self.sample(1000)["saturated"])
        self.assertEqual(self.sample(1120)["daily"], 0.12)

    def test_restore(self):
        self.sample(0)
        self.sample(120)
        self.usage = Usage(dict(self.usage.saved), 120, 85)
        self.assertEqual(self.sample(240)["monthly"], 0.06)

    def test_complete_sample(self):
        c = Mock()
        c.get.side_effect = {
            "device_list_speed": {"device_list_speed": [{"device_id": "node", "up_speed": 5}]},
            "blocked_list": {"client_list": [MAC]},
            "reservations": {"reservation_list": [{"mac": HA, "ip": "192.0.2.1"}]},
            "qos_bandwidth": {"enable": True, "has_set_bandwidth": True, "upstream_bandwidth": 1024},
            "led_schedule": {"enable": True, "time_begin": 1320, "time_end": 420},
        }.__getitem__
        m = {"total_clients": 1}
        nodes = {"main": {"mesh_link": True}}
        rows = {HA: {"online": True, "up_speed": 128, "down_speed": 20}}
        read_traffic(c, {"master": "node"}, m, nodes, rows)
        self.assertEqual(m["up_load"], 100)
        self.assertEqual(m["led_details"]["time_begin"], "22:00")
        self.assertEqual(nodes["main"]["up_speed"], 5)
        self.assertTrue(rows[MAC]["blocked"])
        self.assertTrue(rows[HA]["reserved"])
        self.assertNotIn("online", rows[MAC])

    def test_missing_endpoints(self):
        c = Mock()
        c.get.side_effect = TimeoutError()
        m = {"total_clients": 1}
        read_traffic(c, {}, m, {}, {})
        for key in ("reserved", "blocked", "total_up", "up_load", "qos", "led"):
            self.assertNotIn(key, m)


class TestControls(unittest.TestCase):
    def setUp(self):
        self.c = Mock()
        self.c._ssh.sock.getsockname.return_value = ("192.0.2.1", 1)
        self.data = {
            "blocked_list": {"client_list": []},
            "device_list": {"device_list": [{"mac": NODE}]},
            "access_control_mode": {"access_control_mode": "block_list"},
            "client_list": {"client_list": [
                {"mac": HA, "ip": "192.0.2.1", "online": True},
                {"mac": MAC, "ip": "192.0.2.2", "name": "VFY=", "enable_priority": False},
            ]},
            "qos_bandwidth": {"enable": True, "has_set_bandwidth": True},
        }
        self.c.get.side_effect = self.data.__getitem__
        p = patch("deco_test.policy.send_request")
        self.send = p.start()
        self.addCleanup(p.stop)

    def test_block(self):
        apply_policy(self.c, Policy(MAC, "blocked", True))
        self.send.assert_called_once_with(self.c, 0x4017, "block", {
            "client_list": [{"mac": MAC, "name": "VFY=", "client_type": "other"}]})

    def test_unblock_offline(self):
        self.data["blocked_list"]["client_list"] = [{"mac": MAC}]
        del self.data["client_list"]
        apply_policy(self.c, Policy(MAC, "blocked", False))
        self.send.assert_called_once_with(self.c, 0x4019, "unblock", {"client_list": [MAC]})

    def test_protect_host(self):
        with self.assertRaises(PolicyError):
            apply_policy(self.c, Policy(HA, "blocked", True))
        self.send.assert_not_called()

    def test_protect_mesh(self):
        self.data["device_list"]["device_list"].append({"mac": MAC})
        with self.assertRaises(PolicyError):
            apply_policy(self.c, Policy(MAC, "blocked", True))
        self.send.assert_not_called()

    def test_no_access_mode_change(self):
        self.data["access_control_mode"]["access_control_mode"] = "allow_list"
        with self.assertRaises(PolicyError):
            apply_policy(self.c, Policy(MAC, "blocked", True))
        self.send.assert_not_called()

    def test_priority(self):
        for enable in (True, False):
            self.data["client_list"]["client_list"][1]["enable_priority"] = not enable
            apply_policy(self.c, Policy(MAC, "priority", enable))
            self.assertEqual(self.send.call_args.args[1:3], (0x4013, "set"))
            row = self.send.call_args.args[3]["client_list"][0]
            self.assertEqual((row["enable_priority"], row["time_period"]), (enable, -1))
        self.assertEqual(self.send.call_count, 2)

    def test_no_qos(self):
        self.data["qos_bandwidth"]["enable"] = False
        with self.assertRaises(PolicyError):
            apply_policy(self.c, Policy(MAC, "priority", True))
        self.send.assert_not_called()

    def test_no_op(self):
        apply_policy(self.c, Policy(MAC, "priority", False))
        apply_policy(self.c, Policy(MAC, "blocked", False))
        self.send.assert_not_called()

    def test_duplicate(self):
        self.data["client_list"]["client_list"].append({"mac": MAC})
        with self.assertRaises(PolicyError):
            apply_policy(self.c, Policy(MAC, "blocked", True))
        self.send.assert_not_called()
