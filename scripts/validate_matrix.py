#!/usr/bin/env python3
"""Validate the declarative server benchmark matrix before allocating benchmark time."""
import argparse
import json
import math
import re
import tomllib
from pathlib import Path
from urllib.parse import urlparse


def is_number(value, *, allow_zero=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return False
    return value >= 0 if allow_zero else value > 0


def validate_runtime_overlay(overlay, label):
    errors = []
    if not isinstance(overlay, dict):
        return [f"{label} must be an object"]
    required = ("mod_id", "expected_version", "config_path", "settings",
                "worker_count", "worker_setting", "worker_verification_regex",
                "worker_thread_prefix")
    for name in required:
        if name not in overlay:
            errors.append(f"{label}.{name} is required")
    for name in ("mod_id", "expected_version", "config_path", "worker_setting",
                 "worker_verification_regex", "worker_thread_prefix"):
        value = overlay.get(name)
        if not isinstance(value, str) or not value.strip():
            errors.append(f"{label}.{name} must be a non-empty string")
    path = overlay.get("config_path")
    if isinstance(path, str):
        candidate = Path(path)
        if candidate.is_absolute() or ".." in candidate.parts or not candidate.parts:
            errors.append(f"{label}.config_path must be a safe relative path")
    count = overlay.get("worker_count")
    if type(count) is not int or count not in (1, 2, 3, 4, 8, 12):
        errors.append(f"{label}.worker_count must be one of 1, 2, 3, 4, 8, or 12")
    settings = overlay.get("settings")
    if not isinstance(settings, dict) or not settings:
        errors.append(f"{label}.settings must be a non-empty object")
    elif overlay.get("worker_setting") not in settings or settings.get(overlay.get("worker_setting")) != count:
        errors.append(f"{label}.worker_setting in settings must equal worker_count")
    regex = overlay.get("worker_verification_regex")
    if isinstance(regex, str) and regex:
        try:
            compiled = re.compile(regex, re.IGNORECASE)
            if "workers" not in compiled.groupindex:
                errors.append(f"{label}.worker_verification_regex requires a named 'workers' group")
        except re.error as exc:
            errors.append(f"{label}.worker_verification_regex is invalid: {exc}")
    source = overlay.get("overlay_file")
    if source is not None:
        if not isinstance(source, str) or not source.strip():
            errors.append(f"{label}.overlay_file must be a non-empty repository-relative path")
        else:
            candidate = Path(source)
            if candidate.is_absolute() or ".." in candidate.parts or not candidate.parts:
                errors.append(f"{label}.overlay_file must be a safe repository-relative path")
    return errors


def validate_runtime_requirements(requirements, scenario_id):
    errors = []
    if not isinstance(requirements, dict):
        return [f"{scenario_id}: runtime_requirements must be an object"]
    cores = requirements.get("required_cpu_cores")
    if cores is not None and (type(cores) is not int or cores < 1):
        errors.append(f"{scenario_id}: runtime_requirements.required_cpu_cores must be a positive integer")
    for name in ("require_worker_verification", "require_per_thread_cpu", "require_runtime_metadata", "require_management_protocol"):
        if name in requirements and type(requirements[name]) is not bool:
            errors.append(f"{scenario_id}: runtime_requirements.{name} must be boolean")
    expected_java = requirements.get("expected_java_major")
    if expected_java is not None and (type(expected_java) is not int or expected_java < 1):
        errors.append(f"{scenario_id}: runtime_requirements.expected_java_major must be a positive integer")
    expected_minecraft = requirements.get("expected_minecraft_version")
    if expected_minecraft is not None and (
        not isinstance(expected_minecraft, str) or not expected_minecraft.strip()
    ):
        errors.append(f"{scenario_id}: runtime_requirements.expected_minecraft_version must be a non-empty string")
    pools = requirements.get("required_thread_pools", [])
    if not isinstance(pools, list) or any(not isinstance(pool, str) or not pool.strip() for pool in pools):
        errors.append(f"{scenario_id}: runtime_requirements.required_thread_pools must be an array of non-empty strings")
    timeout = requirements.get("worker_verification_timeout_seconds", 30)
    if not is_number(timeout):
        errors.append(f"{scenario_id}: runtime_requirements.worker_verification_timeout_seconds must be positive")
    if pools and requirements.get("require_per_thread_cpu") is not True:
        errors.append(f"{scenario_id}: required_thread_pools requires require_per_thread_cpu=true")
    return errors


def validate_runtime_telemetry_spec(spec, scenario_id):
    errors = []
    if not isinstance(spec, dict):
        return [f"{scenario_id}: runtime_telemetry must be an object"]
    if spec.get("schema_version", 1) != 1:
        errors.append(f"{scenario_id}: runtime_telemetry.schema_version must equal 1")
    expected = {
        "warmup_duration_seconds": 300,
        "window_seconds": 30,
        "stable_windows_required": 3,
        "stability_tolerance_fraction": 0.05,
        "post_warmup_duration_seconds": 120,
    }
    for name, value in expected.items():
        if spec.get(name, value) != value:
            errors.append(f"{scenario_id}: runtime_telemetry.{name} must equal {value}")
    for name in ("warmup_commands", "required_counters",
                 "required_correctness_checks", "required_hashes"):
        values = spec.get(name)
        if not isinstance(values, list) or not values or any(
            not isinstance(item, str) or not item.strip() for item in values
        ):
            errors.append(f"{scenario_id}: runtime_telemetry.{name} must be a non-empty string array")
    expectations = spec.get("counter_expectations", {})
    if not isinstance(expectations, dict):
        errors.append(f"{scenario_id}: runtime_telemetry.counter_expectations must be an object")
    elif any(type(value) is not int or value < 0 for value in expectations.values()):
        errors.append(f"{scenario_id}: runtime_telemetry.counter_expectations values must be non-negative integers")
    return errors


def validate(data):
    errors = []
    if not isinstance(data, dict):
        return ["matrix root must be a JSON object"]

    java_version = data.get("java_version")
    if not re.fullmatch(r"\d+", str(java_version or "")):
        errors.append("java_version must be a numeric Java major version")

    configs, scenarios = data.get("configurations"), data.get("scenarios")
    if not isinstance(configs, list) or not configs:
        errors.append("configurations must be a non-empty array")
        configs = []
    if not isinstance(scenarios, list) or not scenarios:
        errors.append("scenarios must be a non-empty array")
        scenarios = []

    config_ids = []
    scenario_ids = []
    for config in configs:
        if not isinstance(config, dict):
            errors.append("each configuration must be an object")
            continue
        config_id = config.get("id")
        if not isinstance(config_id, str) or not config_id.strip():
            errors.append("every configuration requires a non-empty string id")
        else:
            config_ids.append(config_id)
        domains = config.get("domains")
        if (
            not isinstance(domains, list)
            or not domains
            or any(not isinstance(domain, str) or not domain.strip() for domain in domains)
        ):
            errors.append(f"{config_id or '<unknown>'}: domains must be a non-empty string array")
        elif len(domains) != len(set(domains)):
            errors.append(f"{config_id}: domains must not contain duplicates")

    for scenario in scenarios:
        if not isinstance(scenario, dict):
            errors.append("each scenario must be an object")
            continue
        scenario_id = scenario.get("id")
        if not isinstance(scenario_id, str) or not scenario_id.strip():
            errors.append("every scenario requires a non-empty string id")
        else:
            scenario_ids.append(scenario_id)
        domain = scenario.get("domain")
        if not isinstance(domain, str) or not domain.strip():
            errors.append(f"{scenario_id or '<unknown>'}: domain is required")

    if len(config_ids) != len(set(config_ids)):
        errors.append("configuration IDs must be unique")
    if len(scenario_ids) != len(set(scenario_ids)):
        errors.append("scenario IDs must be unique")

    scenario_by_id = {
        item.get("id"): item for item in scenarios
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }
    for required_blocked in ("entity-ai", "redstone-clock", "chunk-generation"):
        if required_blocked in scenario_by_id:
            blocked_scenario = scenario_by_id[required_blocked]
            if blocked_scenario.get("dispatch_blocked") is not True:
                errors.append(
                    f"{required_blocked}: direct workload instrumentation is absent; dispatch_blocked must remain true"
                )

    baseline = data.get("baseline_config")
    if baseline not in config_ids:
        errors.append("baseline_config must name one configured configuration")

    config_by_id = {
        item.get("id"): item for item in configs
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }

    for config in configs:
        if not isinstance(config, dict):
            continue
        overlays = config.get("runtime_overlays", [])
        if not isinstance(overlays, list):
            errors.append(f"{config.get('id', '<unknown>')}: runtime_overlays must be an array")
            continue
        overlay_ids = []
        for index, overlay in enumerate(overlays):
            errors.extend(validate_runtime_overlay(
                overlay, f"{config.get('id', '<unknown>')}.runtime_overlays[{index}]"
            ))
            if isinstance(overlay, dict) and isinstance(overlay.get("mod_id"), str):
                overlay_ids.append(overlay["mod_id"])
        if len(overlay_ids) != len(set(overlay_ids)):
            errors.append(f"{config.get('id', '<unknown>')}: runtime_overlays must not repeat mod_id")

    for scenario in scenarios:
        if not isinstance(scenario, dict):
            continue
        scenario_id = scenario.get("id") or "<unknown>"
        if "dispatch_blocked" in scenario and type(scenario["dispatch_blocked"]) is not bool:
            errors.append(f"{scenario_id}: dispatch_blocked must be boolean")
        if scenario.get("dispatch_blocked") is True:
            reason = scenario.get("dispatch_block_reason")
            if not isinstance(reason, str) or not reason.strip():
                errors.append(f"{scenario_id}: blocked dispatch requires a non-empty dispatch_block_reason")
        if "runtime_requirements" in scenario:
            errors.extend(validate_runtime_requirements(scenario["runtime_requirements"], scenario_id))
            requirements = scenario.get("runtime_requirements")
            if isinstance(requirements, dict) and requirements.get("require_management_protocol") is True:
                domain = scenario.get("domain")
                selected_configs = [
                    item for item in configs
                    if isinstance(item, dict)
                    and isinstance(item.get("domains"), list)
                    and domain in item["domains"]
                ]
                for selected_config in selected_configs:
                    pack = selected_config.get("server_pack", {})
                    if not isinstance(pack, dict) or not isinstance(pack.get("management_protocol"), dict):
                        errors.append(
                            f"{scenario_id}: configuration {selected_config.get('id', '<unknown>')} "
                            "requires a server_pack.management_protocol contract"
                        )
        if "runtime_telemetry" in scenario:
            errors.extend(validate_runtime_telemetry_spec(scenario["runtime_telemetry"], scenario_id))
        if scenario.get("runtime_telemetry") is not None:
            requirements = scenario.get("runtime_requirements")
            if not isinstance(requirements, dict) or requirements.get("require_worker_verification") is not True:
                errors.append(f"{scenario_id}: runtime_telemetry requires require_worker_verification=true")
        domain = scenario.get("domain")
        if isinstance(domain, str) and domain:
            selected = [
                item for item in configs
                if isinstance(item, dict) and isinstance(item.get("domains"), list) and domain in item["domains"]
            ]
            if len(selected) < 2:
                errors.append(f"{scenario_id}: domain '{domain}' must select a baseline and at least one candidate")
            baseline_config = config_by_id.get(baseline) if isinstance(baseline, str) else None
            baseline_domains = baseline_config.get("domains") if baseline_config else None
            if baseline_config and (
                not isinstance(baseline_domains, list) or domain not in baseline_domains
            ):
                errors.append(f"{scenario_id}: baseline_config '{baseline}' is not enabled for domain '{domain}'")

        single_command = scenario.get("benchmark_command")
        multiple_commands = scenario.get("benchmark_commands")
        valid_single = isinstance(single_command, str) and bool(single_command.strip())
        valid_multiple = (
            isinstance(multiple_commands, list)
            and bool(multiple_commands)
            and all(isinstance(command, str) and command.strip() for command in multiple_commands)
        )
        if not valid_single and not valid_multiple:
            errors.append(f"{scenario_id}: benchmark_command or non-empty benchmark_commands is required")
        setup_commands = scenario.get("setup_commands", [])
        if not isinstance(setup_commands, list) or any(not isinstance(command, str) or not command.strip() for command in setup_commands):
            errors.append(f"{scenario_id}: setup_commands must be an array of non-empty strings")
        setup_wait = scenario.get("setup_wait_seconds", 0)
        if not is_number(setup_wait, allow_zero=True):
            errors.append(f"{scenario_id}: setup_wait_seconds must be a non-negative number")
            setup_wait = 0
        setup_timeout = scenario.get("setup_timeout_seconds")
        if setup_timeout is not None:
            if not is_number(setup_timeout) or float(setup_timeout) < float(setup_wait):
                errors.append(
                    f"{scenario_id}: setup_timeout_seconds must be positive and at least setup_wait_seconds"
                )
        if not is_number(scenario.get("measurement_timeout_seconds", 1800)):
            errors.append(f"{scenario_id}: measurement_timeout_seconds must be a positive number")

        parameters = scenario.get("parameters", {})
        if not isinstance(parameters, dict):
            errors.append(f"{scenario_id}: parameters must be an object")
            parameters = {}

        setup_checks = scenario.get("setup_output_checks", [])
        if not isinstance(setup_checks, list):
            errors.append(f"{scenario_id}: setup_output_checks must be an array")
        else:
            for index, check in enumerate(setup_checks):
                if not isinstance(check, dict):
                    errors.append(f"{scenario_id}: setup_output_checks[{index}] must be an object")
                    continue
                metric_name = check.get("metric_name")
                pattern = check.get("pattern")
                expected_count = check.get("expected_count")
                if not isinstance(metric_name, str) or not metric_name.strip():
                    errors.append(f"{scenario_id}: setup_output_checks[{index}] requires metric_name")
                if not isinstance(pattern, str) or not pattern:
                    errors.append(f"{scenario_id}: setup_output_checks[{index}] requires a regex pattern")
                else:
                    try:
                        re.compile(pattern)
                    except re.error as exc:
                        errors.append(f"{scenario_id}: invalid setup check regex: {exc}")
                if isinstance(expected_count, bool) or not isinstance(expected_count, int) or expected_count < 0:
                    errors.append(f"{scenario_id}: setup_output_checks[{index}].expected_count must be a non-negative integer")
                metric_value = check.get("metric_value")
                if metric_value is not None and not is_number(metric_value, allow_zero=True):
                    errors.append(f"{scenario_id}: setup_output_checks[{index}].metric_value must be a finite number")

        forbidden_patterns = scenario.get("setup_forbidden_patterns", [])
        if not isinstance(forbidden_patterns, list) or any(not isinstance(pattern, str) or not pattern for pattern in forbidden_patterns):
            errors.append(f"{scenario_id}: setup_forbidden_patterns must be an array of non-empty regex strings")
        else:
            for pattern in forbidden_patterns:
                try:
                    re.compile(pattern)
                except re.error as exc:
                    errors.append(f"{scenario_id}: invalid forbidden setup regex: {exc}")

        expectations = scenario.get("work_metric_expectations", {})
        if not isinstance(expectations, dict):
            errors.append(f"{scenario_id}: work_metric_expectations must be an object")
        else:
            safe_setup_checks = setup_checks if isinstance(setup_checks, list) else []
            captured_patterns = scenario.get("metric_patterns")
            if not isinstance(captured_patterns, dict):
                captured_patterns = {}
            allowed_actual_metrics = {
                check.get("metric_name") for check in safe_setup_checks
                if isinstance(check, dict) and isinstance(check.get("metric_name"), str)
            } | set(captured_patterns)
            for metric_name, parameter_name in expectations.items():
                if metric_name not in allowed_actual_metrics:
                    errors.append(f"{scenario_id}: work expectation metric '{metric_name}' is not captured")
                if not isinstance(parameter_name, str) or parameter_name not in parameters:
                    errors.append(f"{scenario_id}: work expectation '{metric_name}' must reference a declared parameter")

        patterns = scenario.get("metric_patterns")
        if not isinstance(patterns, dict) or not patterns:
            errors.append(f"{scenario_id}: metric_patterns must be a non-empty object")
            continue
        for name, pattern in patterns.items():
            if not isinstance(name, str) or not name.strip() or not isinstance(pattern, str):
                errors.append(f"{scenario_id}: metric names and regexes must be non-empty strings")
                continue
            try:
                compiled = re.compile(pattern)
                if "value" not in compiled.groupindex and compiled.groups < 1:
                    errors.append(f"{scenario_id}.{name}: regex needs a capture group or named 'value' group")
            except re.error as exc:
                errors.append(f"{scenario_id}.{name}: invalid regex: {exc}")

        derived_metrics = scenario.get("derived_metrics", {})
        if not isinstance(derived_metrics, dict):
            errors.append(f"{scenario_id}: derived_metrics must be an object")
        else:
            for derived_name, definition in derived_metrics.items():
                if not isinstance(definition, dict):
                    errors.append(f"{scenario_id}.{derived_name}: derived metric definition must be an object")
                    continue
                if definition.get("operation") != "reciprocal_scale":
                    errors.append(f"{scenario_id}.{derived_name}: unsupported derived metric operation")
                source_metric = definition.get("source_metric")
                if source_metric not in patterns:
                    errors.append(f"{scenario_id}.{derived_name}: source_metric must name a captured metric")
                scale = definition.get("scale")
                if not is_number(scale) or scale <= 0:
                    errors.append(f"{scenario_id}.{derived_name}: scale must be a positive number")

    for config in configs:
        if not isinstance(config, dict):
            continue
        config_id = config.get("id") or "<unknown>"
        pack = config.get("server_pack")
        if not isinstance(pack, dict):
            errors.append(f"{config_id}: server_pack must be an object")
            continue
        has_url = isinstance(pack.get("url"), str) and bool(pack["url"].strip())
        has_source = isinstance(pack.get("source_path"), str) and bool(pack["source_path"].strip())
        if has_url == has_source:
            errors.append(f"{config_id}: server_pack requires exactly one of url or source_path")
        if has_url:
            parsed = urlparse(pack["url"])
            if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
                errors.append(f"{config_id}: server_pack.url must be an HTTPS URL without embedded credentials")
        if has_source:
            source = Path(pack["source_path"])
            if source.is_absolute() or ".." in source.parts or not source.parts:
                errors.append(f"{config_id}: server_pack.source_path must be a safe relative path")
        if not re.fullmatch(r"[0-9a-fA-F]{64}", str(pack.get("sha256", ""))):
            errors.append(f"{config_id}: server_pack.sha256 must be 64 hexadecimal characters")
        start_command = pack.get("start_command")
        if (
            not isinstance(start_command, list)
            or not start_command
            or any(not isinstance(arg, str) or not arg for arg in start_command)
        ):
            errors.append(f"{config_id}: server_pack.start_command must be a non-empty string array")
        if not isinstance(pack.get("server_root", "."), str):
            errors.append(f"{config_id}: server_pack.server_root must be a string")
        if not is_number(pack.get("startup_timeout_seconds", 300)):
            errors.append(f"{config_id}: startup_timeout_seconds must be a positive number")
        ready_regex = pack.get("ready_regex", r"Done \(")
        try:
            re.compile(ready_regex)
        except (re.error, TypeError) as exc:
            errors.append(f"{config_id}: invalid ready_regex: {exc}")
        management = pack.get("management_protocol")
        if management is not None:
            if not isinstance(management, dict):
                errors.append(f"{config_id}: server_pack.management_protocol must be an object")
            else:
                credential_file = management.get("credential_file", "mcrt-management.json")
                if not isinstance(credential_file, str) or not credential_file.strip():
                    errors.append(f"{config_id}: management_protocol.credential_file must be a non-empty string")
                else:
                    credential_path = Path(credential_file)
                    if credential_path.is_absolute() or ".." in credential_path.parts or not credential_path.parts:
                        errors.append(f"{config_id}: management_protocol.credential_file must be a safe relative path")
                expected_version = management.get("expected_minecraft_version")
                if not isinstance(expected_version, str) or not expected_version.strip():
                    errors.append(f"{config_id}: management_protocol.expected_minecraft_version must be a non-empty string")
                elif expected_version != str(data.get("minecraft_version")):
                    errors.append(f"{config_id}: management_protocol Minecraft version must match the matrix")
                expected_protocol = management.get("expected_protocol")
                if type(expected_protocol) is not int or expected_protocol < 1:
                    errors.append(f"{config_id}: management_protocol.expected_protocol must be a positive integer")
                timeout = management.get("startup_timeout_seconds", pack.get("startup_timeout_seconds", 120))
                if not is_number(timeout):
                    errors.append(f"{config_id}: management_protocol.startup_timeout_seconds must be positive")

    return errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("matrix")
    parser.add_argument(
        "--allow-template",
        action="store_true",
        help="Permit example.invalid URLs and all-zero checksums for CI schema tests.",
    )
    args = parser.parse_args()
    data = json.loads(Path(args.matrix).read_text(encoding="utf-8"))
    errors = validate(data)
    repository_root = Path.cwd().resolve()
    for config in data.get("configurations", []) if isinstance(data, dict) else []:
        if not isinstance(config, dict):
            continue
        for index, overlay in enumerate(config.get("runtime_overlays", [])):
            if not isinstance(overlay, dict) or not isinstance(overlay.get("overlay_file"), str):
                continue
            source_path = Path(overlay["overlay_file"])
            if source_path.is_absolute() or ".." in source_path.parts or not source_path.parts:
                continue
            resolved_source = (repository_root / source_path).resolve()
            if repository_root not in resolved_source.parents or not resolved_source.is_file():
                errors.append(
                    f"{config.get('id')}: runtime_overlays[{index}].overlay_file must be an existing file under the repository root"
                )
                continue
            try:
                source_settings = tomllib.loads(resolved_source.read_text(encoding="utf-8"))
            except (OSError, tomllib.TOMLDecodeError) as exc:
                errors.append(
                    f"{config.get('id')}: runtime overlay TOML is invalid: {exc}"
                )
                continue
            if source_settings != overlay.get("settings"):
                errors.append(
                    f"{config.get('id')}: runtime overlay TOML values do not match declared settings"
                )

    if not args.allow_template:
        matrix_root = Path(args.matrix).resolve().parent
        for config in data.get("configurations", []) if isinstance(data, dict) else []:
            if not isinstance(config, dict):
                continue
            pack = config.get("server_pack") or {}
            if ".invalid" in str(pack.get("url", "")) or str(pack.get("sha256", "")) == "0" * 64:
                errors.append(
                    f"{config.get('id')}: replace the template URL and zero checksum before running benchmarks"
                )
            source_path = pack.get("source_path")
            if isinstance(source_path, str) and source_path.strip():
                source = (matrix_root / source_path).resolve()
                if matrix_root not in source.parents or not source.is_dir():
                    errors.append(
                        f"{config.get('id')}: server_pack.source_path must be an existing directory under the matrix directory"
                    )
    if errors:
        raise SystemExit("\n".join(f"ERROR: {error}" for error in errors))
    print("Matrix structure and server-pack references are valid.")


if __name__ == "__main__":
    main()
