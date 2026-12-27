import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class RedstoneSetupMessageTests(unittest.TestCase):
    def test_both_supported_minecraft_placement_messages_are_counted(self):
        for relative_path in ("configs/server-matrix.json", "configs/server-matrix-suite.json"):
            matrix = json.loads((ROOT / relative_path).read_text(encoding="utf-8"))
            scenario = next(row for row in matrix["scenarios"] if row["id"] == "redstone-clock")
            check = next(row for row in scenario["setup_output_checks"] if row["metric_name"] == "observer_blocks_placed_confirmed")
            pattern = re.compile(check["pattern"], re.IGNORECASE)
            self.assertIsNotNone(pattern.search("Block placed at -18, 80, 0"), relative_path)
            self.assertIsNotNone(
                pattern.search("System chat: Changed the block at -18, 80, 0"),
                relative_path,
            )


if __name__ == "__main__":
    unittest.main()
