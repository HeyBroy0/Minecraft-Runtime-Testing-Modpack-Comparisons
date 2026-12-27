"""Validate structured output from a real Minecraft client-driver observation.

This checks the result contract only. It does not create client sessions or
prove that a driver implements the Minecraft login/configuration/play protocol.
"""
import math


AGGREGATE_METRICS = (
    "rtt_sample_count",
    "join_time_p50_seconds", "join_time_p95_seconds",
    "rtt_p50_ms", "rtt_p95_ms", "rtt_p99_ms", "rtt_max_ms",
    "packets_in_per_second", "packets_out_per_second",
    "payload_bytes_in_per_second", "payload_bytes_out_per_second",
    "client_event_loop_lag_p95_ms",
    "client_driver_cpu_seconds", "server_cpu_seconds", "server_peak_rss_bytes",
    "server_mspt_p50", "server_mspt_p95",
)

CLIENT_METRICS = (
    "join_seconds", "rtt_sample_count",
    "rtt_p50_ms", "rtt_p95_ms", "rtt_p99_ms", "rtt_max_ms",
)


def _finite_nonnegative(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value >= 0
    )


def _check_percentile_order(item, names, label, errors):
    values = [item.get(name) for name in names]
    if not all(_finite_nonnegative(value) for value in values):
        errors.append(f"{label} percentiles must all be finite non-negative numbers")
    elif values != sorted(values):
        errors.append(f"{label} percentiles must be nondecreasing")


def validate_result(data, expected_clients=None):
    """Return a list of contract violations; an empty list means schema-valid."""
    errors = []
    if not isinstance(data, dict):
        return ["result root must be a JSON object"]
    if data.get("schema_version") != 1:
        errors.append("schema_version must equal 1")

    expected = data.get("expected_client_count")
    if type(expected) is not int or expected < 1:
        errors.append("expected_client_count must be a positive integer")
        expected = None
    if expected_clients is not None:
        if type(expected_clients) is not int or expected_clients < 1:
            errors.append("expected_clients argument must be a positive integer")
        elif expected is not None and expected != expected_clients:
            errors.append("expected_client_count does not match the orchestrator input")

    successful = data.get("successful_joins")
    if type(successful) is not int or successful < 0:
        errors.append("successful_joins must be a non-negative integer")
    elif expected is not None and successful != expected:
        errors.append("successful_joins must equal expected_client_count")

    disconnects = data.get("unexpected_disconnects")
    if type(disconnects) is not int or disconnects < 0:
        errors.append("unexpected_disconnects must be a non-negative integer")
    elif disconnects != 0:
        errors.append("unexpected_disconnects must be zero for a valid observation")

    actions_expected = data.get("actions_expected")
    actions_completed = data.get("actions_completed")
    if type(actions_expected) is not int or actions_expected < 1:
        errors.append("actions_expected must be a positive integer")
    if type(actions_completed) is not int or actions_completed < 0:
        errors.append("actions_completed must be a non-negative integer")
    elif type(actions_expected) is int and actions_completed != actions_expected:
        errors.append("actions_completed must equal actions_expected")

    clients = data.get("per_client")
    if not isinstance(clients, list):
        errors.append("per_client must be an array")
        clients = []
    if expected is not None and len(clients) != expected:
        errors.append("per_client length must equal expected_client_count")
    identifiers = set()
    for index, client in enumerate(clients):
        label = f"per_client[{index}]"
        if not isinstance(client, dict):
            errors.append(f"{label} must be an object")
            continue
        client_id = client.get("client_id")
        if not isinstance(client_id, str) or not client_id:
            errors.append(f"{label}.client_id must be a non-empty string")
        elif client_id in identifiers:
            errors.append(f"{label}.client_id must be unique")
        else:
            identifiers.add(client_id)
        if client.get("play_state_reached") is not True:
            errors.append(f"{label} did not reach Minecraft play state")
        for name in CLIENT_METRICS:
            if not _finite_nonnegative(client.get(name)):
                errors.append(f"{label}.{name} must be finite and non-negative")
        if type(client.get("rtt_sample_count")) is not int or client["rtt_sample_count"] < 1:
            errors.append(f"{label}.rtt_sample_count must be a positive integer")
        _check_percentile_order(
            client,
            ("rtt_p50_ms", "rtt_p95_ms", "rtt_p99_ms", "rtt_max_ms"),
            f"{label} RTT",
            errors,
        )

    metrics = data.get("metrics")
    if not isinstance(metrics, dict):
        errors.append("metrics must be an object")
        metrics = {}
    for name in AGGREGATE_METRICS:
        if not _finite_nonnegative(metrics.get(name)):
            errors.append(f"metrics.{name} must be finite and non-negative")
    if type(metrics.get("rtt_sample_count")) is not int or metrics["rtt_sample_count"] < 1:
        errors.append("metrics.rtt_sample_count must be a positive integer")
    _check_percentile_order(
        metrics,
        ("rtt_p50_ms", "rtt_p95_ms", "rtt_p99_ms", "rtt_max_ms"),
        "aggregate RTT",
        errors,
    )
    _check_percentile_order(
        metrics,
        ("join_time_p50_seconds", "join_time_p95_seconds"),
        "join-time",
        errors,
    )
    _check_percentile_order(
        metrics,
        ("server_mspt_p50", "server_mspt_p95"),
        "server MSPT",
        errors,
    )
    return errors


def main():
    import argparse
    import json
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result_json")
    parser.add_argument("--expected-clients", type=int)
    args = parser.parse_args()
    data = json.loads(Path(args.result_json).read_text(encoding="utf-8"))
    errors = validate_result(data, args.expected_clients)
    if errors:
        raise SystemExit("\n".join(f"ERROR: {error}" for error in errors))
    print("Network client-driver result contract is valid.")


if __name__ == "__main__":
    main()
