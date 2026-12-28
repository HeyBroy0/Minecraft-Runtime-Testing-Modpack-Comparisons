#!/usr/bin/env python3
"""Validate parallel-mod campaign definitions without launching Minecraft."""
import argparse
import json
from pathlib import Path

EXPECTED_FAMILIES = {"c2me", "async", "worldthreader", "scalablelux"}
EXPECTED_WORKLOADS = {
    "c2me": {"c2me-cold-generation", "c2me-chunk-loading"},
    "async": {"async-entity-ai", "async-random-ticks"},
    "worldthreader": {"worldthreader-villager-ai", "worldthreader-block-entities", "worldthreader-random-ticks"},
    "scalablelux": {"scalablelux-light-transitions", "scalablelux-lighting-worldgen-interaction"},
}
REQUIRED_MEASUREMENTS = {
    "completed_work_per_30s_window", "completed_work_per_second",
    "mspt_mean_ms", "mspt_p50_ms", "mspt_p95_ms", "mspt_p99_ms",
    "mspt_sample_count", "tick_measurement_source", "time_to_steady_state_seconds",
    "jit_compilation_time_ms_and_availability", "active_workers_and_queue_depth",
    "per_thread_cpu_seconds_by_name_and_pool", "server_process_cpu_seconds",
    "cpu_quota_cores", "effective_cpuset_count", "process_affinity_count",
    "cpu_throttled_periods_and_time", "cpu_pressure", "rss_sampled_peak_bytes",
    "memory_current_and_limit", "gc_pause_events_and_total",
    "allocation_rate_or_explicitly_unavailable", "disk_read_and_write_bytes_for_chunk_io",
    "world_and_fixture_sha256", "runtime_mod_ids_versions_and_jar_sha256"
}


