#!/usr/bin/env python3
"""Run the native Minecraft client with a same-window Linux/Carpet server sampler."""
import argparse
import json
import subprocess
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.network_driver_contract import validate_result
from scripts.network_server_sampler import require_recent_tick_telemetry, sample_server_metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--jar",
        default=str(ROOT / "network-driver" / "target" / "minecraft-network-driver-0.1.0.jar"),
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=25565)
    parser.add_argument("--clients", type=int, choices=(1, 5, 10), required=True)
    parser.add_argument("--warmup-seconds", type=int, default=300)
    parser.add_argument("--measurement-seconds", type=int, default=180)
    parser.add_argument("--minimum-rtt-samples-per-client", type=int, default=10)
    parser.add_argument("--join-ramp-seconds", type=int, default=5)
    parser.add_argument("--block-x", type=int, default=0)
    parser.add_argument("--block-y", type=int, default=64)
    parser.add_argument("--block-z", type=int, default=1)
    parser.add_argument("--server-pid", type=int, required=True, help="PID of the Minecraft Java server process")
    parser.add_argument("--server-log", required=True, help="Active logs/latest.log for the same server process")
    parser.add_argument("--sampler-interval-ms", type=int, default=50)
    parser.add_argument("--server-metrics-json", required=True)
    parser.add_argument("--result", required=True)
    args = parser.parse_args()

    jar = Path(args.jar).resolve()
    result_path = Path(args.result).resolve()
    metrics_path = Path(args.server_metrics_json).resolve()
    log_path = Path(args.server_log).resolve()
    if not jar.is_file():
        raise SystemExit(f"driver JAR does not exist: {jar}")
    if not log_path.is_file():
        raise SystemExit(f"active Minecraft server log does not exist: {log_path}")
    try:
        recent_tick_epoch = require_recent_tick_telemetry(log_path)
    except Exception as exc:
        raise SystemExit(f"Carpet 26.3 tick telemetry preflight failed: {exc}") from exc
    print(f"Carpet tick telemetry preflight passed (latest sample epoch ms: {recent_tick_epoch}).")
    if type(args.server_pid) is not int or args.server_pid < 1:
        raise SystemExit("--server-pid must be a positive process ID")
    if not Path(f"/proc/{args.server_pid}/stat").is_file():
        raise SystemExit(f"Minecraft server PID is not present in /proc: {args.server_pid}")
    if type(args.sampler_interval_ms) is not int or not 10 <= args.sampler_interval_ms <= 1000:
        raise SystemExit("--sampler-interval-ms must be between 10 and 1000")
    if args.measurement_seconds < 180 or args.warmup_seconds < 300:
        raise SystemExit("network observation requires at least 300 s warm-up and 180 s measurement")

    # The Java driver publishes the exact epoch boundaries atomically. Remove
    # stale markers/results so an earlier run cannot satisfy this observation.
    window_path = metrics_path.with_name(metrics_path.name + ".window.json")
    for stale in (metrics_path, window_path, window_path.with_name(window_path.name + ".tmp"),
                  metrics_path.with_name(metrics_path.name + ".tmp")):
        stale.unlink(missing_ok=True)

    sampler_errors = []
    stop_sampler = threading.Event()

    def run_sampler():
        try:
            sample_server_metrics(
                server_pid=args.server_pid,
                server_log=log_path,
                measurement_window_json=window_path,
                output_json=metrics_path,
                interval_ms=args.sampler_interval_ms,
                wait_timeout_seconds=args.warmup_seconds + args.measurement_seconds + 900,
                stop_event=stop_sampler,
            )
        except Exception as exc:  # surfaced after the client process exits
            sampler_errors.append(exc)

    sampler_thread = threading.Thread(target=run_sampler, name="mcrt-server-sampler", daemon=True)
    sampler_thread.start()

    command = [
        "java", "-jar", str(jar),
        "--host", args.host,
        "--port", str(args.port),
        "--clients", str(args.clients),
        "--warmup-seconds", str(args.warmup_seconds),
        "--measurement-seconds", str(args.measurement_seconds),
        "--minimum-rtt-samples-per-client", str(args.minimum_rtt_samples_per_client),
        "--join-ramp-seconds", str(args.join_ramp_seconds),
        "--block-x", str(args.block_x),
        "--block-y", str(args.block_y),
        "--block-z", str(args.block_z),
        "--server-metrics-json", str(metrics_path),
        "--measurement-window-json", str(window_path),
        "--result", str(result_path),
    ]

    process = None
    try:
        process = subprocess.Popen(command)
        return_code = process.wait()
        if return_code != 0:
            raise subprocess.CalledProcessError(return_code, command)
    finally:
        stop_sampler.set()
        sampler_thread.join(timeout=5)
        if sampler_thread.is_alive():
            raise RuntimeError("server metrics sampler did not stop after the client driver exited")

    if sampler_errors:
        raise RuntimeError(f"same-window server metrics sampler failed: {sampler_errors[0]}") from sampler_errors[0]
    if not metrics_path.is_file():
        raise RuntimeError("server metrics sampler did not publish its output JSON")

    data = json.loads(result_path.read_text(encoding="utf-8"))
    errors = validate_result(
        data,
        expected_clients=args.clients,
        minimum_rtt_samples_per_client=args.minimum_rtt_samples_per_client,
    )
    if errors:
        raise SystemExit("\n".join(f"ERROR: {error}" for error in errors))
    print("Network driver and same-window server metrics sampler completed with valid results.")


if __name__ == "__main__":
    main()
