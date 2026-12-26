#!/usr/bin/env python3
"""Sequentially execute a generated plan through an external benchmark adapter."""
import argparse
import json
import math
import os
import shlex
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def validate_metrics(metrics):
    if not isinstance(metrics, dict) or not metrics:
        raise RuntimeError("Result has no metrics object.")
    invalid = [
        name for name, value in metrics.items()
        if isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ]
    if invalid:
        raise RuntimeError(f"Metrics must be finite numbers: {', '.join(map(str, invalid))}")


def write_failure_record(path, run, plan, started_at, started, error):
    """Persist a failed attempt so partial campaigns remain auditable."""
    record = {}
    if path.exists():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(existing, dict):
                record = existing
            else:
                raise ValueError("Existing adapter output is not a JSON object.")
        except (OSError, json.JSONDecodeError, ValueError):
            # Keep malformed adapter output in the artifact for debugging.
            backup = path.with_suffix(".unparsed.txt")
            if not backup.exists():
                path.replace(backup)
    record.update({
        "run_id": run["run_id"],
        "config_id": run["config_id"],
        "scenario_id": plan.get("scenario_id", "all"),
        "block": run["block"],
        "position_in_block": run["position_in_block"],
        "seed": plan["seed"],
        "started_at": started_at,
        "finished_at": utc_now(),
        "runner_elapsed_seconds": round(time.monotonic() - started, 3),
        "valid": False,
        "failure_reason": str(error),
    })
    if not isinstance(record.get("metrics"), dict):
        record["metrics"] = {}
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--schedule", required=True)
    parser.add_argument("--adapter", required=True, help="Adapter command, e.g. python adapters/server.py")
    parser.add_argument("--output-dir", default="results/raw")
    parser.add_argument("--timeout", type=int, default=2400)
    args = parser.parse_args()

    plan_path = Path(args.schedule).resolve()
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if not isinstance(plan, dict) or not isinstance(plan.get("runs"), list) or not plan["runs"]:
        raise SystemExit("Schedule must contain a non-empty runs array.")
    if not isinstance(plan.get("seed"), int) or isinstance(plan.get("seed"), bool):
        raise SystemExit("Schedule seed must be an integer.")

    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(plan_path, output_dir / "schedule.json")
    command = shlex.split(args.adapter)
    if not command:
        raise SystemExit("Adapter command cannot be empty.")

    host = subprocess.run(
        [sys.executable, "scripts/host-info.py"],
        capture_output=True, text=True, check=True
    )
    (output_dir / "host-info.json").write_text(host.stdout, encoding="utf-8")
    failures = []
    campaign_started_at = utc_now()

    for run in plan["runs"]:
        if not isinstance(run, dict):
            raise SystemExit("Every scheduled run must be an object.")
        for key in ("run_id", "config_id", "block", "position_in_block"):
            if key not in run:
                raise SystemExit(f"Scheduled run is missing {key}.")
        run_id = str(run["run_id"])
        expected = output_dir / f"{run_id}.json"
        if expected.exists():
            raise SystemExit(f"Refusing to overwrite existing result: {expected}")
        started_at = utc_now()
        started = time.monotonic()
        env = os.environ.copy()
        env.update({
            "MCRT_RUN_ID": run_id,
            "MCRT_CONFIG_ID": str(run["config_id"]),
            "MCRT_SCENARIO_ID": str(plan.get("scenario_id", "all")),
            "MCRT_REPETITION": str(run["block"]),
            "MCRT_BLOCK": str(run["block"]),
            "MCRT_POSITION_IN_BLOCK": str(run["position_in_block"]),
            "MCRT_SEED": str(plan["seed"]),
            "MCRT_OUTPUT_DIR": str(output_dir),
            "MCRT_PLAN_FILE": str(plan_path),
        })
        print(
            f"[{run_id}] block={run['block']} position={run['position_in_block']} "
            f"config={run['config_id']}",
            flush=True,
        )
        try:
            subprocess.run(command, env=env, check=True, timeout=args.timeout)
            if not expected.is_file():
                raise RuntimeError(f"Adapter did not create {expected}")
            result = json.loads(expected.read_text(encoding="utf-8"))
            if not isinstance(result, dict):
                raise RuntimeError(f"{expected} must contain a JSON object.")
            for key, expected_value in (
                ("run_id", run_id),
                ("config_id", run["config_id"]),
                ("scenario_id", plan.get("scenario_id", "all")),
            ):
                if result.get(key) != expected_value:
                    raise RuntimeError(
                        f"{expected} has {key}={result.get(key)!r}; expected {expected_value!r}"
                    )
            if result.get("valid", True) is not True:
                raise RuntimeError(f"{expected} is marked invalid by the adapter.")
            validate_metrics(result.get("metrics"))
            result.update({
                "block": run["block"],
                "position_in_block": run["position_in_block"],
                "seed": plan["seed"],
                "started_at": started_at,
                "finished_at": utc_now(),
                "runner_elapsed_seconds": round(time.monotonic() - started, 3),
                "valid": True,
            })
            expected.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        except Exception as exc:
            failures.append({"run_id": run_id, "config_id": run["config_id"], "error": str(exc)})
            print(f"FAILED {run_id}: {exc}", file=sys.stderr, flush=True)
            write_failure_record(expected, run, plan, started_at, started, exc)
            # Continue so one transient failure does not erase later observations.

    summary = {
        "seed": plan["seed"],
        "scenario_id": plan.get("scenario_id", "all"),
        "started_at": campaign_started_at,
        "finished_at": utc_now(),
        "planned_runs": len(plan["runs"]),
        "successful_runs": len(plan["runs"]) - len(failures),
        "failed_runs": len(failures),
        "failures": failures,
    }
    (output_dir / "execution-summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
