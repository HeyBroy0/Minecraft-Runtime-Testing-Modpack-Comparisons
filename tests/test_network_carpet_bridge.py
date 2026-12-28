import unittest
from pathlib import Path


class NetworkCarpetBridgeTests(unittest.TestCase):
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
