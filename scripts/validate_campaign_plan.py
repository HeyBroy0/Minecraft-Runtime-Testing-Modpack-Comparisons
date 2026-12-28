#!/usr/bin/env python3
"""Validate the CPU scaling plan and its checked-in worker overlay templates."""
import argparse
import json
import re
import tomllib
from pathlib import Path

try:
    from scripts.validate_matrix import validate_runtime_overlay
except ImportError:
    from validate_matrix import validate_runtime_overlay


WORKER_LEVELS = (1, 2, 3, 4, 8, 12)


EXPECTED_WORKLOADS = {
    "c2me-cold-generation": {
        "modrinth_version_id": "JlCCrfKD",
        "mod_id": "c2me-base",
        "version": "0.4.2-alpha.0.134+26.3",
        "pool_setting": "globalExecutorParallelism",
        "thread_prefix": "c2me-worker-",
        "diagnostic": "Global Executor Parallelism: {workers} configured,",
    },
    "async-entity-ai": {
        "modrinth_version_id": "5tXWKEUf",
        "mod_id": "async",
        "version": "0.2.6-hotfix+alpha-26.3",
        "pool_setting": "maxThreads",
        "thread_prefix": "Async-Tick-Pool-Thread-",
        "diagnostic": "Initialized Pool with {workers} threads",
    },
    "async-random-ticks": {
        "modrinth_version_id": "5tXWKEUf",
        "mod_id": "async",
        "version": "0.2.6-hotfix+alpha-26.3",
        "pool_setting": "maxThreads",
        "thread_prefix": "Async-Tick-Pool-Thread-",
        "diagnostic": "Initialized Pool with {workers} threads",
    },
}


