import unittest

from scripts.network_driver_contract import validate_result


def valid_payload(client_count=2):
    clients = []
    for index in range(client_count):
        clients.append({
            "client_id": f"client-{index + 1}",
            "play_state_reached": True,
            "join_seconds": 1.0 + index * 0.1,
            "rtt_sample_count": 100,
            "rtt_p50_ms": 15.0,
            "rtt_p95_ms": 25.0,
            "rtt_p99_ms": 30.0,
            "rtt_max_ms": 40.0,
        })
    return {
        "schema_version": 1,
        "expected_client_count": client_count,
        "successful_joins": client_count,
        "unexpected_disconnects": 0,
        "actions_expected": 100,
        "actions_completed": 100,
        "per_client": clients,
        "metrics": {
            "rtt_sample_count": 200,
            "join_time_p50_seconds": 1.1,
            "join_time_p95_seconds": 1.2,
            "rtt_p50_ms": 15.0,
            "rtt_p95_ms": 25.0,
            "rtt_p99_ms": 30.0,
            "rtt_max_ms": 40.0,
            "packets_in_per_second": 100.0,
            "packets_out_per_second": 110.0,
            "payload_bytes_in_per_second": 12000.0,
            "payload_bytes_out_per_second": 14000.0,
            "client_event_loop_lag_p95_ms": 2.0,
            "client_driver_cpu_seconds": 5.0,
            "server_cpu_seconds": 20.0,
            "server_peak_rss_bytes": 500000000,
            "server_mspt_p50": 10.0,
            "server_mspt_p95": 18.0,
        },
    }


class NetworkDriverContractTests(unittest.TestCase):
    def test_valid_real_client_result_contract(self):
        self.assertEqual(validate_result(valid_payload(3), expected_clients=3), [])

    def test_failed_login_or_disconnect_invalidates_observation(self):
        payload = valid_payload()
        payload["successful_joins"] = 1
        payload["unexpected_disconnects"] = 1
        payload["per_client"][1]["play_state_reached"] = False
        errors = validate_result(payload, expected_clients=2)
        self.assertTrue(any("successful_joins" in error for error in errors))
        self.assertTrue(any("unexpected_disconnects" in error for error in errors))
        self.assertTrue(any("play state" in error for error in errors))

    def test_incomplete_actions_invalidate_observation(self):
        payload = valid_payload()
        payload["actions_completed"] = 99
        self.assertIn("actions_completed must equal actions_expected", validate_result(payload))

    def test_nonmonotonic_rtt_percentiles_are_rejected(self):
        payload = valid_payload()
        payload["metrics"]["rtt_p95_ms"] = 10.0
        self.assertTrue(any("RTT percentiles" in error for error in validate_result(payload)))

    def test_schema_validator_does_not_claim_to_run_a_client(self):
        self.assertEqual(validate_result({"schema_version": 1}), [
            "expected_client_count must be a positive integer",
            "successful_joins must be a non-negative integer",
            "unexpected_disconnects must be a non-negative integer",
            "actions_expected must be a positive integer",
            "actions_completed must be a non-negative integer",
            "per_client must be an array",
            "metrics.rtt_sample_count must be finite and non-negative",
            "metrics.join_time_p50_seconds must be finite and non-negative",
            "metrics.join_time_p95_seconds must be finite and non-negative",
            "metrics.rtt_p50_ms must be finite and non-negative",
            "metrics.rtt_p95_ms must be finite and non-negative",
            "metrics.rtt_p99_ms must be finite and non-negative",
            "metrics.rtt_max_ms must be finite and non-negative",
            "metrics.packets_in_per_second must be finite and non-negative",
            "metrics.packets_out_per_second must be finite and non-negative",
            "metrics.payload_bytes_in_per_second must be finite and non-negative",
            "metrics.payload_bytes_out_per_second must be finite and non-negative",
            "metrics.client_event_loop_lag_p95_ms must be finite and non-negative",
            "metrics.client_driver_cpu_seconds must be finite and non-negative",
            "metrics.server_cpu_seconds must be finite and non-negative",
            "metrics.server_peak_rss_bytes must be finite and non-negative",
            "metrics.server_mspt_p50 must be finite and non-negative",
            "metrics.server_mspt_p95 must be finite and non-negative",
            "aggregate RTT percentiles must all be finite non-negative numbers",
            "join-time percentiles must all be finite non-negative numbers",
            "server MSPT percentiles must all be finite non-negative numbers",
        ])


if __name__ == "__main__":
    unittest.main()
