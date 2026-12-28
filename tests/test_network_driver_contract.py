import unittest

from scripts.network_driver_contract import validate_result


def valid_payload(client_count=5):
    clients = []
    for index in range(client_count):
        clients.append({
            "client_id": f"client-{index + 1}",
            "play_state_reached": True,
            "join_seconds": 1.0 + index * 0.1,
            "rtt_sample_count": 100,
            "actions_expected": 100,
            "actions_completed": 100,
            "rtt_p50_ms": 15.0,
            "rtt_p95_ms": 25.0,
            "rtt_p99_ms": 30.0,
            "rtt_max_ms": 40.0,
        })
    return {
        "schema_version": 1,
        "measurement_start_epoch_ms": 1_800_000_000_000,
        "measurement_end_epoch_ms": 1_800_000_180_000,
        "expected_client_count": client_count,
        "minimum_rtt_samples_per_client": 10,
        "successful_joins": client_count,
        "unexpected_disconnects": 0,
        "actions_expected": 100 * client_count,
        "actions_completed": 100 * client_count,
        "per_client": clients,
        "metrics": {
            "rtt_sample_count": 100 * client_count,
            "join_time_p50_seconds": 1.1,
            "join_time_p95_seconds": 1.2,
            "rtt_p50_ms": 15.0,
            "rtt_p95_ms": 25.0,
            "rtt_p99_ms": 30.0,
            "rtt_max_ms": 40.0,
            "packets_in_per_second": 100.0,
            "packets_out_per_second": 110.0,
            "wire_bytes_in_per_second": 12000.0,
            "wire_bytes_out_per_second": 14000.0,
            "client_action_scheduler_lag_p95_ms": 2.0,
            "client_driver_cpu_seconds": 5.0,
            "server_cpu_seconds": 20.0,
            "server_peak_rss_bytes": 500000000,
            "server_mspt_p50": 10.0,
            "server_mspt_p95": 18.0,
            "server_mspt_sample_count": 720,
            "server_rss_sample_count": 3601,
            "server_rss_sampling_interval_ms": 50,
            "server_cpu_start_skew_ms": 3,
            "server_cpu_end_skew_ms": 4,
        },
    }


class NetworkDriverContractTests(unittest.TestCase):
    def test_valid_real_client_result_contract(self):
        self.assertEqual(validate_result(valid_payload(5), expected_clients=5), [])
        self.assertEqual(validate_result(valid_payload(1), expected_clients=1), [])
        self.assertEqual(validate_result(valid_payload(10), expected_clients=10), [])

    def test_failed_login_or_disconnect_invalidates_observation(self):
        payload = valid_payload()
        payload["successful_joins"] = 4
        payload["unexpected_disconnects"] = 1
        payload["per_client"][1]["play_state_reached"] = False
        errors = validate_result(payload, expected_clients=5)
        self.assertTrue(any("successful_joins" in error for error in errors))
        self.assertTrue(any("unexpected_disconnects" in error for error in errors))
        self.assertTrue(any("play state" in error for error in errors))

    def test_incomplete_actions_invalidate_observation(self):
        payload = valid_payload()
        payload["actions_completed"] -= 1
        self.assertTrue(any(
            "actions_completed" in error for error in validate_result(payload)
        ))

    def test_rtt_sample_floor_and_aggregate_consistency_are_enforced(self):
        payload = valid_payload()
        payload["per_client"][0]["rtt_sample_count"] = 9
        errors = validate_result(payload)
        self.assertTrue(any("at least 10" in error for error in errors))

        payload = valid_payload()
        payload["metrics"]["rtt_sample_count"] -= 1
        errors = validate_result(payload)
        self.assertTrue(any("sum of per-client" in error for error in errors))

    def test_per_client_action_completion_is_required(self):
        payload = valid_payload()
        payload["per_client"][0]["actions_completed"] = 99
        errors = validate_result(payload)
        self.assertTrue(any("per_client[0].actions_completed" in error for error in errors))

    def test_measurement_interval_timestamps_are_required_and_ordered(self):
        payload = valid_payload()
        payload.pop("measurement_start_epoch_ms")
        self.assertTrue(any(
            "measurement_start_epoch_ms" in error for error in validate_result(payload)
        ))

        payload = valid_payload()
        payload["measurement_end_epoch_ms"] = payload["measurement_start_epoch_ms"]
        self.assertTrue(any(
            "must be after" in error for error in validate_result(payload)
        ))

    def test_same_window_server_sampler_requirements_are_enforced(self):
        payload = valid_payload()
        payload["metrics"]["server_mspt_sample_count"] = 99
        payload["metrics"]["server_cpu_start_skew_ms"] = 251
        errors = validate_result(payload)
        self.assertTrue(any("server_mspt_sample_count" in error for error in errors))
        self.assertTrue(any("server_cpu_start_skew_ms" in error for error in errors))

    def test_nonmonotonic_rtt_percentiles_are_rejected(self):
        payload = valid_payload()
        payload["metrics"]["rtt_p95_ms"] = 10.0
        self.assertTrue(any("RTT percentiles" in error for error in validate_result(payload)))

    def test_missing_contract_fields_are_rejected(self):
        errors = validate_result({"schema_version": 1})
        self.assertIn("expected_client_count must be a positive integer", errors)
        self.assertIn("per_client must be an array", errors)
        self.assertIn("metrics must be an object", errors)



if __name__ == "__main__":
    unittest.main()
