#!/usr/bin/env python3
"""Run the native Minecraft protocol driver and validate its JSON result."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.network_driver_contract import validate_result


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
    parser.add_argument("--server-metrics-json", required=True)
    parser.add_argument("--result", required=True)
    args = parser.parse_args()

    jar = Path(args.jar).resolve()
    result_path = Path(args.result).resolve()
    metrics_path = Path(args.server_metrics_json).resolve()
    for path, label in ((jar, "driver JAR"), (metrics_path, "server metrics JSON")):
        if not path.is_file():
            raise SystemExit(f"{label} does not exist: {path}")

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
        "--result", str(result_path),
    ]
    subprocess.run(command, check=True)
    data = json.loads(result_path.read_text(encoding="utf-8"))
    errors = validate_result(
        data,
        expected_clients=args.clients,
        minimum_rtt_samples_per_client=args.minimum_rtt_samples_per_client,
    )
    if errors:
        raise SystemExit("\n".join(f"ERROR: {error}" for error in errors))
    print("Network driver completed and its result contract is valid.")


if __name__ == "__main__":
    main()
