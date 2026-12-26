import unittest

from scripts.validate_matrix import validate


def sample_matrix():
    return {
        "minecraft_version": "26.3",
        "loader": "fabric",
        "java_version": "25",
        "baseline_config": "baseline",
        "configurations": [
            {
                "id": "baseline",
                "domains": ["server-tick"],
                "server_pack": {
                    "url": "https://downloads.example.org/server.zip",
                    "sha256": "a" * 64,
                    "start_command": ["bash", "start.sh"],
                },
            },
            {
                "id": "candidate",
                "domains": ["server-tick"],
                "server_pack": {
                    "url": "https://downloads.example.org/candidate.zip",
                    "sha256": "b" * 64,
                    "start_command": ["bash", "start.sh"],
                },
            },
        ],
        "scenarios": [
            {
                "id": "ticks",
                "domain": "server-tick",
                "benchmark_command": "/tick sprint 100",
                "metric_patterns": {"mspt": r"Average: (?P<value>[0-9.]+)"},
            }
        ],
    }


class MatrixValidationTests(unittest.TestCase):
    def test_valid_matrix(self):
        self.assertEqual(validate(sample_matrix()), [])

    def test_rejects_missing_checksum_and_capture_group(self):
        matrix = sample_matrix()
        matrix["configurations"][0]["server_pack"] = {
            "url": "https://downloads.example.org/server.zip",
            "start_command": ["bash", "start.sh"],
        }
        matrix["scenarios"][0]["metric_patterns"] = {"mspt": "Average time"}
        errors = validate(matrix)
        self.assertTrue(any("sha256" in error for error in errors))
        self.assertTrue(any("capture group" in error for error in errors))

    def test_rejects_scenario_without_baseline_and_candidate(self):
        matrix = sample_matrix()
        matrix["configurations"][1]["domains"] = ["other-domain"]
        errors = validate(matrix)
        self.assertTrue(any("must select a baseline and at least one candidate" in error for error in errors))

    def test_default_readiness_regex_is_valid(self):
        matrix = sample_matrix()
        for config in matrix["configurations"]:
            config["server_pack"].pop("ready_regex", None)
        self.assertEqual(validate(matrix), [])

    def test_malformed_domains_are_reported_without_crashing(self):
        matrix = sample_matrix()
        matrix["configurations"][0]["domains"] = None
        errors = validate(matrix)
        self.assertTrue(any("domains must be a non-empty string array" in error for error in errors))

    def test_rejects_credential_bearing_or_non_https_urls(self):
        matrix = sample_matrix()
        matrix["configurations"][0]["server_pack"]["url"] = "http://user:pass@example.org/server.zip"
        errors = validate(matrix)
        self.assertTrue(any("HTTPS URL without embedded credentials" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
