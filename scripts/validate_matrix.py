#!/usr/bin/env python3
"""Validate the declarative server benchmark matrix before allocating benchmark time."""
import argparse
import json
import re
from pathlib import Path
from urllib.parse import urlparse

def validate(data):
    errors = []
    configs, scenarios = data.get("configurations"), data.get("scenarios")
    if not isinstance(configs, list) or not configs:
        errors.append("configurations must be a non-empty array"); configs = []
    if not isinstance(scenarios, list) or not scenarios:
        errors.append("scenarios must be a non-empty array"); scenarios = []
    config_ids = [x.get("id") for x in configs if isinstance(x, dict)]
    scenario_ids = [x.get("id") for x in scenarios if isinstance(x, dict)]
    if len(config_ids) != len(set(config_ids)): errors.append("configuration IDs must be unique")
    if len(scenario_ids) != len(set(scenario_ids)): errors.append("scenario IDs must be unique")
    if data.get("baseline_config") not in config_ids: errors.append("baseline_config must name one configured configuration")
    for config in configs:
        if not isinstance(config, dict): continue
        pack = config.get("server_pack") or {}
        if not pack.get("url"): errors.append(f"{config.get('id')}: server_pack.url is required")
        if not re.fullmatch(r"[0-9a-fA-F]{64}", str(pack.get("sha256", ""))):
            errors.append(f"{config.get('id')}: server_pack.sha256 must be 64 hexadecimal characters")
        parsed = urlparse(str(pack.get("url", "")))
        if parsed.scheme != "https" or not parsed.netloc:
            errors.append(f"{config.get('id')}: server_pack.url must be an HTTPS URL")
        if not isinstance(pack.get("start_command"), list) or not pack.get("start_command"):
            errors.append(f"{config.get('id')}: server_pack.start_command must be a non-empty array")

    for scenario in scenarios:
        if not isinstance(scenario, dict): continue
        if not scenario.get("benchmark_command"): errors.append(f"{scenario.get('id')}: benchmark_command is required")
        patterns = scenario.get("metric_patterns")
        if not isinstance(patterns, dict) or not patterns:
            errors.append(f"{scenario.get('id')}: metric_patterns must be a non-empty object"); continue
        for name, pattern in patterns.items():
            try:
                compiled = re.compile(pattern)
                if "value" not in compiled.groupindex and compiled.groups < 1:
                    errors.append(f"{scenario.get('id')}.{name}: regex needs a capture group or named 'value' group")
            except re.error as exc:
                errors.append(f"{scenario.get('id')}.{name}: invalid regex: {exc}")
    return errors

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("matrix")
    parser.add_argument("--allow-template", action="store_true",
                        help="Permit example.invalid URLs and all-zero checksums for CI schema tests.")
    args = parser.parse_args()
    data = json.loads(Path(args.matrix).read_text(encoding="utf-8"))
    errors = validate(data)
    if not args.allow_template:
        for config in data.get("configurations", []):
            pack = config.get("server_pack") or {}
            if ".invalid" in str(pack.get("url", "")) or str(pack.get("sha256", "")) == "0" * 64:
                errors.append(f"{config.get('id')}: replace the template URL and zero checksum before running benchmarks")
    if errors: raise SystemExit("\n".join(f"ERROR: {x}" for x in errors))
    print("Matrix structure and server-pack references are valid.")

if __name__ == "__main__": main()
