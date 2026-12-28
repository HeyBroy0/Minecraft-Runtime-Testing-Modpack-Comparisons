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
    "wire_bytes_in_per_second", "wire_bytes_out_per_second",
    "client_action_scheduler_lag_p95_ms",
    "client_driver_cpu_seconds", "server_cpu_seconds", "server_peak_rss_bytes",
    "server_mspt_p50", "server_mspt_p95",
    "server_mspt_sample_count", "server_rss_sample_count",
    "server_rss_sampling_interval_ms", "server_cpu_start_skew_ms", "server_cpu_end_skew_ms",
)

CLIENT_METRICS = (
    "join_seconds", "rtt_sample_count",
    "rtt_p50_ms", "rtt_p95_ms", "rtt_p99_ms", "rtt_max_ms",
    "actions_expected", "actions_completed",
)

SUPPORTED_CLIENT_LEVELS = {1, 5, 10}
DEFAULT_MINIMUM_RTT_SAMPLES_PER_CLIENT = 10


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


def validate_result(
    data,
    expected_clients=None,
    minimum_rtt_samples_per_client=DEFAULT_MINIMUM_RTT_SAMPLES_PER_CLIENT,
):
    """Return a list of contract violations; an empty list means schema-valid."""
    errors = []
    if not isinstance(data, dict):
        return ["result root must be a JSON object"]
    if data.get("schema_version") != 1:
        errors.append("schema_version must equal 1")
    start_epoch_ms = data.get("measurement_start_epoch_ms")
    end_epoch_ms = data.get("measurement_end_epoch_ms")
    if type(start_epoch_ms) is not int or start_epoch_ms < 1:
        errors.append("measurement_start_epoch_ms must be a positive integer")
    if type(end_epoch_ms) is not int or end_epoch_ms < 1:
        errors.append("measurement_end_epoch_ms must be a positive integer")
    if type(start_epoch_ms) is int and type(end_epoch_ms) is int and end_epoch_ms <= start_epoch_ms:
        errors.append("measurement_end_epoch_ms must be after measurement_start_epoch_ms")

    expected = data.get("expected_client_count")
    if type(expected) is not int or expected < 1:
        errors.append("expected_client_count must be a positive integer")
        expected = None
    if expected is not None and expected not in SUPPORTED_CLIENT_LEVELS:
        errors.append("expected_client_count must be one of the planned levels: 1, 5, or 10")
    if expected_clients is not None:
        if type(expected_clients) is not int or expected_clients not in SUPPORTED_CLIENT_LEVELS:
            errors.append("expected_clients argument must be one of 1, 5, or 10")
        elif expected is not None and expected != expected_clients:
            errors.append("expected_client_count does not match the orchestrator input")

    minimum_samples = data.get("minimum_rtt_samples_per_client")
    if type(minimum_rtt_samples_per_client) is not int or minimum_rtt_samples_per_client < 10:
        errors.append("minimum_rtt_samples_per_client argument must be an integer of at least 10")
        minimum_rtt_samples_per_client = DEFAULT_MINIMUM_RTT_SAMPLES_PER_CLIENT
    if type(minimum_samples) is not int or minimum_samples < minimum_rtt_samples_per_client:
        errors.append(
            f"minimum_rtt_samples_per_client must be at least {minimum_rtt_samples_per_client}"
        )
    elif minimum_samples != minimum_rtt_samples_per_client:
        errors.append("minimum_rtt_samples_per_client does not match the validator policy")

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
        if (
            type(client.get("rtt_sample_count")) is not int
            or client["rtt_sample_count"] < minimum_rtt_samples_per_client
        ):
            errors.append(
                f"{label}.rtt_sample_count must be an integer of at least "
                f"{minimum_rtt_samples_per_client}"
            )
        if type(client.get("actions_expected")) is not int or client["actions_expected"] < 1:
            errors.append(f"{label}.actions_expected must be a positive integer")
        if type(client.get("actions_completed")) is not int or client["actions_completed"] < 0:
            errors.append(f"{label}.actions_completed must be a non-negative integer")
        elif type(client.get("actions_expected")) is int and (
            client["actions_completed"] != client["actions_expected"]
        ):
            errors.append(f"{label}.actions_completed must equal actions_expected")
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
    elif clients and all(
        isinstance(client, dict)
        and type(client.get("rtt_sample_count")) is int
        and client["rtt_sample_count"] >= 0
        for client in clients
    ):
        client_sample_total = sum(client["rtt_sample_count"] for client in clients)
        if metrics["rtt_sample_count"] != client_sample_total:
            errors.append(
                "metrics.rtt_sample_count must equal the sum of per-client RTT sample counts"
            )
    if clients and all(
        isinstance(client, dict)
        and type(client.get("actions_expected")) is int
        and type(client.get("actions_completed")) is int
        for client in clients
    ):
        if type(actions_expected) is int and sum(
            client["actions_expected"] for client in clients
        ) != actions_expected:
            errors.append("aggregate actions_expected must equal the sum of per-client actions_expected")
        if type(actions_completed) is int and sum(
            client["actions_completed"] for client in clients
        ) != actions_completed:
            errors.append("aggregate actions_completed must equal the sum of per-client actions_completed")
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
    if type(metrics.get("server_mspt_sample_count")) is not int or metrics["server_mspt_sample_count"] < 100:
        errors.append("metrics.server_mspt_sample_count must be an integer of at least 100")
    if type(metrics.get("server_rss_sample_count")) is not int or metrics["server_rss_sample_count"] < 2:
        errors.append("metrics.server_rss_sample_count must be an integer of at least 2")
    if (
        not _finite_nonnegative(metrics.get("server_rss_sampling_interval_ms"))
        or not 10 <= metrics["server_rss_sampling_interval_ms"] <= 1000
    ):
        errors.append("metrics.server_rss_sampling_interval_ms must be between 10 and 1000")
    for name in ("server_cpu_start_skew_ms", "server_cpu_end_skew_ms"):
        if not _finite_nonnegative(metrics.get(name)) or metrics[name] > 250:
            errors.append(f"metrics.{name} must be finite, non-negative and at most 250 ms")
    return errors


def main():
    import argparse
    import json
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result_json")
    parser.add_argument("--expected-clients", type=int)
    parser.add_argument(
        "--minimum-rtt-samples-per-client",
        type=int,
        default=DEFAULT_MINIMUM_RTT_SAMPLES_PER_CLIENT,
    )
    args = parser.parse_args()
    data = json.loads(Path(args.result_json).read_text(encoding="utf-8"))
    errors = validate_result(
        data, args.expected_clients, args.minimum_rtt_samples_per_client
    )
    if errors:
        raise SystemExit("\n".join(f"ERROR: {error}" for error in errors))
    print("Network client-driver result contract is valid.")


if __name__ == "__main__":
    main()
