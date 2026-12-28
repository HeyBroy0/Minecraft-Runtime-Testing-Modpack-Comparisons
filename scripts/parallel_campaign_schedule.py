#!/usr/bin/env python3
"""Expand the parallel-mod design into reproducible observation counts and duration estimates."""
from __future__ import annotations
import argparse
import json
from pathlib import Path

PAIRED_BLOCKS = 8
ARMS_PER_BLOCK = 2
SECONDS_PER_OBSERVATION_ESTIMATE = 480

def expand_conditions(plan: dict, profile_filter: str | None = None) -> list[dict]:
    profiles = plan["runner_profiles"]
    rows: list[dict] = []
    for family in plan["campaign_families"]:
        family_id = family["id"]
        for workload in family["workloads"]:
            wid = workload["id"]
            if family_id in {"c2me", "async"}:
                for profile_id, profile in profiles.items():
                    if profile_filter and profile_id != profile_filter:
                        continue
                    for workers in profile["mod_worker_counts"]:
                        rows.append({"family": family_id, "workload": wid, "factor": "mod_worker_count",
                                     "level": workers, "runner_profile": profile_id,
                                     "runner_label": profile["runner_label"]})
            elif family_id == "worldthreader":
                for dimensions in workload["dimensions"]:
                    if wid == "worldthreader-fixed-work-models":
                        for model in workload["work_models"]:
                            rows.append({"family": family_id, "workload": wid,
                                         "factor": "dimensions_and_work_model", "level": dimensions,
                                         "work_model": model["id"], "runner_profile": "4-vcpu",
                                         "runner_label": profiles["4-vcpu"]["runner_label"]})
                    else:
                        rows.append({"family": family_id, "workload": wid,
                                     "factor": "active_dimensions", "level": dimensions,
                                     "runner_profile": "4-vcpu",
                                     "runner_label": profiles["4-vcpu"]["runner_label"]})
            elif family_id == "scalablelux":
                for regions in [1, 2, 4]:
                    rows.append({"family": family_id, "workload": wid,
                                 "factor": "independent_light_update_regions", "level": regions,
                                 "runner_profile": "4-vcpu",
                                 "runner_label": profiles["4-vcpu"]["runner_label"]})
    return rows

def _timing(observations: int) -> dict:
    seconds = observations * SECONDS_PER_OBSERVATION_ESTIMATE
    return {"observations": observations, "estimated_serial_seconds": seconds,
            "estimated_serial_hours": round(seconds / 3600, 2),
            "estimated_serial_days": round(seconds / 86400, 2)}

def _family_counts(rows: list[dict]) -> dict:
    result: dict[str, int] = {}
    for row in rows:
        result[row["family"]] = result.get(row["family"], 0) + 1
    return result

def summarize(plan: dict) -> dict:
    all_rows = expand_conditions(plan)
    four_rows = expand_conditions(plan, "4-vcpu")
    full_observations = len(all_rows) * PAIRED_BLOCKS * ARMS_PER_BLOCK
    four_observations = len(four_rows) * PAIRED_BLOCKS * ARMS_PER_BLOCK
    return {
        "schema_version": 1,
        "paired_blocks_per_condition": PAIRED_BLOCKS,
        "arms_per_block": ARMS_PER_BLOCK,
        "estimated_seconds_per_observation": SECONDS_PER_OBSERVATION_ESTIMATE,
        "full_profile_design": {"conditions": len(all_rows), "conditions_by_family": _family_counts(all_rows),
                                **_timing(full_observations)},
        "4_vcpu_only_design": {"conditions": len(four_rows), "conditions_by_family": _family_counts(four_rows),
                               **_timing(four_observations)},
        "conditions": all_rows,
        "execution_note": "Serial-equivalent estimates, not wall-clock promises. Actual duration depends on runner availability, setup, world generation, and retries. Custom 8-vCPU and 16-vCPU labels must exist before those profiles can run."
    }

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    report = summarize(plan)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    main()
