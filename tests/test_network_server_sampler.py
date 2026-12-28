import json
import os
import tempfile
import unittest
from pathlib import Path

from scripts.network_server_sampler import (
    _read_window,
    parse_tick_samples,
    require_recent_tick_telemetry,
    percentile,
    read_process_rss_bytes,
    read_process_stat,
)


class NetworkServerSamplerTests(unittest.TestCase):
    def test_tick_samples_are_timestamped_and_confined_to_full_measurement_ticks(self):
        lines = [
            "[Server thread/INFO]: MCRT_TICK_V1|1800000000000|100|10.000",
            "[Server thread/INFO]: MCRT_TICK_V1|1800000001010|105|10.000",
            "[Server thread/INFO]: MCRT_TICK_V1|1800000002005|110|12.500",
            "[Server thread/INFO]: MCRT_TICK_V1|1800000003000|115|15.000",
            "[Server thread/INFO]: MCRT_TICK_V1|1800000004000|120|20.000",
        ]
        samples = parse_tick_samples(lines, 1_800_000_001_000, 1_800_000_004_000)
        self.assertEqual([row[1] for row in samples], [105, 110, 115, 120])
        self.assertEqual([row[2] for row in samples], [10.0, 12.5, 15.0, 20.0])

    def test_duplicate_tick_ids_are_counted_once(self):
        lines = [
            "MCRT_TICK_V1|1800000001000|10|10.000",
            "MCRT_TICK_V1|1800000001010|10|11.000",
            "MCRT_TICK_V1|1800000002000|15|12.000",
        ]
        samples = parse_tick_samples(lines, 1_800_000_000_000, 1_800_000_003_000)
        self.assertEqual([row[1] for row in samples], [10, 15])
        self.assertEqual([row[2] for row in samples], [11.0, 12.0])
        self.assertEqual(samples[0][0], 1_800_000_001_010)

    def test_tick_sample_parser_ignores_malformed_and_nonfinite_rows(self):
        lines = [
            "MCRT_TICK_V1|1800000001000|1|not-a-number",
            "MCRT_TICK_V1|1800000001000|2|NaN",
            "MCRT_TICK_V1|1800000001000|3|0",
            "MCRT_TICK_V1|1800000001000|4|12.250",
        ]
        self.assertEqual(
            parse_tick_samples(lines, 1_800_000_000_900, 1_800_000_001_100),
            [(1_800_000_001_000, 4, 12.25)],
        )

    def test_recent_tick_telemetry_preflight_requires_a_live_sample(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "latest.log"
            path.write_text(
                "[Server thread/INFO]: MCRT_TICK_V1|1800000000000|100|10.000\\n",
                encoding="utf-8",
            )
            self.assertEqual(
                require_recent_tick_telemetry(path, now_epoch_ms=1_800_000_000_100),
                1_800_000_000_000,
            )
            with self.assertRaisesRegex(RuntimeError, "no more than"):
                require_recent_tick_telemetry(path, now_epoch_ms=1_800_000_040_000)

    def test_percentiles_use_nearest_rank(self):
        self.assertEqual(percentile([10.0, 20.0, 30.0, 40.0], 0.50), 20.0)
        self.assertEqual(percentile([10.0, 20.0, 30.0, 40.0], 0.95), 40.0)

    def test_measurement_window_marker_is_validated(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "window.json"
            path.write_text(json.dumps({
                "schema_version": 1,
                "status": "running",
                "measurement_start_epoch_ms": 1_800_000_000_000,
                "measurement_end_epoch_ms": 1_800_000_180_000,
            }), encoding="utf-8")
            self.assertEqual(
                _read_window(path),
                (1_800_000_000_000, 1_800_000_180_000),
            )
            path.write_text(json.dumps({
                "schema_version": 1,
                "status": "complete",
                "measurement_start_epoch_ms": 100,
                "measurement_end_epoch_ms": 100,
            }), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "valid positive start/end"):
                _read_window(path)

    @unittest.skipUnless(Path("/proc/self/stat").is_file(), "Linux /proc is required")
    def test_linux_process_cpu_and_rss_readers_use_current_process(self):
        cpu_ticks, start_ticks = read_process_stat(os.getpid())
        self.assertGreaterEqual(cpu_ticks, 0)
        self.assertGreater(start_ticks, 0)
        self.assertGreater(read_process_rss_bytes(os.getpid()), 0)


if __name__ == "__main__":
    unittest.main()
