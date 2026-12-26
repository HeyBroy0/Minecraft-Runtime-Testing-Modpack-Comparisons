#!/usr/bin/env python3
"""Sequentially execute a generated plan through an external benchmark adapter."""
import argparse
import json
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--schedule", required=True)
    parser.add_argument("--adapter", required=True, help="Adapter command, e.g. python adapters/server.py")
    parser.add_argument("--output-dir", default="results/raw")
    parser.add_argument("--timeout", type=int, default=2400)
    args = parser.parse_args()

    plan_path = Path(args.schedule).resolve()
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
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
    for run in plan["runs"]:
        run_id = run["run_id"]
        expected = output_dir / f"{run_id}.json"
        env = os.environ.copy()
        env.update({
            "MCRT_RUN_ID": run_id,
            "MCRT_CONFIG_ID": run["config_id"],
            "MCRT_SCENARIO_ID": plan.get("scenario_id", "all"),
            "MCRT_REPETITION": str(run["block"]),
            "MCRT_BLOCK": str(run["block"]),
            "MCRT_POSITION_IN_BLOCK": str(run["position_in_block"]),
            "MCRT_SEED": str(plan["seed"]),
            "MCRT_OUTPUT_DIR": str(output_dir),
            "MCRT_PLAN_FILE": str(plan_path)
        })
        if expected.exists():
            raise SystemExit(f"Refusing to overwrite existing result: {expected}")
        started_at = utc_now()
        started = time.monotonic()
        print(f"[{run_id}] block={run['block']} position={run['position_in_block']} config={run['config_id']}", flush=True)
        try:
            subprocess.run(command, env=env, check=True, timeout=args.timeout)
            if not expected.is_file():
                raise RuntimeError(f"Adapter did not create {expected}")
            result = json.loads(expected.read_text(encoding="utf-8"))
            for key, expected_value in (
                ("run_id", run_id),
                ("config_id", run["config_id"]),
                ("scenario_id", plan.get("scenario_id", "all"))
            ):
                if result.get(key) != expected_value:
                    raise RuntimeError(
                        f"{expected} has {key}={result.get(key)!r}; expected {expected_value!r}"
                    )
            if not isinstance(result.get("metrics"), dict) or not result["metrics"]:
                raise RuntimeError(f"{expected} has no metrics object.")
            result.update({
                "block": run["block"],
                "position_in_block": run["position_in_block"],
                "seed": plan["seed"],
                "started_at": started_at,
                "finished_at": utc_now(),
                "runner_elapsed_seconds": round(time.monotonic() - started, 3)
            })
            expected.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        except Exception as exc:
            failures.append({"run_id": run_id, "error": str(exc)})
            print(f"FAILED {run_id}: {exc}", file=sys.stderr, flush=True)
            # Continue so one transient failure does not erase later observations.

    summary = {
        "seed": plan["seed"],
        "scenario_id": plan.get("scenario_id", "all"),
        "planned_runs": len(plan["runs"]),
        "failures": failures,
        "successful_runs": len(plan["runs"]) - len(failures)
    }
    (output_dir / "execution-summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
