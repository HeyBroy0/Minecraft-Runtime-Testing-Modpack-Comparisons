import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

from scripts.validate_matrix import (
    validate,
    validate_runtime_overlay,
    validate_runtime_requirements,
    validate_runtime_telemetry_spec,
)


class RuntimeConfigurationValidationTests(unittest.TestCase):
    def test_accepts_exact_pinned_async_overlay_contract(self):
        overlay = {
            "mod_id": "async",
            "expected_version": "0.2.6-hotfix+alpha-26.3",
            "config_path": "config/async.toml",
            "worker_count": 3,
            "worker_setting": "maxThreads",
            "settings": {
                "maxThreads": 3,
                "disabled": False,
                "enableAsyncSpawn": False,
                "enableAsyncRandomTicks": False,
            },
            "worker_verification_regex": r"Initialized Pool with (?P<workers>\d+) threads",
            "worker_thread_prefix": "Async-Tick-Pool-Thread-",
            "overlay_file": "configs/runtime-overlays/async/entity-ai-workers-3.toml",
        }
        self.assertEqual(validate_runtime_overlay(overlay, "async.worker3"), [])

    def test_rejects_wrong_worker_setting_and_missing_capture_group(self):
        overlay = {
            "mod_id": "async",
            "expected_version": "0.2.6",
            "config_path": "config/async.toml",
            "worker_count": 4,
            "worker_setting": "maxThreads",
            "settings": {"maxThreads": 3},
            "worker_verification_regex": r"Initialized Pool with (\d+) threads",
            "worker_thread_prefix": "Async-Tick-Pool-Thread-",
        }
        errors = validate_runtime_overlay(overlay, "async.worker4")
        self.assertTrue(any("worker_setting" in error for error in errors))
        self.assertTrue(any("named 'workers'" in error for error in errors))

    def test_rejects_path_traversal_and_invalid_worker_count(self):
        overlay = {
            "mod_id": "c2me-base",
            "expected_version": "0.4.2-alpha.0.134+26.3",
            "config_path": "../outside.toml",
            "worker_count": 5,
            "worker_setting": "globalExecutorParallelism",
            "settings": {"globalExecutorParallelism": 5},
            "worker_verification_regex": r"Global Executor Parallelism: (?P<workers>\d+) configured,",
            "worker_thread_prefix": "c2me-worker-",
            "overlay_file": "../outside.toml",
        }
        errors = validate_runtime_overlay(overlay, "c2me.worker5")
        self.assertTrue(any("safe relative path" in error for error in errors))
        self.assertTrue(any("one of 1, 2, 3, 4, 8, or 12" in error for error in errors))

    def test_runtime_metadata_pins_jvm_and_minecraft_versions(self):
        self.assertEqual(validate_runtime_requirements({
            "require_runtime_metadata": True,
            "expected_java_major": 25,
            "expected_minecraft_version": "26.3",
        }, "c2me-cold-generation"), [])
        errors = validate_runtime_requirements({
            "require_runtime_metadata": "yes",
            "expected_java_major": "25",
            "expected_minecraft_version": "",
        }, "c2me-cold-generation")
        self.assertTrue(any("require_runtime_metadata" in item for item in errors))
        self.assertTrue(any("expected_java_major" in item for item in errors))
        self.assertTrue(any("expected_minecraft_version" in item for item in errors))

    def test_runtime_telemetry_requires_nonempty_bridge_and_correctness_contract(self):
        spec = {
            "schema_version": 1,
            "warmup_duration_seconds": 300,
            "window_seconds": 30,
            "stable_windows_required": 3,
            "stability_tolerance_fraction": 0.05,
            "post_warmup_duration_seconds": 120,
            "warmup_commands": ["/mcrt warmup start"],
            "required_counters": ["chunks_completed"],
            "required_correctness_checks": ["coordinate_sets_match"],
            "required_hashes": ["generation_manifest_sha256"],
            "counter_expectations": {"chunks_requested": 225},
        }
        self.assertEqual(validate_runtime_telemetry_spec(spec, "chunk-generation"), [])
        spec["warmup_commands"] = []
        spec["required_hashes"] = []
        errors = validate_runtime_telemetry_spec(spec, "chunk-generation")
        self.assertTrue(any("warmup_commands" in error for error in errors))
        self.assertTrue(any("required_hashes" in error for error in errors))

    def test_server_matrix_keeps_uninstrumented_gameplay_scenarios_blocked(self):
        matrix = json.loads(
            (ROOT / "configs" / "server-matrix.json").read_text(encoding="utf-8")
        )
        self.assertEqual(validate(matrix), [])
        redstone = next(item for item in matrix["scenarios"] if item["id"] == "redstone-clock")
        del redstone["dispatch_blocked"]
        errors = validate(matrix)
        self.assertTrue(any("dispatch_blocked must remain true" in item for item in errors))

    def test_management_protocol_requirement_is_boolean_and_optional(self):
        self.assertEqual(validate_runtime_requirements({
            "require_management_protocol": True
        }, "tick-sprint"), [])
        errors = validate_runtime_requirements({
            "require_management_protocol": "enabled"
        }, "tick-sprint")
        self.assertTrue(any("require_management_protocol" in item for item in errors))

    def test_runtime_requirements_reject_thread_pools_without_attribution(self):
        errors = validate_runtime_requirements({
            "required_cpu_cores": 4,
            "require_worker_verification": True,
            "require_per_thread_cpu": False,
            "required_thread_pools": ["async"],
        }, "entity-ai")
        self.assertTrue(any("required_thread_pools" in error for error in errors))

    def test_runtime_requirements_accept_four_core_linux_preflight_contract(self):
        self.assertEqual(validate_runtime_requirements({
            "required_cpu_cores": 4,
            "require_worker_verification": True,
            "require_per_thread_cpu": True,
            "required_thread_pools": ["c2me-base"],
        }, "chunk-generation"), [])

    def test_accepts_extended_worker_pool_sizes(self):
        for workers in (8, 12):
            overlay = {
                "mod_id": "c2me-base",
                "expected_version": "0.4.2-alpha.0.134+26.3",
                "config_path": "config/c2me.toml",
                "worker_count": workers,
                "worker_setting": "globalExecutorParallelism",
                "settings": {"globalExecutorParallelism": workers},
                "worker_verification_regex": r"Global Executor Parallelism: (?P<workers>\\d+) configured,",
                "worker_thread_prefix": "c2me-worker-",
            }
            self.assertEqual(validate_runtime_overlay(overlay, f"c2me.worker{workers}"), [])


if __name__ == "__main__":
    unittest.main()
