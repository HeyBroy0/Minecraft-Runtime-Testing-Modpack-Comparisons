import json
import os
import queue
import tempfile
import tomllib
import unittest
import zipfile
from pathlib import Path

from adapters.runtime_support import (
    apply_runtime_overlay,
    thread_cpu_deltas,
    validate_cpu_preflight,
    validate_runtime_metadata,
    validate_runtime_telemetry,
    verify_effective_worker_count,
)


class FakeProcess:
    def poll(self):
        return None


def overlay_fixture(root, version="0.2.6-hotfix+alpha-26.3"):
    mods = root / "mods"
    mods.mkdir(parents=True, exist_ok=True)
    jar = mods / "async.jar"
    with zipfile.ZipFile(jar, "w") as archive:
        archive.writestr("fabric.mod.json", json.dumps({
            "schemaVersion": 1,
            "id": "async",
            "version": version,
            "name": "Async",
        }))
    return {
        "mod_id": "async",
        "expected_version": "0.2.6-hotfix+alpha-26.3",
        "config_path": "config/async.toml",
        "settings": {
            "maxThreads": 3,
            "disabled": False,
            "enableAsyncSpawn": False,
            "enableAsyncRandomTicks": False,
        },
        "worker_setting": "maxThreads",
        "worker_count": 3,
        "worker_verification_regex": r"Initialized Pool with (?P<workers>\d+) threads",
        "worker_thread_prefix": "Async-Tick-Pool-Thread-",
    }


def valid_events(worker_count=3):
    events = []
    for index in range(10):
        events.append({
            "schema_version": 1,
            "event_type": "warmup_window",
            "index": index,
            "start_seconds": index * 30,
            "duration_seconds": 30,
            "monotonic_start_ns": 1_000_000_000 + index * 30_000_000_000,
            "monotonic_end_ns": 1_000_000_000 + (index + 1) * 30_000_000_000,
            "server_tick_start": index * 600,
            "server_tick_end": (index + 1) * 600,
            "completed_work": 30,
            "throughput_per_second": 1.0,
            "mspt_sample_count": 600,
            "mspt_mean_ms": 50.0,
            "mspt_p50_ms": 48.0,
            "mspt_p95_ms": 65.0,
            "mspt_p99_ms": 75.0,
            "tick_measurement_source": "MinecraftServer.tickServer/System.nanoTime",
            "jit_compilation_time_ms_available": True,
            "jit_compilation_time_ms_delta": 8,
            "queue_depth_start": 4,
            "queue_depth_end": 4,
            "active_workers_peak": worker_count,
        })
    events.extend([
        {
            "schema_version": 1,
            "event_type": "post_warmup",
            "duration_seconds": 120,
            "monotonic_start_ns": 301_000_000_000,
            "monotonic_end_ns": 421_000_000_000,
            "server_tick_start": 6000,
            "server_tick_end": 8400,
            "completed_work": 6000,
            "throughput_per_second": 50.0,
            "mspt_sample_count": 2400,
            "mspt_mean_ms": 50.0,
            "mspt_p50_ms": 48.0,
            "mspt_p95_ms": 65.0,
            "mspt_p99_ms": 75.0,
            "tick_measurement_source": "MinecraftServer.tickServer/System.nanoTime",
            "jit_compilation_time_ms_available": True,
            "jit_compilation_time_ms_delta": 12,
        },
        {
            "schema_version": 1,
            "event_type": "runtime_config",
            "effective_worker_count": worker_count,
        },
        {
            "schema_version": 1,
            "event_type": "workload_completion",
            "counters": {"completed_ai_actions": 900},
            "correctness_checks": {
                "no_duplicate_or_missing_actions": True,
                "final_state_matches_reference": True,
            },
            "reference_hashes": {
                "final_state_sha256": "a" * 64,
            },
        },
    ])
    return events


