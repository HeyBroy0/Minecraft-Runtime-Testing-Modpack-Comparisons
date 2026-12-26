import unittest
from scripts.validate_matrix import validate

class MatrixValidationTests(unittest.TestCase):
    def test_valid_matrix(self):
        matrix = {
            "baseline_config": "baseline",
            "configurations": [{"id": "baseline", "server_pack": {
                "url": "https://downloads.example.org/server.zip", "sha256": "a" * 64,
                "start_command": ["bash", "start.sh"]}}],
            "scenarios": [{"id": "ticks", "benchmark_command": "/tick sprint 100",
                "metric_patterns": {"mspt": r"Average: (?P<value>[0-9.]+)"}}]
        }
        self.assertEqual(validate(matrix), [])

    def test_rejects_missing_checksum_and_capture_group(self):
        matrix = {
            "baseline_config": "baseline",
            "configurations": [{"id": "baseline", "server_pack": {"url": "https://example.invalid"}}],
            "scenarios": [{"id": "ticks", "benchmark_command": "/tick sprint 100",
                "metric_patterns": {"mspt": "Average time"}}]
        }
        errors = validate(matrix)
        self.assertTrue(any("sha256" in x for x in errors))
        self.assertTrue(any("capture group" in x for x in errors))

if __name__ == "__main__": unittest.main()
