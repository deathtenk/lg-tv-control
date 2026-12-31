import unittest
from queue import Empty
from unittest.mock import Mock, patch

import lg_tv


class RegistrationTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.replies = self.client.send_message.return_value
        self.registered = {"type": "registered", "payload": {"client-key": "new"}}
        self.prompt = {"type": "response", "payload": {"pairingType": "PROMPT"}}

    def test_prompt_and_reconnect(self):
        store = {}
        self.replies.get.side_effect = [self.prompt, self.registered, self.registered]
        lg_tv.register_webos(self.client, store, 3)
        self.assertEqual(store, {"client_key": "new"})
        self.assertEqual(self.replies.get.call_args.kwargs["timeout"], 60)
        lg_tv.register_webos(self.client, store, 3)
        first, second = self.client.send_message.call_args_list
        self.assertNotIn("client-key", first.args[2])
        self.assertNotIn("signatures", first.args[2]["manifest"])
        self.assertNotIn("signed", first.args[2]["manifest"])
        self.assertEqual(first.args[2]["pairingType"], "PROMPT")
        self.assertCountEqual(
            first.args[2]["manifest"]["permissions"],
            [
                "READ_INPUT_DEVICE_LIST",
                "READ_RUNNING_APPS",
                "CONTROL_INPUT_TV",
                "CONTROL_DISPLAY",
                "LAUNCH",
            ],
        )
        self.assertEqual(second.args[2]["client-key"], "new")

    def test_rejection_preserves_key_and_stops_retries(self):
        self.replies.get.return_value = {"type": "error", "error": "403 Pairing rejected"}
        store = {"client_key": "old"}
        with patch.object(lg_tv, "WebOSClient", return_value=self.client) as factory:
            with self.assertRaisesRegex(lg_tv.PairingError, "403 Pairing rejected"):
                lg_tv.connect_webos("tv", store)
            factory.assert_called_once()
        self.client.close.assert_called_once()
        self.assertEqual(store["client_key"], "old")

    def test_timeout_before_and_after_prompt(self):
        self.replies.get.side_effect = [Empty(), self.prompt, Empty()]
        with self.assertRaises(TimeoutError):
            lg_tv.register_webos(self.client, {}, 3)
        with self.assertRaises(lg_tv.PairingError):
            lg_tv.register_webos(self.client, {}, 3)
