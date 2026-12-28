import hashlib
import json
import os
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from adapters import server


class ServerAdapterTests(unittest.TestCase):

    def test_parse_linux_cpu_set_ranges(self):
        self.assertEqual(server.parse_cpu_set("0-3,6,8-9"), 7)
        self.assertEqual(server.parse_cpu_set("2"), 1)
        self.assertEqual(server.parse_cpu_set(""), 0)

    def test_parse_cgroup_cpu_quota(self):
        self.assertEqual(server.parse_cpu_quota("200000 100000"), 2.0)
        self.assertIsNone(server.parse_cpu_quota("max 100000"))
        with self.assertRaises(ValueError):
            server.parse_cpu_quota("100000")

    def test_add_cgroup_interval_metrics_reports_throttling_deltas(self):
        start = {
            "cpu_quota_cores": 4.0,
            "cpuset_cpu_count": 4,
            "cpu_usage_usec": 1_000_000,
            "cpu_nr_periods": 100,
            "cpu_nr_throttled": 4,
            "cpu_throttled_usec": 200_000,
            "cpu_pressure_some_total_usec": 50_000,
            "memory_max_bytes": 8_000_000,
            "memory_current_bytes": 3_000_000,
            "memory_event_oom": 0,
            "memory_event_oom_kill": 0,
        }
        end = {
            "cpu_quota_cores": 4.0,
            "cpuset_cpu_count": 4,
            "cpu_usage_usec": 3_500_000,
            "cpu_nr_periods": 160,
            "cpu_nr_throttled": 19,
            "cpu_throttled_usec": 1_100_000,
            "cpu_pressure_some_total_usec": 450_000,
            "memory_max_bytes": 8_000_000,
            "memory_current_bytes": 3_500_000,
            "memory_event_oom": 0,
            "memory_event_oom_kill": 0,
        }
        metrics = {}
        server.add_cgroup_interval_metrics(metrics, start, end)
        self.assertEqual(metrics["benchmark_cgroup_cpu_quota_cores"], 4.0)
        self.assertEqual(metrics["benchmark_cgroup_cpuset_cpu_count"], 4)
        self.assertEqual(metrics["benchmark_cgroup_cpu_usage_seconds"], 2.5)
        self.assertEqual(metrics["benchmark_cgroup_cpu_throttled_seconds"], 0.9)
        self.assertEqual(metrics["benchmark_cgroup_cpu_throttled_periods"], 15)
        self.assertEqual(metrics["benchmark_cgroup_cpu_pressure_some_seconds"], 0.4)
        self.assertEqual(metrics["benchmark_cgroup_memory_current_delta_bytes"], 500_000)



    def test_setup_acknowledgement_waits_for_all_delayed_success_messages(self):
        class FakeProcess:
            def poll(self):
                return None

        class DelayedQueue(__import__("queue").Queue):
            def __init__(self, delayed_line):
                super().__init__()
                self.delayed_line = delayed_line
                self.sent_delayed_line = False

            def get(self, *args, **kwargs):
                if self.empty() and not self.sent_delayed_line:
                    self.sent_delayed_line = True
                    self.put(self.delayed_line)
                return super().get(*args, **kwargs)

        lines = DelayedQueue("System chat: Changed the block at 16, 80, 0")
        for index in range(23):
            lines.put(f"System chat: Changed the block at {index}, 80, 0")
        scenario = {
            "setup_wait_seconds": 0,
            "setup_timeout_seconds": 1,
            "setup_output_checks": [{
                "metric_name": "observer_blocks_placed_confirmed",
                "pattern": r"Changed the block at",
                "expected_count": 24,
            }],
        }

        captured, metrics = server.collect_setup_output(lines, FakeProcess(), scenario)
        self.assertEqual(metrics["observer_blocks_placed_confirmed"], 24)
        self.assertEqual(metrics["setup_output_lines_captured"], 24)
        self.assertEqual(len(captured), 24)
        self.assertTrue(lines.sent_delayed_line)

    def test_setup_acknowledgement_fails_closed_after_timeout(self):
        class FakeProcess:
            def poll(self):
                return None

        import queue
        lines = queue.Queue()
        lines.put("System chat: Changed the block at 0, 80, 0")
        scenario = {
            "setup_wait_seconds": 0,
            "setup_timeout_seconds": 0.01,
            "setup_output_checks": [{
                "metric_name": "observer_blocks_placed_confirmed",
                "pattern": r"Changed the block at",
                "expected_count": 24,
            }],
        }
        with self.assertRaisesRegex(TimeoutError, "expected 24, observed 1"):
            server.collect_setup_output(lines, FakeProcess(), scenario)


    @unittest.skipUnless(Path("/proc").is_dir(), "Linux procfs is required")
    def test_process_snapshot_includes_process_tree_counters(self):
        snapshot = server.read_process_snapshot(os.getpid())
        self.assertIsNotNone(snapshot)
        self.assertGreaterEqual(snapshot["process_count"], 1)
        self.assertGreaterEqual(snapshot["cpu_seconds"], 0)
        self.assertGreaterEqual(snapshot["minor_page_faults"], 0)
        self.assertGreaterEqual(snapshot["thread_count"], 1)
        self.assertGreaterEqual(snapshot["rss_bytes"], 0)

    def test_persisted_chunk_counter_counts_terrain_region_slots_only(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            terrain = root / "world" / "region"
            poi = root / "world" / "poi"
            terrain.mkdir(parents=True)
            poi.mkdir(parents=True)
            header = bytearray(4096)
            header[0:3] = (2).to_bytes(3, "big")
            header[4:7] = (3).to_bytes(3, "big")
            (terrain / "r.0.0.mca").write_bytes(header)
            # POI is a separate per-chunk data table, not another terrain chunk.
            (poi / "r.0.0.mca").write_bytes(header)
            self.assertEqual(server.count_persisted_region_chunks(root), 2)

    @unittest.skipUnless(Path("/proc").is_dir(), "Linux procfs is required")
    def test_process_snapshot_includes_process_tree_counters(self):
        snapshot = server.read_process_snapshot(os.getpid())
        self.assertIsNotNone(snapshot)
        self.assertGreaterEqual(snapshot["process_count"], 1)
        self.assertGreaterEqual(snapshot["cpu_seconds"], 0)
        self.assertGreaterEqual(snapshot["minor_page_faults"], 0)
        self.assertGreaterEqual(snapshot["thread_count"], 1)
        self.assertGreaterEqual(snapshot["rss_bytes"], 0)

    def test_persisted_chunk_counter_counts_terrain_region_slots_only(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            terrain = root / "world" / "region"
            poi = root / "world" / "poi"
            terrain.mkdir(parents=True)
            poi.mkdir(parents=True)
            header = bytearray(4096)
            header[0:3] = (2).to_bytes(3, "big")
            header[4:7] = (3).to_bytes(3, "big")
            (terrain / "r.0.0.mca").write_bytes(header)
            # These are separate per-chunk data tables, not additional chunks.
            (poi / "r.0.0.mca").write_bytes(header)
            self.assertEqual(server.count_persisted_region_chunks(root), 2)

    def test_end_to_end_with_fake_console_server(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            pack_dir = root / "pack"
            pack_dir.mkdir()
            fake_server = pack_dir / "fake_server.py"
            fake_server.write_text(
                "import sys\n"
                "print('READY', flush=True)\n"
                "for line in sys.stdin:\n"
                "    if line.strip() == 'prepare': print('Prepared one synthetic entity', flush=True)\n"
                "    if line.strip() == 'bench': print('Sprint completed with 400 ticks per second, or 2.50 ms per tick', flush=True)\n"
                "    if line.strip() == 'stop': break\n",
                encoding="utf-8"
            )
            archive = root / "server.zip"
            with zipfile.ZipFile(archive, "w") as zf:
                zf.write(fake_server, "fake_server.py")
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            matrix = {
                "configurations": [{
                    "id": "baseline",
                    "server_pack": {
                        "url": archive.as_uri(),
                        "sha256": digest,
                        "server_root": ".",
                        "start_command": ["python", "fake_server.py"],
                        "ready_regex": "READY",
                        "startup_timeout_seconds": 10
                    }
                }],
                "scenarios": [{
                    "id": "smoke",
                    "setup_commands": ["prepare"],
                    "setup_wait_seconds": 0.2,
                    "setup_output_checks": [{
                        "metric_name": "test_entities_confirmed",
                        "pattern": "Prepared one synthetic entity",
                        "expected_count": 1
                    }],
                    "work_metric_expectations": {
                        "test_entities_confirmed": "entity_count"
                    },
                    "benchmark_command": "bench",
                    "measurement_timeout_seconds": 10,
                    "metric_patterns": {
                        "ticks_per_second": r"Sprint completed with (?P<value>[0-9.]+) ticks per second",
                        "server_reported_mspt_rounded": r"or (?P<value>[0-9.]+) ms per tick"
                    },
                    "derived_metrics": {
                        "average_mspt": {
                            "operation": "reciprocal_scale",
                            "source_metric": "ticks_per_second",
                            "scale": 1000.0
                        }
                    },
                    "parameters": {"synthetic_ticks": 1000, "entity_count": 1}
                }]
            }
            matrix_path = root / "matrix.json"
            matrix_path.write_text(json.dumps(matrix), encoding="utf-8")
            output = root / "results"
            output.mkdir()
            environment = {
                "MCRT_RUN_ID": "r0001",
                "MCRT_CONFIG_ID": "baseline",
                "MCRT_SCENARIO_ID": "smoke",
                "MCRT_OUTPUT_DIR": str(output),
                "MCRT_MATRIX": str(matrix_path)
            }
            with patch.dict(os.environ, environment, clear=False):
                previous = Path.cwd()
                os.chdir(root)
                try:
                    server.main()
                finally:
                    os.chdir(previous)
            result = json.loads((output / "r0001.json").read_text(encoding="utf-8"))
            self.assertEqual(result["metrics"]["average_mspt"], 2.5)
            self.assertEqual(result["metrics"]["server_reported_mspt_rounded"], 2.5)
            self.assertGreaterEqual(result["metrics"]["server_startup_seconds"], 0)
            self.assertGreaterEqual(result["metrics"]["benchmark_measurement_seconds"], 0)
            self.assertGreaterEqual(result["metrics"]["server_process_cpu_seconds"], 0)
            self.assertIn("benchmark_process_cpu_seconds", result["metrics"])
            self.assertIn("benchmark_process_minor_page_faults", result["metrics"])
            self.assertEqual(result["metrics"]["synthetic_ticks_completed"], 1000)
            self.assertEqual(result["metrics"]["test_entities_confirmed"], 1)
            self.assertEqual(result["metrics"]["work_checks_passed"], 2)
            self.assertEqual(result["metrics"]["work_checks_total"], 2)
            self.assertTrue(all(check["passed"] for check in result["work_checks"]))
            self.assertGreater(result["metrics"]["synthetic_ticks_per_wall_second"], 0)
            self.assertGreater(result["metrics"]["server_process_peak_rss_bytes"], 0)
            self.assertTrue(result["valid"])
            self.assertTrue((output / "r0001.server.log").is_file())


    def test_end_to_end_with_local_pack_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            pack_dir = root / "pack"
            pack_dir.mkdir()
            fake_server = pack_dir / "fake_server.py"
            fake_server.write_text(
                "import sys\n"
                "print('READY', flush=True)\n"
                "for line in sys.stdin:\n"
                "    if line.strip() == 'bench': print('MSPT: 3.5', flush=True)\n"
                "    if line.strip() == 'stop': break\n",
                encoding="utf-8"
            )
            digest = server.sha256_directory(pack_dir)
            matrix = {
                "configurations": [{
                    "id": "baseline",
                    "server_pack": {
                        "source_path": "pack",
                        "sha256": digest,
                        "server_root": ".",
                        "start_command": ["python", "fake_server.py"],
                        "ready_regex": "READY",
                        "startup_timeout_seconds": 10
                    }
                }],
                "scenarios": [{
                    "id": "smoke",
                    "setup_commands": [],
                    "setup_wait_seconds": 0,
                    "benchmark_command": "bench",
                    "measurement_timeout_seconds": 10,
                    "metric_patterns": {"mspt": r"MSPT: (?P<value>[0-9.]+)"}
                }]
            }
            matrix_path = root / "matrix.json"
            matrix_path.write_text(json.dumps(matrix), encoding="utf-8")
            output = root / "results"
            output.mkdir()
            environment = {
                "MCRT_RUN_ID": "r0002",
                "MCRT_CONFIG_ID": "baseline",
                "MCRT_SCENARIO_ID": "smoke",
                "MCRT_OUTPUT_DIR": str(output),
                "MCRT_MATRIX": str(matrix_path)
            }
            with patch.dict(os.environ, environment, clear=False):
                previous = Path.cwd()
                os.chdir(root)
                try:
                    server.main()
                finally:
                    os.chdir(previous)
            result = json.loads((output / "r0002.json").read_text(encoding="utf-8"))
            self.assertEqual(result["metrics"]["mspt"], 3.5)
            self.assertEqual(result["server_pack_sha256"], digest)

    def test_runtime_overlay_is_applied_and_worker_count_is_verified(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            pack_dir = root / "pack"
            mods_dir = pack_dir / "mods"
            mods_dir.mkdir(parents=True)
            with zipfile.ZipFile(mods_dir / "async.jar", "w") as archive:
                archive.writestr("fabric.mod.json", json.dumps({
                    "schemaVersion": 1,
                    "id": "async",
                    "version": "0.2.6-hotfix+alpha-26.3",
                    "name": "Async",
                }))

            fake_server = pack_dir / "fake_server.py"
            fake_server.write_text(
                "import sys\n"
                "print('Initialized Pool with 2 threads', flush=True)\n"
                "print('READY', flush=True)\n"
                "for line in sys.stdin:\n"
                "    if line.strip() == 'bench': print('MSPT: 3.5', flush=True)\n"
                "    if line.strip() == 'stop': break\n",
                encoding="utf-8"
            )
            digest = server.sha256_directory(pack_dir)
            matrix = {
                "configurations": [{
                    "id": "async-worker-2",
                    "server_pack": {
                        "source_path": "pack",
                        "sha256": digest,
                        "server_root": ".",
                        "start_command": [__import__("sys").executable, "fake_server.py"],
                        "ready_regex": "READY",
                        "startup_timeout_seconds": 10
                    },
                    "runtime_overlays": [{
                        "mod_id": "async",
                        "expected_version": "0.2.6-hotfix+alpha-26.3",
                        "config_path": "config/async.toml",
                        "worker_count": 2,
                        "worker_setting": "maxThreads",
                        "settings": {
                            "maxThreads": 2,
                            "disabled": False,
                            "enableAsyncSpawn": False,
                            "enableAsyncRandomTicks": False
                        },
                        "worker_verification_regex": r"Initialized Pool with (?P<workers>\d+) threads",
                        "worker_thread_prefix": "Async-Tick-Pool-Thread-"
                    }]
                }],
                "scenarios": [{
                    "id": "worker-overlay-smoke",
                    "setup_commands": [],
                    "setup_wait_seconds": 0,
                    "benchmark_command": "bench",
                    "measurement_timeout_seconds": 10,
                    "metric_patterns": {"mspt": r"MSPT: (?P<value>[0-9.]+)"},
                    "runtime_requirements": {
                        "require_worker_verification": True
                    }
                }]
            }
            matrix_path = root / "matrix.json"
            matrix_path.write_text(json.dumps(matrix), encoding="utf-8")
            output = root / "results"
            output.mkdir()
            environment = {
                "MCRT_RUN_ID": "r0003",
                "MCRT_CONFIG_ID": "async-worker-2",
                "MCRT_SCENARIO_ID": "worker-overlay-smoke",
                "MCRT_OUTPUT_DIR": str(output),
                "MCRT_MATRIX": str(matrix_path)
            }
            with patch.dict(os.environ, environment, clear=False):
                previous = Path.cwd()
                os.chdir(root)
                try:
                    server.main()
                finally:
                    os.chdir(previous)

            result = json.loads((output / "r0003.json").read_text(encoding="utf-8"))
            self.assertEqual(result["runtime_overlays"][0]["worker_count"], 2)
            self.assertEqual(result["runtime_overlays"][0]["mod_version"], "0.2.6-hotfix+alpha-26.3")
            self.assertEqual(result["metrics"]["mspt"], 3.5)
            overlay_result = result["runtime_overlays"][0]
            self.assertEqual(overlay_result["config_path"], "config/async.toml")
            self.assertEqual(overlay_result["settings"]["maxThreads"], 2)
            self.assertFalse(overlay_result["settings"]["enableAsyncRandomTicks"])
            self.assertEqual(len(overlay_result["sha256"]), 64)

    def test_local_pack_path_must_stay_inside_matrix_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            matrix_path = root / "matrix.json"
            with self.assertRaisesRegex(ValueError, "safe path"):
                server.obtain_pack(
                    {"source_path": "../outside", "sha256": "a" * 64},
                    root / "cache",
                    matrix_path,
                )

    def test_rejects_archive_path_traversal(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "bad.zip"
            with zipfile.ZipFile(archive, "w") as zf:
                zf.writestr("../escape.txt", "no")
            with self.assertRaises(ValueError):
                server.safe_extract(archive, root / "extract")


    @patch("adapters.server.wait_for_server")
    def test_msmp_readiness_gate_uses_private_pack_credentials(self, msmp_mock):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            pack_dir = root / "pack"
            pack_dir.mkdir()
            (pack_dir / "mcrt-management.json").write_text(json.dumps({
                "host": "127.0.0.1",
                "port": 25585,
                "secret": "S" * 40,
            }), encoding="utf-8")
            (pack_dir / "mcrt-management.json").chmod(0o600)
            fake_server = pack_dir / "fake_server.py"
            fake_server.write_text(
                "import sys\\n"
                "from pathlib import Path\\n"
                "Path('fake-server-ready').write_text('ready')\\n"
                "print('READY', flush=True)\\n"
                "for line in sys.stdin:\\n"
                "    if line.strip() == 'bench': print('MSPT: 4.0', flush=True)\\n"
                "    if line.strip() == 'stop': break\\n",
                encoding="utf-8",
            )
            digest = server.sha256_directory(pack_dir)
            status = {
                "ready": True,
                "minecraft_version": "26.3",
                "minecraft_protocol": 777,
                "started": True,
                "players": [],
                "player_count": 0,
                "probe_elapsed_seconds": 0.01,
                "protocol": "minecraft-server-management-v3.1.0",
            }

            def wait_for_fake_server(credentials, **kwargs):
                process = kwargs["process"]
                marker = root / ".work" / "msmp-0001" / "fake-server-ready"
                deadline = time.monotonic() + 5
                while not marker.is_file() and time.monotonic() < deadline:
                    if process.poll() is not None:
                        raise AssertionError("fake server exited before the management readiness probe")
                    time.sleep(0.02)
                if not marker.is_file():
                    raise TimeoutError("fake server did not signal readiness to the test")
                return status

            msmp_mock.side_effect = wait_for_fake_server
            matrix = {
                "minecraft_version": "26.3",
                "loader": "fabric",
                "java_version": "25",
                "configurations": [{
                    "id": "baseline",
                    "server_pack": {
                        "source_path": "pack",
                        "sha256": digest,
                        "server_root": ".",
                        "start_command": [sys.executable, "fake_server.py"],
                        "ready_regex": "READY",
                        "startup_timeout_seconds": 10,
                        "management_protocol": {
                            "credential_file": "mcrt-management.json",
                            "expected_minecraft_version": "26.3",
                            "expected_protocol": 777,
                            "startup_timeout_seconds": 10,
                        },
                    },
                }],
                "scenarios": [{
                    "id": "msmp-smoke",
                    "benchmark_command": "bench",
                    "measurement_timeout_seconds": 10,
                    "metric_patterns": {"mspt": r"MSPT: (?P<value>[0-9.]+)"},
                    "runtime_requirements": {"require_management_protocol": True},
                }],
            }
            matrix_path = root / "matrix.json"
            matrix_path.write_text(json.dumps(matrix), encoding="utf-8")
            output = root / "results"
            output.mkdir()
            env = {
                "MCRT_RUN_ID": "msmp-0001",
                "MCRT_CONFIG_ID": "baseline",
                "MCRT_SCENARIO_ID": "msmp-smoke",
                "MCRT_OUTPUT_DIR": str(output),
                "MCRT_MATRIX": str(matrix_path),
            }
            with patch.dict(os.environ, env, clear=False):
                previous = Path.cwd()
                os.chdir(root)
                try:
                    server.main()
                finally:
                    os.chdir(previous)
            msmp_mock.assert_called_once()
            args = msmp_mock.call_args
            self.assertEqual(args.args[0]["endpoint"], "ws://127.0.0.1:25585/")
            self.assertEqual(args.kwargs["expected_protocol"], 777)
            result = json.loads((output / "msmp-0001.json").read_text(encoding="utf-8"))
            self.assertEqual(result["management_protocol"]["minecraft_version"], "26.3")
            self.assertEqual(result["management_protocol"]["minecraft_protocol"], 777)
            self.assertTrue(result["valid"])

    def test_legacy_scenario_marked_blocked_fails_before_pack_download_or_launch(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            matrix = {
                "configurations": [{
                    "id": "candidate",
                    "server_pack": {
                        "url": "https://example.invalid/not-downloaded.zip",
                        "sha256": "0" * 64,
                        "start_command": ["bash", "start.sh"]
                    }
                }],
                "scenarios": [{
                    "id": "redstone-clock",
                    "dispatch_blocked": True,
                    "dispatch_block_reason": "no direct activation emitter",
                }]
            }
            matrix_path = root / "matrix.json"
            matrix_path.write_text(json.dumps(matrix), encoding="utf-8")
            environment = {
                "MCRT_RUN_ID": "blocked-redstone",
                "MCRT_CONFIG_ID": "candidate",
                "MCRT_SCENARIO_ID": "redstone-clock",
                "MCRT_OUTPUT_DIR": str(root / "results"),
                "MCRT_MATRIX": str(matrix_path),
            }
            with patch.dict(os.environ, environment, clear=False):
                previous = Path.cwd()
                os.chdir(root)
                try:
                    with self.assertRaisesRegex(RuntimeError, "blocked from dispatch"):
                        server.main()
                finally:
                    os.chdir(previous)
            self.assertFalse((root / ".cache" / "server-packs").exists())

if __name__ == "__main__":
    unittest.main()
