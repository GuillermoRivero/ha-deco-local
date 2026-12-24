"""Synthetic mesh fixtures without real router identifiers."""

from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components/deco_local"))
from monitor import mesh_nodes, read_metrics


class MeshTests(unittest.TestCase):
    def setUp(self):
        self.master = dict(device_id="main-id", role="master", inet_status="online")
        self.sat = dict(
            device_id="sat-id", role="slave", nickname="kitchen", device_model="X55",
            hardware_ver="3.0", software_ver="test", group_status="connected",
            inet_status="online", parent_device_id="main-id", mac="sensitive",
            connection_type=["band2_4", "band5"], signal_strength={"band2_4": -58, "band5": -69},
            rx_rate_list={"band2_4": "154", "band5": "864"},
            tx_rate_list={"band2_4": "129", "band5": 720},
        )

    def satellite(self, **changes):
        return next(iter(mesh_nodes([{**self.sat, **changes}]).values()))

    def test_bands_units_and_metadata(self):
        n = self.satellite()
        self.assertEqual((n["signal_2_4"], n["signal_5"]), (-58, -69))
        self.assertEqual((n["rx_2_4"], n["rx_5"], n["tx_2_4"], n["tx_5"]), (154, 864, 129, 720))
        self.assertEqual((n["model"], n["hardware"], n["firmware"]), ("X55", "3.0", "test"))
        self.assertNotIn("sensitive", str(n))

    def test_room_and_order_do_not_define_identity(self):
        a = mesh_nodes([self.master, self.sat, self.sat])
        b = mesh_nodes([dict(self.sat, nickname="office"), self.master])
        self.assertEqual(set(a), set(b))
        self.assertEqual(len(a), 2)
        self.assertNotIn("sat-id", str(a))
        self.assertNotIn("signal_5", a["main"])
        self.assertEqual(mesh_nodes([{}, None, {"role": "slave"}]), {})

    def test_no_stale_readings_after_disconnect(self):
        n = self.satellite(group_status="disconnected")
        self.assertFalse(n["mesh_link"])
        self.assertFalse(n["internet"])
        self.assertNotIn("rx_5", n)

    def test_mesh_up_internet_down(self):
        n = self.satellite(inet_status="offline")
        self.assertTrue(n["mesh_link"])
        self.assertFalse(n["internet"])

    def test_ethernet_and_single_band(self):
        n = self.satellite(connection_type=["wired"])
        self.assertTrue(n["mesh_link"])
        self.assertNotIn("signal_5", n)
        self.assertNotIn("rx_2_4", n)
        n = self.satellite(connection_type=["band5"])
        self.assertEqual(n["signal_5"], -69)
        self.assertNotIn("signal_2_4", n)

    def test_invalid_signal_and_rates(self):
        n = self.satellite(signal_strength={"band5": 0, "band2_4": True},
                           rx_rate_list={"band5": "nan", "band2_4": "-1"},
                           tx_rate_list={"band5": None, "band2_4": "inf"})
        for key in ("signal_5", "signal_2_4", "rx_5", "rx_2_4", "tx_5", "tx_2_4"):
            self.assertIsNone(n[key])

    def test_parent_and_reused_read(self):
        c = Mock()
        child = dict(self.sat, device_id="child", parent_device_id="sat-id")
        c.get.side_effect = {"device_list": {"device_list": [child, self.sat, self.master]}}.__getitem__
        nodes = {}
        self.assertTrue(read_metrics(c, nodes)["internet"])
        self.assertEqual(len(nodes), 3)
        self.assertIn(next(iter(nodes.values()))["parent"], nodes)
        self.assertEqual(sum(call.args == ("device_list",) for call in c.get.call_args_list), 1)
        c.set.assert_not_called()
