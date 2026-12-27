#!/usr/bin/env python3
"""Sequentially execute a generated multi-workload plan through a benchmark adapter."""
import argparse
import json
import math
import os
import shlex
import shutil
import statistics
import subprocess
import sys
import time
from collections import defaultdict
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


def scenario_for_run(run, plan):
    return str(run.get("scenario_id") or plan.get("scenario_id", "all"))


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
            backup = path.with_suffix(".unparsed.txt")
            if not backup.exists():
                path.replace(backup)
    record.update({
        "run_id": run["run_id"],
        "config_id": run["config_id"],
        "scenario_id": scenario_for_run(run, plan),
        "block": run["block"],
        "position_in_block": run["position_in_block"],
        "seed": plan["seed"],
        "started_at": started_at,
        "finished_at": utc_now(),
        "runner_elapsed_seconds": round(time.monotonic() - started, 6),
        "valid": False,
        "failure_reason": str(error),
    })
    if not isinstance(record.get("metrics"), dict):
        record["metrics"] = {}

    # Preserve intended workload inputs on failed setup/measurement attempts so
    # the post-run work-equivalence audit can explain what was not completed.
    matrix_path = os.environ.get("MCRT_MATRIX")
    if matrix_path:
        try:
            matrix = json.loads(Path(matrix_path).read_text(encoding="utf-8"))
            scenario = next(
                (item for item in matrix.get("scenarios", []) if item.get("id") == scenario_for_run(run, plan)),
                None,
            )
            if scenario:
                record["workload_parameters"] = scenario.get("parameters", {})
                record["benchmark_commands"] = scenario.get("benchmark_commands") or [
                    scenario.get("benchmark_command")
                ]
                record["work_metric_expectations"] = scenario.get("work_metric_expectations", {})
        except (OSError, json.JSONDecodeError, AttributeError, TypeError):
            pass
    log_path = path.with_suffix(".server.log")
    if log_path.is_file():
        record["server_log"] = str(log_path)

    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


