"""Offline contract tests. No network access."""

import sys
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components/deco_local"))
from client import Router, RouterError, exchange, local_address


def bands(low, high):
    return {"band2_4": {"guest": {"enable": low}}, "band5_1": {"guest": {"enable": high}}}


@patch("client.sleep", return_value=None)
class GuestTests(unittest.TestCase):
    def test_read_only(self, _):
        client = Mock()
        client.get.return_value = bands(True, False)
        self.assertEqual(exchange(client), (True, False))
        client.set.assert_not_called()

    def test_noop(self, _):
        client = Mock()
        client.get.return_value = bands(True, True)
        exchange(client, True)
        client.set.assert_not_called()

    def test_verified_changes(self, _):
        for target in (True, False):
            client = Mock()
            client.get.side_effect = [bands(False, True), bands(False, True), bands(target, target)]
            self.assertEqual(exchange(client, target), (target, target))
            client.set.assert_called_once_with(
                "guest_network_set", bands(target, target), confirm=True, allow_unverified=True
            )

    def test_ack_is_not_success(self, _):
        client = Mock()
        client.get.return_value = bands(False, False)
        with self.assertRaises(RouterError):
            exchange(client, True)
        self.assertEqual(client.set.call_count, 1)

    def test_invalid_state(self, _):
        client = Mock()
        client.get.return_value = bands("false", True)
        with self.assertRaises(RouterError):
            exchange(client, False)
        client.set.assert_not_called()

    def test_private_only(self, _):
        for value in ("example.org", "8.8.8.8", "127.0.0.1", "169.254.1.1", "::1"):
            with self.assertRaises(ValueError):
                local_address(value)
        self.assertEqual(local_address("10.0.0.1"), "10.0.0.1")

    def test_repr(self, _):
        self.assertNotIn("secret", repr(Router("10.0.0.1", "secret", "secret")))