class RuntimeSupportTests(unittest.TestCase):
    def test_overlay_checks_exact_mod_version_and_applies_settings(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            overlay = overlay_fixture(root)
            applied = apply_runtime_overlay(root, overlay)
            config = (root / "config" / "async.toml").read_text(encoding="utf-8")
            self.assertIn("maxThreads = 3", config)
            self.assertIn("disabled = false", config)
            self.assertEqual(applied["worker_count"], 3)
            self.assertEqual(len(applied["sha256"]), 64)

    def test_overlay_rejects_wrong_pinned_mod_version(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            overlay = overlay_fixture(root, version="0.2.5")
            with self.assertRaisesRegex(ValueError, "pinned mod mismatch"):
                apply_runtime_overlay(root, overlay)

    def test_overlay_writes_root_settings_before_existing_toml_tables(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            overlay = overlay_fixture(root)
            config = root / "config" / "async.toml"
            config.parent.mkdir()
            config.write_text(
                "[unrelated]\nmaxThreads = 99\n",
                encoding="utf-8",
            )
            apply_runtime_overlay(root, overlay)
            parsed = tomllib.loads(config.read_text(encoding="utf-8"))
            self.assertEqual(parsed["maxThreads"], 3)
            self.assertFalse(parsed["enableAsyncRandomTicks"])
            self.assertEqual(parsed["unrelated"]["maxThreads"], 99)

    def test_overlay_rejects_ambiguous_duplicate_setting(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            overlay = overlay_fixture(root)
            config = root / "config" / "async.toml"
            config.parent.mkdir()
            config.write_text("maxThreads = 1\nmaxThreads = 2\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate root TOML setting"):
                apply_runtime_overlay(root, overlay)

    def test_worker_count_requires_runtime_diagnostic(self):
        overlay = {"mod_id": "async", "worker_count": 3,
                   "worker_verification_regex": r"Initialized Pool with (?P<workers>\d+) threads"}
        lines = queue.Queue()
        lines.put("Initialized Pool with 3 threads")
        self.assertEqual(verify_effective_worker_count(overlay, [], lines, FakeProcess()), 3)

    def test_worker_count_mismatch_fails_closed(self):
        overlay = {"mod_id": "async", "worker_count": 4,
                   "worker_verification_regex": r"Initialized Pool with (?P<workers>\d+) threads"}
        lines = queue.Queue()
        lines.put("Initialized Pool with 2 threads")
        with self.assertRaisesRegex(RuntimeError, "requested 4, runtime reported 2"):
            verify_effective_worker_count(overlay, [], lines, FakeProcess())

    def test_cpu_preflight_requires_quota_cpuset_and_affinity(self):
        good = validate_cpu_preflight({
            "cpu_quota_cores": 4.0,
            "cpuset_cpu_count": 4,
        }, required_cores=4, affinity_count=4)
        self.assertTrue(good["valid"])
        self.assertTrue(validate_cpu_preflight({
            "cpu_quota_cores": None,
            "cpuset_cpu_count": 4,
        }, 4, 4)["valid"])
        bad = validate_cpu_preflight({"cpu_quota_cores": 2.0, "cpuset_cpu_count": 8}, 4, 8)
        self.assertFalse(bad["valid"])
        self.assertTrue(any("quota" in item for item in bad["errors"]))
        missing = validate_cpu_preflight(None, 4, 4)
        self.assertFalse(missing["valid"])

    def test_thread_cpu_attribution_reports_worker_pool_deltas(self):
        start = {
            (10, 11): {"pid": 10, "tid": 11, "name": "Async-Tick-Pool-Thread-0", "cpu_seconds": 1.0},
            (10, 12): {"pid": 10, "tid": 12, "name": "Server thread", "cpu_seconds": 2.0},
        }
        end = {
            (10, 11): {"pid": 10, "tid": 11, "name": "Async-Tick-Pool-Thread-0", "cpu_seconds": 3.5},
            (10, 12): {"pid": 10, "tid": 12, "name": "Server thread", "cpu_seconds": 4.0},
            (10, 13): {"pid": 10, "tid": 13, "name": "new thread", "cpu_seconds": 1.0},
        }
        result = thread_cpu_deltas(start, end, {"async": "Async-Tick-Pool-Thread-"})
        self.assertTrue(result["supported"])
        self.assertEqual(result["matched_thread_count"], 2)
        self.assertEqual(result["cpu_seconds_by_pool"]["async"], 2.5)

    def test_runtime_metadata_requires_exact_hardware_jvm_mod_and_server_identity(self):
        metadata = {
            "hardware": {
                "processor": "Test CPU",
                "logical_cpu_count": 4,
                "physical_memory_bytes": 8_000_000_000,
            },
            "mods": [{
                "id": "async",
                "version": "0.2.6-hotfix+alpha-26.3",
                "sha256": "a" * 64,
            }],
            "jvm": {
                "version_output": ['openjdk version "25.0.1" 2025-10-21'],
                "probe_error": None,
            },
            "server": {
                "minecraft_version": "26.3",
                "loader": "fabric",
                "server_pack_sha256": "b" * 64,
            },
        }
        valid = validate_runtime_metadata(
            metadata, 25, "26.3", "b" * 64
        )
        self.assertTrue(valid["valid"], valid["errors"])
        self.assertEqual(valid["observed_java_major"], 25)

        invalid = validate_runtime_metadata(
            metadata, 21, "26.4", "c" * 64
        )
        self.assertFalse(invalid["valid"])
        self.assertTrue(any("JVM major mismatch" in item for item in invalid["errors"]))
        self.assertTrue(any("Minecraft version mismatch" in item for item in invalid["errors"]))
        self.assertTrue(any("server-pack SHA-256" in item for item in invalid["errors"]))

    def test_runtime_metadata_rejects_missing_mod_and_hardware_provenance(self):
        metadata = {
            "hardware": {"processor": None, "logical_cpu_count": 0, "physical_memory_bytes": None},
            "mods": [],
            "mod_metadata_error": "cannot read mods directory",
            "jvm": {"version_output": [], "probe_error": "java not found"},
            "server": {"minecraft_version": "26.3", "loader": "fabric", "server_pack_sha256": "bad"},
        }
        result = validate_runtime_metadata(metadata, 25, "26.3", "a" * 64)
        self.assertFalse(result["valid"])
        self.assertTrue(any("hardware metadata" in item for item in result["errors"]))
        self.assertTrue(any("Fabric mod metadata" in item for item in result["errors"]))
        self.assertTrue(any("JVM" in item for item in result["errors"]))

    def test_runtime_telemetry_accepts_measured_concurrency_without_worker_pool(self):
        events = valid_events()
        runtime_event = next(item for item in events if item["event_type"] == "runtime_config")
        runtime_event.pop("effective_worker_count")
        runtime_event["concurrency_factor"] = "concurrently_ticking_dimensions"
        runtime_event["concurrency_level"] = 3
        spec = {
            "schema_version": 1,
            "concurrency_factor": "concurrently_ticking_dimensions",
            "concurrency_level": 3,
            "required_counters": ["completed_ai_actions"],
            "required_correctness_checks": ["no_duplicate_or_missing_actions", "final_state_matches_reference"],
            "required_hashes": ["final_state_sha256"],
        }
        result = validate_runtime_telemetry(events, spec, [])
        self.assertTrue(result["valid"], result["errors"])

    def test_runtime_telemetry_derives_warmup_and_post_warmup_separately(self):
        spec = {
            "schema_version": 1,
            "warmup_duration_seconds": 300,
            "window_seconds": 30,
            "stable_windows_required": 3,
            "stability_tolerance_fraction": 0.05,
            "post_warmup_duration_seconds": 120,
            "required_counters": ["completed_ai_actions"],
            "required_correctness_checks": [
                "no_duplicate_or_missing_actions",
                "final_state_matches_reference",
            ],
            "required_hashes": ["final_state_sha256"],
        }
        result = validate_runtime_telemetry(valid_events(), spec, [3])
        self.assertTrue(result["valid"], result["errors"])
        metrics = result["metrics"]
        self.assertEqual(metrics["warmup_duration_seconds"], 300)
        self.assertEqual(metrics["warmup_real_elapsed_seconds"], 300.0)
        self.assertEqual(metrics["warmup_server_tick_delta"], 6000)
        self.assertEqual(metrics["warmup_server_ticks_per_real_second"], 20.0)
        self.assertEqual(metrics["warmup_completed_work_first_60_seconds"], 60)
        self.assertEqual(metrics["warmup_completed_work_first_300_seconds"], 300)
        self.assertEqual(metrics["warmup_time_to_steady_state_seconds"], 90)
        self.assertEqual(metrics["warmup_stable_throughput_per_second"], 1.0)
        self.assertEqual(metrics["post_warmup_real_elapsed_seconds"], 120.0)
        self.assertEqual(metrics["post_warmup_server_tick_delta"], 2400)
        self.assertEqual(metrics["post_warmup_server_ticks_per_real_second"], 20.0)
        self.assertEqual(metrics["post_warmup_completed_work"], 6000)
        self.assertEqual(metrics["post_warmup_throughput_per_second"], 50.0)


    def test_runtime_telemetry_keeps_wall_clock_and_minecraft_ticks_separate(self):
        spec = {
            "schema_version": 1,
            "required_counters": ["completed_ai_actions"],
            "required_correctness_checks": ["final_state_matches_reference"],
            "required_hashes": ["final_state_sha256"],
        }
        events = valid_events()
        # Simulate a server that advances only 12 game ticks per real second.
        for event in events:
            if event.get("event_type") == "warmup_window":
                event["server_tick_start"] = event["index"] * 360
                event["server_tick_end"] = (event["index"] + 1) * 360
            elif event.get("event_type") == "post_warmup":
                event["server_tick_start"] = 3600
                event["server_tick_end"] = 5040
        result = validate_runtime_telemetry(events, spec, [3])
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(result["metrics"]["warmup_real_elapsed_seconds"], 300.0)
        self.assertEqual(result["metrics"]["warmup_server_ticks_per_real_second"], 12.0)
        self.assertEqual(result["metrics"]["post_warmup_real_elapsed_seconds"], 120.0)
        self.assertEqual(result["metrics"]["post_warmup_server_ticks_per_real_second"], 12.0)

    def test_runtime_telemetry_rejects_declared_window_without_matching_real_time(self):
        spec = {
            "schema_version": 1,
            "required_counters": ["completed_ai_actions"],
            "required_correctness_checks": ["final_state_matches_reference"],
            "required_hashes": ["final_state_sha256"],
        }
        events = valid_events()
        events[0]["monotonic_end_ns"] -= 10_000_000_000
        result = validate_runtime_telemetry(events, spec, [3])
        self.assertFalse(result["valid"])
        self.assertTrue(any("monotonic wall duration" in item for item in result["errors"]))

    def test_runtime_telemetry_rejects_server_tick_counter_regression(self):
        spec = {
            "schema_version": 1,
            "required_counters": ["completed_ai_actions"],
            "required_correctness_checks": ["final_state_matches_reference"],
            "required_hashes": ["final_state_sha256"],
        }
        events = valid_events()
        events[4]["server_tick_end"] = 100
        result = validate_runtime_telemetry(events, spec, [3])
        self.assertFalse(result["valid"])
        self.assertTrue(any("server tick" in item for item in result["errors"]))

    def test_runtime_telemetry_rejects_incomplete_windows_and_counters(self):
        spec = {
            "schema_version": 1,
            "required_counters": ["completed_ai_actions"],
            "required_correctness_checks": ["final_state_matches_reference"],
            "required_hashes": ["final_state_sha256"],
        }
        events = valid_events()
        events.pop(2)
        events[-1]["counters"]["completed_ai_actions"] = 0
        events[-1]["correctness_checks"]["final_state_matches_reference"] = False
        result = validate_runtime_telemetry(events, spec, [3])
        self.assertFalse(result["valid"])
        self.assertTrue(any("warm-up windows" in item for item in result["errors"]))
        self.assertTrue(any("counter" in item for item in result["errors"]))
        self.assertTrue(any("correctness barrier" in item for item in result["errors"]))

    def test_runtime_telemetry_rejects_unknown_events_and_missing_barrier_contract(self):
        spec = {
            "schema_version": 1,
            "required_counters": [],
            "required_correctness_checks": [],
            "required_hashes": [],
        }
        events = valid_events()
        events.append({"schema_version": 1, "event_type": "guessed_tps_only"})
        result = validate_runtime_telemetry(events, spec, [3])
        self.assertFalse(result["valid"])
        self.assertTrue(any("unsupported event_type" in item for item in result["errors"]))
        self.assertTrue(any("required_counters" in item for item in result["errors"]))
        self.assertTrue(any("required_correctness_checks" in item for item in result["errors"]))
        self.assertTrue(any("required_hashes" in item for item in result["errors"]))

    def test_runtime_telemetry_rejects_bad_hash_and_worker_count(self):
        spec = {
            "schema_version": 1,
            "required_counters": ["completed_ai_actions"],
            "required_correctness_checks": ["final_state_matches_reference"],
            "required_hashes": ["final_state_sha256"],
        }
        events = valid_events(worker_count=2)
        events[-1]["reference_hashes"]["final_state_sha256"] = "not-a-hash"
        result = validate_runtime_telemetry(events, spec, [3])
        self.assertFalse(result["valid"])
        self.assertTrue(any("effective_worker_count" in item for item in result["errors"]))
        self.assertTrue(any("SHA-256" in item for item in result["errors"]))


if __name__ == "__main__":
    unittest.main()
