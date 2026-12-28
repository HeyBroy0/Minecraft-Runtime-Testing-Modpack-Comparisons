import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from adapters.minecraft_management import (
    ManagementProtocolError,
    _loopback_endpoint,
    probe_server,
    read_credentials,
)


class ManagementProtocolTests(unittest.TestCase):
    def response(self, *, started=True, version="26.3", protocol=777):
        return {
            "jsonrpc": "2.0",
            "id": 1,
            "result": {
                "players": [{"id": "uuid", "name": "MCRT0001"}],
                "started": started,
                "version": {"name": version, "protocol": protocol},
            },
        }

    @patch("adapters.minecraft_management.connect")
    def test_queries_native_26_3_msmp_status(self, connect_mock):
        socket = MagicMock()
        socket.__enter__.return_value = socket
        socket.recv.return_value = json.dumps(self.response())
        connect_mock.return_value = socket
        result = probe_server("ws://127.0.0.1:25585/", "s" * 40)
        self.assertTrue(result["ready"])
        self.assertEqual(result["minecraft_protocol"], 777)
        self.assertEqual(result["player_count"], 1)
        kwargs = connect_mock.call_args.kwargs
        self.assertEqual(kwargs["additional_headers"]["Authorization"], "Bearer " + "s" * 40)
        self.assertEqual(kwargs["subprotocols"], ["minecraft-v1"])
        request = json.loads(socket.send.call_args.args[0])
        self.assertEqual(request["method"], "minecraft:server/status")

    @patch("adapters.minecraft_management.connect")
    def test_rejects_wrong_game_or_protocol_version(self, connect_mock):
        socket = MagicMock()
        socket.__enter__.return_value = socket
        socket.recv.return_value = json.dumps(self.response(protocol=776))
        connect_mock.return_value = socket
        with self.assertRaisesRegex(ManagementProtocolError, "protocol mismatch"):
            probe_server("ws://127.0.0.1:25585/", "s" * 40)

    @patch("adapters.minecraft_management.connect")
    def test_rejects_server_not_started(self, connect_mock):
        socket = MagicMock()
        socket.__enter__.return_value = socket
        socket.recv.return_value = json.dumps(self.response(started=False))
        connect_mock.return_value = socket
        from adapters.minecraft_management import ManagementProtocolUnavailable
        with self.assertRaises(ManagementProtocolUnavailable):
            probe_server("ws://127.0.0.1:25585/", "s" * 40)

    def test_rejects_non_loopback_endpoint(self):
        with self.assertRaisesRegex(ValueError, "loopback"):
            _loopback_endpoint("8.8.8.8", 25585)
        with self.assertRaisesRegex(ValueError, "loopback"):
            _loopback_endpoint("0.0.0.0", 25585)

    def test_reads_secret_only_from_server_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "mcrt-management.json").write_text(json.dumps({
                "host": "127.0.0.1",
                "port": 25585,
                "secret": "x" * 40,
            }), encoding="utf-8")
            (root / "mcrt-management.json").chmod(0o600)
            credentials = read_credentials(root)
            self.assertEqual(credentials["endpoint"], "ws://127.0.0.1:25585/")
            self.assertEqual(credentials["secret"], "x" * 40)

    def test_rejects_path_traversal_credentials_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "relative path"):
                read_credentials(Path(temporary), "../management.json")


if __name__ == "__main__":
    unittest.main()