def validate_plan(plan):
    errors = []
    if not isinstance(plan, dict):
        return ["plan root must be a JSON object"]
    if plan.get("schema_version") != 1:
        errors.append("schema_version must equal 1")
    if plan.get("minecraft_version") != "26.3" or plan.get("loader") != "fabric":
        errors.append("plan must remain pinned to Minecraft 26.3 Fabric")
    if plan.get("java_major") != 25:
        errors.append("java_major must equal 25")
    profiles = plan.get("runner_profiles")
    expected_profiles = {
        "4-vcpu": (4, {1, 2, 4}),
        "8-vcpu": (8, {1, 2, 4, 8}),
        "16-vcpu": (16, {1, 2, 4, 8, 12})
    }
    if not isinstance(profiles, dict) or set(profiles) != set(expected_profiles):
        errors.append("runner_profiles must define exactly 4-vcpu, 8-vcpu, and 16-vcpu")
    else:
        for profile_id, (vcpus, expected_workers) in expected_profiles.items():
            profile = profiles[profile_id]
            if not isinstance(profile, dict):
                errors.append(f"{profile_id} must be an object")
                continue
            if profile.get("vcpus") != vcpus:
                errors.append(f"{profile_id}.vcpus must equal {vcpus}")
            if not isinstance(profile.get("runner_label"), str) or not profile["runner_label"].strip():
                errors.append(f"{profile_id}.runner_label must be non-empty")
            workers = profile.get("mod_worker_counts")
            if not isinstance(workers, list) or set(workers) != expected_workers:
                errors.append(f"{profile_id}.mod_worker_counts must equal {sorted(expected_workers)}")
            elif any(type(value) is not int or value > vcpus for value in workers):
                errors.append(f"{profile_id} contains a worker pool larger than the vCPU allocation")
        note = profiles.get("16-vcpu", {}).get("note", "")
        if "not a 12-vCPU" not in note:
            errors.append("16-vCPU profile must describe 12 workers on 16 vCPUs")
    design = plan.get("experimental_design")
    if not isinstance(design, dict) or design.get("paired_blocks_per_workload") != 8:
        errors.append("experimental_design must declare eight paired blocks")
    if not isinstance(design, dict) or design.get("independent_unit") != "randomized paired block":
        errors.append("randomized paired block must be the independent unit")
    warmup = plan.get("warmup")
    if not isinstance(warmup, dict):
        errors.append("warmup must be an object")
    else:
        expected = {
            "duration_seconds": 300, "windows": 10, "window_seconds": 30,
            "stable_consecutive_windows": 3, "throughput_tolerance_fraction": 0.05,
            "post_warmup_measurement_seconds": 120
        }
        for key, value in expected.items():
            if warmup.get(key) != value:
                errors.append(f"warmup.{key} must equal {value}")
        if not isinstance(warmup.get("jit_compilation_plateau"), dict) or warmup["jit_compilation_plateau"].get("required_when_supported") is not True:
            errors.append("JIT compilation plateau must be checked where supported")
    measurements = plan.get("required_measurements")
    if not isinstance(measurements, list) or not REQUIRED_MEASUREMENTS.issubset(set(measurements)):
        errors.append("required_measurements is missing warm-up, MSPT, resource, or provenance fields")
    families = plan.get("campaign_families")
    by_id = {
        row.get("id"): row for row in families
        if isinstance(row, dict) and isinstance(row.get("id"), str)
    } if isinstance(families, list) else {}
    if set(by_id) != EXPECTED_FAMILIES:
        errors.append("campaign_families must contain exactly C2ME, Async, Worldthreader, and ScalableLux")
    for family_id, expected_ids in EXPECTED_WORKLOADS.items():
        family = by_id.get(family_id)
        if not isinstance(family, dict):
            errors.append(f"{family_id} family is missing")
            continue
        candidate = family.get("candidate")
        if not isinstance(candidate, dict) or not candidate.get("version_id") or not candidate.get("version"):
            errors.append(f"{family_id} candidate needs an exact version and immutable version ID")
        workloads = family.get("workloads")
        actual_ids = {
            row.get("id") for row in workloads if isinstance(row, dict)
        } if isinstance(workloads, list) else set()
        if actual_ids != expected_ids:
            errors.append(f"{family_id} workload IDs must be exactly {sorted(expected_ids)}")
        for workload in workloads if isinstance(workloads, list) else []:
            if not isinstance(workload, dict):
                errors.append(f"{family_id} workload entries must be objects")
                continue
            workload_id = workload.get("id", "<unknown>")
            for field in ("required_counters", "correctness_checks", "required_hashes"):
                values = workload.get(field)
                if not isinstance(values, list) or not values or any(not isinstance(value, str) or not value.strip() for value in values):
                    errors.append(f"{workload_id}.{field} must be a non-empty string array")
            status = workload.get("status")
            if not isinstance(status, str) or not status.startswith("blocked-"):
                errors.append(f"{workload_id} must remain blocked until live probe passes")
        if family_id in {"c2me", "async"}:
            if candidate.get("pool_setting") not in {"globalExecutorParallelism", "maxThreads"}:
                errors.append(f"{family_id} must name its exact worker setting")
            if candidate.get("worker_counts_from_runner_profile") is not True:
                errors.append(f"{family_id} must use runner profile worker counts")
        if family_id == "worldthreader" and candidate.get("concurrency_factor") != "concurrently_ticking_dimensions":
            errors.append("Worldthreader must vary active dimensions, not a fictitious worker pool")
        if family_id == "scalablelux" and candidate.get("concurrency_factor") != "light_update_tasks":
            errors.append("ScalableLux must remain a light-update benchmark")
    compatibility = plan.get("full_modpack_compatibility")
    if not isinstance(compatibility, dict) or compatibility.get("status") != "blocked-no-versioned-pack-lock":
        errors.append("full modpack compatibility must remain blocked until exact lock exists")
    elif compatibility.get("required_lock_file") != "configs/full-modpack-lock.json":
        errors.append("full_modpack_compatibility.required_lock_file must be configs/full-modpack-lock.json")
    blockers = plan.get("execution_blockers")
    if not isinstance(blockers, list) or not blockers:
        errors.append("execution_blockers must remain non-empty until live integration is complete")
    if plan.get("execution_ready") is True and blockers:
        errors.append("execution_ready cannot be true while execution blockers remain")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--campaign", choices=["all", "c2me", "async", "worldthreader", "scalablelux"], default="all")
    parser.add_argument("--require-executable", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"unable to read campaign plan: {exc}") from exc
    errors = validate_plan(plan)
    if errors:
        raise SystemExit("\n".join(f"ERROR: {error}" for error in errors))
    if args.require_executable and plan.get("execution_ready") is not True:
        raise SystemExit("Campaign execution is blocked:\n- " + "\n- ".join(plan.get("execution_blockers", [])))
    selected = plan["campaign_families"] if args.campaign == "all" else [family for family in plan["campaign_families"] if family["id"] == args.campaign]
    report = {
        "schema_version": 1,
        "campaign": args.campaign,
        "status": "ready" if plan.get("execution_ready") else "blocked",
        "execution_ready": bool(plan.get("execution_ready")),
        "workloads": [
            {
                "family": family["id"], "id": workload["id"], "status": workload["status"],
                "required_counters": workload["required_counters"],
                "correctness_checks": workload["correctness_checks"],
                "required_hashes": workload["required_hashes"]
            }
            for family in selected for workload in family["workloads"]
        ],
        "blockers": plan["execution_blockers"],
        "full_modpack_compatibility": plan["full_modpack_compatibility"]
    }
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
