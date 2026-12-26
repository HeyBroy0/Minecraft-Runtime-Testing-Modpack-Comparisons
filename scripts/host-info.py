#!/usr/bin/env python3
"""Capture a portable host fingerprint for benchmark provenance."""
import json
import os
import platform
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path


def command_output(args):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=10, check=False).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return None


def linux_cpu_model():
    try:
        for line in Path("/proc/cpuinfo").read_text(errors="replace").splitlines():
            if line.lower().startswith(("model name", "hardware")):
                return line.split(":", 1)[-1].strip()
    except OSError:
        pass
    return platform.processor() or None


def memory_bytes():
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                return int(line.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        pass
    return None


def main():
    java = shutil.which("java")
    data = {
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "os": platform.platform(),
        "kernel": platform.release(),
        "architecture": platform.machine(),
        "cpu_model": linux_cpu_model(),
        "logical_cpu_count": os.cpu_count(),
        "memory_total_bytes": memory_bytes(),
        "python_version": platform.python_version(),
        "java_path": java,
        "java_version": command_output([java, "-version"]) if java else None,
        "github_actions": os.getenv("GITHUB_ACTIONS") == "true",
        "runner_os": os.getenv("RUNNER_OS"),
        "runner_arch": os.getenv("RUNNER_ARCH"),
        "runner_name": os.getenv("RUNNER_NAME"),
        "github_run_id": os.getenv("GITHUB_RUN_ID"),
        "github_run_attempt": os.getenv("GITHUB_RUN_ATTEMPT"),
        "github_sha": os.getenv("GITHUB_SHA"),
    }
    # java -version writes to stderr; capture it separately.
    if java:
        try:
            p = subprocess.run([java, "-version"], capture_output=True, text=True, timeout=10)
            data["java_version"] = (p.stderr or p.stdout).strip().splitlines()[:3]
        except (OSError, subprocess.TimeoutExpired):
            pass
    print(json.dumps(data, indent=2))


if __name__ == "__main__":
    main()
