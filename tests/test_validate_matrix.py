import json
import re
import unittest
from pathlib import Path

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

    def test_checked_in_tick_sprint_pattern_matches_minecraft_26_3_output(self):
        matrix_path = Path(__file__).resolve().parents[1] / "configs" / "server-matrix.json"
        matrix = json.loads(matrix_path.read_text(encoding="utf-8"))
        scenario = matrix["scenarios"][0]
        pattern = scenario["metric_patterns"]["ticks_per_second"]
        line = "Sprint completed with 1375 ticks per second, or 0.73 ms per tick"
        match = re.search(pattern, line)
        self.assertIsNotNone(match)
        self.assertEqual(float(match.group("value")), 1375.0)
        self.assertEqual(scenario["derived_metrics"]["average_mspt"]["source_metric"], "ticks_per_second")

    def test_valid_matrix(self):
        self.assertEqual(validate(sample_matrix()), [])

    def test_accepts_multi_command_workload(self):
        matrix = sample_matrix()
        matrix["scenarios"][0].pop("benchmark_command")
        matrix["scenarios"][0]["benchmark_commands"] = [
            "/forceload add -112 -112 112 112",
            "/tick sprint 10000",
        ]
        self.assertEqual(validate(matrix), [])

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

    def test_validates_workload_setup_acknowledgements_and_expectations(self):
        matrix = sample_matrix()
        scenario = matrix["scenarios"][0]
        scenario["parameters"] = {"entity_count": 2}
        scenario["setup_output_checks"] = [{
            "metric_name": "entities_confirmed",
            "pattern": "Spawned entity",
            "expected_count": 2,
        }]
        scenario["work_metric_expectations"] = {
            "entities_confirmed": "entity_count"
        }
        self.assertEqual(validate(matrix), [])

    def test_rejects_malformed_workload_expectations(self):
        matrix = sample_matrix()
        scenario = matrix["scenarios"][0]
        scenario["parameters"] = {"entity_count": 2}
        scenario["setup_output_checks"] = [{
            "metric_name": "entities_confirmed",
            "pattern": "(",
            "expected_count": -1,
        }]
        scenario["work_metric_expectations"] = {
            "missing_metric": "not_a_parameter"
        }
        errors = validate(matrix)
        self.assertTrue(any("invalid setup check regex" in error for error in errors))
        self.assertTrue(any("expected_count must be a non-negative integer" in error for error in errors))
        self.assertTrue(any("is not captured" in error for error in errors))
        self.assertTrue(any("must reference a declared parameter" in error for error in errors))

    def test_rejects_scenario_without_baseline_and_candidate(self):
        matrix = sample_matrix()
        matrix["configurations"][1]["domains"] = ["other-domain"]
        errors = validate(matrix)
        self.assertTrue(any("must select a baseline and at least one candidate" in error for error in errors))


    def test_accepts_safe_local_pack_directory_path(self):
        matrix = sample_matrix()
        for index, config in enumerate(matrix["configurations"]):
            config["server_pack"].pop("url")
            config["server_pack"]["source_path"] = f"packs/config-{index}"
        self.assertEqual(validate(matrix), [])

    def test_rejects_local_pack_path_traversal(self):
        matrix = sample_matrix()
        matrix["configurations"][0]["server_pack"].pop("url")
        matrix["configurations"][0]["server_pack"]["source_path"] = "../outside"
        errors = validate(matrix)
        self.assertTrue(any("safe relative path" in error for error in errors))

    def test_management_protocol_required_by_workload_must_exist_on_every_selected_pack(self):
        matrix = sample_matrix()
        matrix["scenarios"][0]["runtime_requirements"] = {
            "require_management_protocol": True
        }
        for config in matrix["configurations"]:
            config["server_pack"]["management_protocol"] = {
                "credential_file": "mcrt-management.json",
                "expected_minecraft_version": "26.3",
                "expected_protocol": 777,
                "startup_timeout_seconds": 120,
            }
        self.assertEqual(validate(matrix), [])

        matrix["configurations"][1]["server_pack"].pop("management_protocol")
        errors = validate(matrix)
        self.assertTrue(any(
            "configuration candidate requires a server_pack.management_protocol" in error
            for error in errors
        ))

    def test_management_protocol_rejects_version_mismatch_and_unsafe_secret_path(self):
        matrix = sample_matrix()
        matrix["configurations"][0]["server_pack"]["management_protocol"] = {
            "credential_file": "../secret.json",
            "expected_minecraft_version": "26.2",
            "expected_protocol": 777,
            "startup_timeout_seconds": 120,
        }
        errors = validate(matrix)
        self.assertTrue(any("safe relative path" in error for error in errors))
        self.assertTrue(any("must match the matrix" in error for error in errors))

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