def validate_campaign_plan(plan, repository_root):
    errors = []
    if not isinstance(plan, dict):
        return ["campaign plan root must be an object"]
    if plan.get("schema_version") != 1:
        errors.append("campaign plan schema_version must equal 1")

    workloads = plan.get("workloads")
    if not isinstance(workloads, list):
        return errors + ["workloads must be an array"]
    workloads_by_id = {
        item.get("id"): item for item in workloads
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }
    if set(workloads_by_id) != set(EXPECTED_WORKLOADS):
        errors.append("workloads must contain exactly the pinned C2ME, Async AI, and Async random-tick campaigns")

    overlays_by_workload = plan.get("runtime_overlay_specs")
    if not isinstance(overlays_by_workload, dict):
        return errors + ["runtime_overlay_specs must be an object"]

    root = Path(repository_root).resolve()
    if not root.is_dir():
        return errors + ["repository_root must be an existing directory"]

    for workload_id, expected in EXPECTED_WORKLOADS.items():
        workload = workloads_by_id.get(workload_id)
        if not isinstance(workload, dict):
            errors.append(f"{workload_id}: workload definition is missing")
            continue
        if workload.get("modrinth_version_id") != expected["modrinth_version_id"]:
            errors.append(f"{workload_id}: pinned Modrinth version ID changed")
        if workload.get("version") != expected["version"]:
            errors.append(f"{workload_id}: pinned mod version changed")
        if workload.get("pool_setting") != expected["pool_setting"]:
            errors.append(f"{workload_id}: worker setting does not match the pinned mod")
        runtime_requirements = workload.get("runtime_requirements")
        if not isinstance(runtime_requirements, dict):
            errors.append(f"{workload_id}: runtime_requirements is missing")
        else:
            if runtime_requirements.get("require_worker_verification") is not True:
                errors.append(f"{workload_id}: effective worker verification must be mandatory")
            if runtime_requirements.get("require_per_thread_cpu") is not True:
                errors.append(f"{workload_id}: per-thread CPU attribution must be mandatory")
            if runtime_requirements.get("require_runtime_metadata") is not True:
                errors.append(f"{workload_id}: runtime metadata must be mandatory")
            if runtime_requirements.get("require_management_protocol") is not True:
                errors.append(f"{workload_id}: exact-version MSMP startup/readiness probe must be mandatory")
            if runtime_requirements.get("expected_java_major") != 25:
                errors.append(f"{workload_id}: Java major must be pinned to 25")
            if runtime_requirements.get("expected_minecraft_version") != "26.3":
                errors.append(f"{workload_id}: Minecraft must remain pinned to 26.3")
            if expected["mod_id"] not in runtime_requirements.get("required_thread_pools", []):
                errors.append(f"{workload_id}: required thread pool must be attributed by mod ID")
            if runtime_requirements.get("require_runtime_metadata") is not True:
                errors.append(f"{workload_id}: hardware/JVM/server/mod metadata must be mandatory")
            if runtime_requirements.get("expected_java_major") != 25:
                errors.append(f"{workload_id}: expected Java major must remain pinned to 25")
            if runtime_requirements.get("expected_minecraft_version") != "26.3":
                errors.append(f"{workload_id}: expected Minecraft version must remain pinned to 26.3")
        if not str(workload.get("runtime_status", "")).startswith("blocked-until"):
            errors.append(f"{workload_id}: workload must remain blocked until its server-side telemetry bridge exists")

        contract = workload.get("telemetry_contract")
        if not isinstance(contract, dict):
            errors.append(f"{workload_id}: telemetry_contract is missing")
        else:
            for name in ("required_counters", "required_correctness_checks", "required_hashes"):
                values = contract.get(name)
                if not isinstance(values, list) or not values:
                    errors.append(f"{workload_id}: telemetry_contract.{name} must be non-empty")

        overlay_group = overlays_by_workload.get(workload_id)
        if not isinstance(overlay_group, dict):
            errors.append(f"{workload_id}: runtime overlay group is missing")
            continue
        if overlay_group.get("modrinth_version_id") != expected["modrinth_version_id"]:
            errors.append(f"{workload_id}: overlay group Modrinth version ID is incorrect")
        levels = overlay_group.get("overlays_by_worker_count")
        if not isinstance(levels, dict):
            # Schema-v1 plan maps the four levels directly as string keys.
            levels = {key: value for key, value in overlay_group.items() if key in {"1", "2", "3", "4", "8", "12"}}
        if set(levels) != {str(level) for level in WORKER_LEVELS}:
            errors.append(f"{workload_id}: overlay levels must be exactly {list(WORKER_LEVELS)}")
            continue
        for level in WORKER_LEVELS:
            label = f"{workload_id}.workers-{level}"
            overlay = levels[str(level)]
            errors.extend(validate_runtime_overlay(overlay, label))
            if not isinstance(overlay, dict):
                continue
            if overlay.get("mod_id") != expected["mod_id"]:
                errors.append(f"{label}: incorrect pinned Fabric mod ID")
            if overlay.get("expected_version") != expected["version"]:
                errors.append(f"{label}: incorrect pinned Fabric mod version")
            if overlay.get("worker_thread_prefix") != expected["thread_prefix"]:
                errors.append(f"{label}: incorrect worker thread prefix")
            if overlay.get("worker_setting") != expected["pool_setting"]:
                errors.append(f"{label}: incorrect worker setting key")
            if overlay.get("worker_count") != level:
                errors.append(f"{label}: worker_count does not match its level key")
            regex = overlay.get("worker_verification_regex", "")
            if expected["mod_id"] == "c2me-base":
                if not re.search(r"globalExecutorParallelism", str(overlay.get("settings"))):
                    errors.append(f"{label}: C2ME overlay must set globalExecutorParallelism")
                expected_line = expected["diagnostic"].format(workers=level)
            else:
                settings = overlay.get("settings", {})
                if settings.get("enableAsyncSpawn") is not False:
                    errors.append(f"{label}: Async spawn must remain disabled")
                expected_random_ticks = workload_id == "async-random-ticks"
                if settings.get("enableAsyncRandomTicks") is not expected_random_ticks:
                    errors.append(f"{label}: Async random-tick setting is not isolated by workload")
                expected_line = expected["diagnostic"].format(workers=level)
            try:
                if re.search(regex, expected_line) is None:
                    errors.append(f"{label}: worker verification regex does not match pinned startup diagnostic")
            except re.error:
                pass

            overlay_file = overlay.get("overlay_file")
            if isinstance(overlay_file, str):
                source = Path(overlay_file)
                if source.is_absolute() or ".." in source.parts or not source.parts:
                    errors.append(f"{label}: overlay_file must be repository-relative")
                    continue
                resolved = (root / source).resolve()
                if root not in resolved.parents or not resolved.is_file():
                    errors.append(f"{label}: overlay_file is missing or escapes repository root")
                    continue
                try:
                    parsed = tomllib.loads(resolved.read_text(encoding="utf-8"))
                except (OSError, tomllib.TOMLDecodeError) as exc:
                    errors.append(f"{label}: invalid TOML overlay: {exc}")
                    continue
                if parsed != overlay.get("settings"):
                    errors.append(f"{label}: overlay file values do not match settings metadata")

    completion = plan.get("workload_completion_contracts")
    if not isinstance(completion, dict) or not isinstance(completion.get("redstone"), dict):
        errors.append("redstone direct activation and correctness contract is required")
    elif completion["redstone"].get("status") != "blocked-no-runtime-emitter":
        errors.append("redstone must remain blocked until a direct activation emitter exists")

    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan")
    parser.add_argument("--repository-root", default=".")
    args = parser.parse_args()
    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    errors = validate_campaign_plan(plan, args.repository_root)
    if errors:
        raise SystemExit("\\n".join(f"ERROR: {error}" for error in errors))
    print("CPU scaling campaign plan and all pinned TOML overlays are valid; runtime workload gates remain closed.")


if __name__ == "__main__":
    main()
