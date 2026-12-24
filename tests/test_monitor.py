"""Synthetic TMP responses for Deco Local. No network or credentials."""

from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components/deco_local"))
from monitor import read_metrics


class MonitoringTests(unittest.TestCase):
    def setUp(self):
        self.payload = {
            "device_list": {"device_list": [
                {"device_id": "a", "role": "slave", "inet_status": "offline"},
                {"device_id": "b", "role": "master", "inet_status": "online"},
            ]},
            "wan_lan_status": {
                "wan": {"dial_type": "dynamic_ip", "ip_info": {"ip": "100.64.0.5"}},
                "lan": {"ip_info": {"ip": "10.0.0.1"}},
            },
            "device_resource_info": {"device_list": [
                {"device_id": "a", "memory_usage": 1, "memory_total": 3, "cpu_usage": 95},
                {"device_id": "b", "memory_usage": 2, "memory_total": 3, "cpu_usage": 0},
            ]},
            "client_list": {"client_list": []},
        }
        self.client = Mock()
        self.client.get.side_effect = self.payload.__getitem__

    def read(self):
        result = read_metrics(self.client)
        self.client.set.assert_not_called()
        return result

    def test_only_master(self):
        result = self.read()
        self.assertIs(result["internet"], True)
        self.assertEqual(result["cpu_usage"], 0)
        self.assertEqual(result["memory_usage"], 66.7)
        self.assertEqual(result["connection_type"], "dynamic_ip")
        self.assertEqual(result["wan_ipv4"], "100.64.0.5")
        self.assertEqual(result["lan_ipv4"], "10.0.0.1")
        self.assertEqual(self.client.get.call_count, 4)

    def test_offline_not_same_as_missing(self):
        self.payload["device_list"]["device_list"][1]["inet_status"] = "offline"
        self.assertIs(self.read()["internet"], False)
        del self.payload["device_list"]
        result = self.read()
        self.assertIsNone(result.get("internet"))
        self.assertNotIn("cpu_usage", result)
        self.assertEqual(result["total_clients"], 0)

    def test_exclusive_categories(self):
        self.payload["client_list"]["client_list"] = [
            {"online": True, "interface": kind, "wire_type": wire, "name": "private"}
            for kind, wire in (("main", "wired"), ("main", "wireless"),
                               ("iot", "wireless"), ("guest", "wireless"),
                               ("other", "wireless"))
        ] + [{"online": False, "wire_type": "wired"}]
        result = self.read()
        self.assertEqual(result["total_clients"], 5)
        for key in ("wired", "guest", "main", "iot", "other"):
            self.assertEqual(result[key + "_clients"], 1)
        self.assertNotIn("private", str(result))

    def test_missing_endpoint_does_not_zero_counts(self):
        del self.payload["client_list"]
        result = self.read()
        self.assertNotIn("total_clients", result)
        self.assertEqual(result["memory_usage"], 66.7)

    def test_malformed_data(self):
        self.payload["client_list"]["client_list"] = [{"online": "false"}]
        self.payload["wan_lan_status"]["wan"]["ip_info"]["ip"] = "invalid"
        self.payload["device_resource_info"]["device_list"][1].update(
            cpu_usage=101, memory_total=0
        )
        result = self.read()
        self.assertNotIn("total_clients", result)
        self.assertIsNone(result["wan_ipv4"])
        self.assertEqual(result["lan_ipv4"], "10.0.0.1")
        self.assertNotIn("memory_usage", result)
        self.assertNotIn("cpu_usage", result)
        self.assertTrue(result["internet"])