def summarize_durations(values):
    if not values:
        return {"n": 0, "mean_seconds": None, "median_seconds": None, "max_seconds": None}
    return {
        "n": len(values),
        "mean_seconds": statistics.fmean(values),
        "median_seconds": statistics.median(values),
        "max_seconds": max(values),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--schedule", required=True)
    parser.add_argument("--adapter", required=True, help="Adapter command, e.g. python adapters/server.py")
    parser.add_argument("--output-dir", default="results/raw")
    parser.add_argument("--timeout", type=int, default=2400)
    parser.add_argument(
        "--stop-starting-at-epoch", type=float, default=None,
        help="Finish the current server run, then skip unstarted runs at/after this Unix epoch.",
    )
    args = parser.parse_args()
    if args.timeout < 1:
        parser.error("--timeout must be positive.")
    if args.stop_starting_at_epoch is not None and not math.isfinite(args.stop_starting_at_epoch):
        parser.error("--stop-starting-at-epoch must be a finite Unix timestamp.")

    campaign_started_at = utc_now()
    campaign_started = time.monotonic()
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
    successful_run_ids = []
    attempted_run_ids = []
    duration_by_workload = defaultdict(list)
    workload_counts = defaultdict(int)

    def save_execution_summary(skipped_runs=None, stopped_early=False):
        skipped_runs = skipped_runs or []
        total_elapsed = time.monotonic() - campaign_started
        run_durations = [value for values in duration_by_workload.values() for value in values]
        summary = {
            "seed": plan["seed"],
            "scenario_id": plan.get("scenario_id", "all"),
            "workload_ids": plan.get("workload_ids", [plan.get("scenario_id", "all")]),
            "started_at": campaign_started_at,
            "updated_at": utc_now(),
            "elapsed_seconds": round(total_elapsed, 6),
            "planned_runs": len(plan["runs"]),
            "attempted_runs": len(attempted_run_ids),
            "successful_runs": len(successful_run_ids),
            "failed_runs": len(failures),
            "skipped_runs": len(skipped_runs),
            "stopped_early": bool(stopped_early),
            "stop_starting_at_epoch": args.stop_starting_at_epoch,
            "next_run_id": skipped_runs[0].get("run_id") if skipped_runs else None,
            "skipped_run_ids": [str(row.get("run_id")) for row in skipped_runs],
            "configuration_count": len(plan.get("configuration_ids", [])),
            "workload_count": len(plan.get("workload_ids", [plan.get("scenario_id", "all")])),
            "repetitions": plan.get("repetitions"),
            "runs_per_block": (
                len(plan.get("configuration_ids", []))
                * len(plan.get("workload_ids", [plan.get("scenario_id", "all")]))
            ),
            "run_duration_summary": summarize_durations(run_durations),
            "workload_run_counts": dict(sorted(workload_counts.items())),
            "workload_duration_summaries": {
                workload: summarize_durations(values)
                for workload, values in sorted(duration_by_workload.items())
            },
            "successful_run_ids": list(successful_run_ids),
            "attempted_run_ids": list(attempted_run_ids),
            "failures": list(failures),
        }
        target = output_dir / "execution-summary.json"
        temporary = target.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        os.replace(temporary, target)

    stopped_early = False
    skipped_runs = []
    for run_index, run in enumerate(plan["runs"]):
        if (
            args.stop_starting_at_epoch is not None
            and time.time() >= args.stop_starting_at_epoch
        ):
            stopped_early = True
            skipped_runs = plan["runs"][run_index:]
            print(
                f"Time budget reached; finishing after {len(attempted_run_ids)} attempts "
                f"and skipping {len(skipped_runs)} unstarted runs.",
                flush=True,
            )
            break
        if not isinstance(run, dict):
            raise SystemExit("Every scheduled run must be an object.")
        for key in ("run_id", "config_id", "block", "position_in_block"):
            if key not in run:
                raise SystemExit(f"Scheduled run is missing {key}.")
        run_id = str(run["run_id"])
        workload_id = scenario_for_run(run, plan)
        expected = output_dir / f"{run_id}.json"
        if expected.exists():
            raise SystemExit(f"Refusing to overwrite existing result: {expected}")
        started_at = utc_now()
        started = time.monotonic()
        attempted_run_ids.append(run_id)
        env = os.environ.copy()
        env.update({
            "MCRT_RUN_ID": run_id,
            "MCRT_CONFIG_ID": str(run["config_id"]),
            "MCRT_SCENARIO_ID": workload_id,
            "MCRT_REPETITION": str(run["block"]),
            "MCRT_BLOCK": str(run["block"]),
            "MCRT_POSITION_IN_BLOCK": str(run["position_in_block"]),
            "MCRT_SEED": str(plan["seed"]),
            "MCRT_OUTPUT_DIR": str(output_dir),
            "MCRT_PLAN_FILE": str(plan_path),
        })
        print(
            f"[{run_id}] block={run['block']} position={run['position_in_block']} "
            f"workload={workload_id} config={run['config_id']}",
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
                ("scenario_id", workload_id),
            ):
                if result.get(key) != expected_value:
                    raise RuntimeError(
                        f"{expected} has {key}={result.get(key)!r}; expected {expected_value!r}"
                    )
            if result.get("valid", True) is not True:
                raise RuntimeError(f"{expected} is marked invalid by the adapter.")
            validate_metrics(result.get("metrics"))
            elapsed = time.monotonic() - started
            result.update({
                "block": run["block"],
                "position_in_block": run["position_in_block"],
                "seed": plan["seed"],
                "started_at": started_at,
                "finished_at": utc_now(),
                "runner_elapsed_seconds": round(elapsed, 6),
                "valid": True,
            })
            expected.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
            successful_run_ids.append(run_id)
            duration_by_workload[workload_id].append(elapsed)
            workload_counts[workload_id] += 1
        except Exception as exc:
            elapsed = time.monotonic() - started
            failures.append({
                "run_id": run_id,
                "scenario_id": workload_id,
                "config_id": run["config_id"],
                "error": str(exc),
            })
            duration_by_workload[workload_id].append(elapsed)
            workload_counts[workload_id] += 1
            print(f"FAILED {run_id}: {exc}", file=sys.stderr, flush=True)
            write_failure_record(expected, run, plan, started_at, started, exc)
            # Continue so one transient failure does not erase later observations.
        # Atomically checkpoint after every attempted observation.
        save_execution_summary()

    save_execution_summary(skipped_runs=skipped_runs, stopped_early=stopped_early)
    summary = json.loads((output_dir / "execution-summary.json").read_text(encoding="utf-8"))
    print(
        f"Campaign execution: {summary['elapsed_seconds']:.3f}s; "
        f"{summary['successful_runs']}/{summary['attempted_runs']} attempted successful; "
        f"{summary['skipped_runs']} skipped.",
        flush=True,
    )
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
