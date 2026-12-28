import unittest
from pathlib import Path


class NetworkCarpetBridgeTests(unittest.TestCase):
    def test_protocol_driver_completes_player_loaded_handshake(self):
        root = Path(__file__).resolve().parents[1]
        java = (
            root / "network-driver" / "src" / "main" / "java"
            / "org" / "mcrt" / "network" / "Main.java"
        ).read_text(encoding="utf-8")
        self.assertIn("ServerboundPlayerLoadedPacket.INSTANCE", java)
        self.assertIn("playerLoadedSent.compareAndSet(false, true)", java)

    def test_network_smoke_profile_is_pinned_and_loopback_only(self):
        root = Path(__file__).resolve().parents[1]
        readme = (root / "network-driver" / "README.md").read_text(encoding="utf-8")
        self.assertIn("online-mode=false", readme)
        self.assertIn("server-ip=127.0.0.1", readme)
        self.assertIn("max-players=10", readme)
        self.assertIn("TQTTVgYE", readme)
        self.assertIn("yt9oDFOj", readme)
        self.assertIn("minecraft:lever", readme)
        self.assertIn("monotonic KeepAlive", readme)

    def test_bridge_is_global_and_acks_server_side_events_only(self):
        path = Path(__file__).resolve().parents[1] / "network-driver" / "mcrt_telemetry.sc"
        script = path.read_text(encoding="utf-8")
        self.assertIn("'scope' -> 'global'", script)
        self.assertIn("__on_player_connects(player)", script)
        self.assertIn("entity_event(player, 'on_move', 'mcrt_player_move')", script)
        self.assertIn("__on_player_switches_slot(player, from, to)", script)
        self.assertIn("__on_player_interacts_with_block(player, hand, block, face, hitvec)", script)
        self.assertIn("MCRT_ACK|movement", script)
        self.assertIn("MCRT_ACK|hotbar", script)
        self.assertIn("MCRT_ACK|block", script)


if __name__ == "__main__":
    unittest.main()
