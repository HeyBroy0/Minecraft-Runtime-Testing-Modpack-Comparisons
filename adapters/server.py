#!/usr/bin/env python3
"""Run one isolated dedicated-server benchmark using a checksum-pinned server-pack archive.

The archive must contain the complete server distribution and a clean, pre-generated
world snapshot. Scenario commands and metric regexes are declared in the matrix.
"""
import hashlib
import json
import os
import queue
import re
import resource
import shutil
import subprocess
import sys
import tarfile
import threading
import time
import urllib.request
import zipfile
from pathlib import Path

if __package__ in (None, ""):
    # Direct execution (python adapters/server.py) puts this directory on sys.path.
    from pack_hash import sha256_directory
else:
    from .pack_hash import sha256_directory


def safe_extract(archive, destination):
    destination = destination.resolve()
    def safe_target(name):
        target = (destination / name).resolve()
        if target != destination and destination not in target.parents:
            raise ValueError(f"Archive contains unsafe path: {name}")
        return target

    destination.mkdir(parents=True, exist_ok=True)
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as zf:
            for item in zf.infolist():
                safe_target(item.filename)
            zf.extractall(destination)
    elif tarfile.is_tarfile(archive):
        with tarfile.open(archive, "r:*") as tf:
            for item in tf.getmembers():
                safe_target(item.name)
                if item.issym() or item.islnk():
                    raise ValueError("Server-pack archives may not contain links.")
            tf.extractall(destination, filter="data")
    else:
        raise ValueError("Server pack must be a ZIP or tar archive.")


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def obtain_pack(pack, cache_root, matrix_path):
    """Resolve and verify a runner-local directory or HTTPS archive."""
    url, source_path = pack.get("url"), pack.get("source_path")
    expected = pack.get("sha256")
    if bool(url) == bool(source_path):
        raise ValueError("Each server pack requires exactly one of server_pack.url or server_pack.source_path.")
    if not expected or not re.fullmatch(r"[0-9a-fA-F]{64}", str(expected)):
        raise ValueError("Each configuration requires a 64-character server_pack.sha256.")

    if source_path:
        relative = Path(source_path)
        if relative.is_absolute() or ".." in relative.parts or not relative.parts:
            raise ValueError("server_pack.source_path must be a safe path relative to the matrix file.")
        matrix_root = Path(matrix_path).resolve().parent
        candidate = matrix_root
        for part in relative.parts:
            candidate = candidate / part
            if candidate.is_symlink():
                raise ValueError("server_pack.source_path may not traverse symlinks.")
        source = candidate.resolve()
        if source == matrix_root or matrix_root not in source.parents or not source.is_dir():
            raise ValueError("server_pack.source_path must resolve to a directory beneath the matrix file.")
        actual = sha256_directory(source)
        if actual.lower() != expected.lower():
            raise ValueError(f"Server-pack directory hash mismatch: expected {expected}, got {actual}")
        return source, "directory"

    if not isinstance(url, str) or not url.strip():
        raise ValueError("server_pack.url must be a non-empty HTTPS URL.")
    cache_root.mkdir(parents=True, exist_ok=True)
    archive = cache_root / f"{expected.lower()}.archive"
    if not archive.exists():
        temporary = archive.with_suffix(".download")
        request = urllib.request.Request(url, headers={"User-Agent": "MCRT-benchmark-harness/1"})
        with urllib.request.urlopen(request, timeout=90) as response, temporary.open("wb") as out:
            shutil.copyfileobj(response, out)
        actual = sha256_file(temporary)
        if actual.lower() != expected.lower():
            temporary.unlink(missing_ok=True)
            raise ValueError(f"Server-pack checksum mismatch: expected {expected}, got {actual}")
        temporary.replace(archive)
    actual = sha256_file(archive)
    if actual.lower() != expected.lower():
        archive.unlink(missing_ok=True)
        raise ValueError("Cached server pack failed SHA-256 verification.")
    return archive, "archive"


def wait_for_pattern(lines, pattern, timeout, process, label):
    compiled = re.compile(pattern, re.IGNORECASE)
    deadline = time.monotonic() + timeout
    collected = []
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Server exited while waiting for {label} (exit {process.returncode}).")
        try:
            line = lines.get(timeout=min(0.5, max(0.01, deadline - time.monotonic())))
        except queue.Empty:
            continue
        collected.append(line)
        if compiled.search(line):
            return collected
    raise TimeoutError(f"Timed out waiting for {label}: {pattern}")


def output_reader(stream, lines, log_path):
    with log_path.open("a", encoding="utf-8", errors="replace") as log:
        for line in iter(stream.readline, ""):
            log.write(line)
            log.flush()
            lines.put(line.rstrip("\r\n"))


def main():
    run_id = os.environ["MCRT_RUN_ID"]
    config_id = os.environ["MCRT_CONFIG_ID"]
    scenario_id = os.environ["MCRT_SCENARIO_ID"]
    matrix_path = Path(os.environ.get("MCRT_MATRIX", "configs/benchmark-matrix.json"))
    output_dir = Path(os.environ["MCRT_OUTPUT_DIR"])
    matrix = json.loads(matrix_path.read_text(encoding="utf-8"))
    config = next((x for x in matrix["configurations"] if x["id"] == config_id), None)
    scenario = next((x for x in matrix["scenarios"] if x["id"] == scenario_id), None)
    if config is None or scenario is None:
        raise ValueError(f"Unknown config/scenario: {config_id}/{scenario_id}")
    pack = config.get("server_pack") or {}
    cache = Path(".cache/server-packs")
    pack_source, pack_kind = obtain_pack(pack, cache, matrix_path)

    # Copy/extract afresh for every run so world mutations cannot leak between repetitions.
    work = Path(".work") / run_id
    if work.exists():
        shutil.rmtree(work)
    if pack_kind == "directory":
        shutil.copytree(pack_source, work, copy_function=shutil.copy2)
    else:
        safe_extract(pack_source, work)
    server_root = (work / pack.get("server_root", ".")).resolve()
    if server_root != work.resolve() and work.resolve() not in server_root.parents:
        raise ValueError("server_root must remain inside the extracted archive.")
    start_command = pack.get("start_command")
    if not isinstance(start_command, list) or not start_command:
        raise ValueError("server_pack.start_command must be a non-empty argument array.")
    ready_pattern = pack.get("ready_regex", r"Done \(")
    timeout = int(pack.get("startup_timeout_seconds", 300))
    log_path = output_dir / f"{run_id}.server.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    lines = queue.Queue()
    started = time.monotonic()
    child_usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    process = subprocess.Popen(
        start_command, cwd=server_root, stdin=subprocess.PIPE,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1
    )
    reader = threading.Thread(target=output_reader, args=(process.stdout, lines, log_path), daemon=True)
    reader.start()
    result = None
    try:
        wait_for_pattern(lines, ready_pattern, timeout, process, "server readiness")
        startup_seconds = time.monotonic() - started
        setup_started = time.monotonic()
        for command in scenario.get("setup_commands", []):
            process.stdin.write(command + "\n")
            process.stdin.flush()
        setup_wait = float(scenario.get("setup_wait_seconds", 5))
        if setup_wait:
            time.sleep(setup_wait)
        workload_setup_seconds = time.monotonic() - setup_started

        benchmark_commands = scenario.get("benchmark_commands")
        if benchmark_commands is None:
            benchmark_command = scenario.get("benchmark_command")
            benchmark_commands = [benchmark_command] if benchmark_command else []
        if (
            not isinstance(benchmark_commands, list)
            or not benchmark_commands
            or any(not isinstance(command, str) or not command.strip() for command in benchmark_commands)
        ):
            raise ValueError("Scenario requires a non-empty benchmark_command or benchmark_commands array.")

        benchmark_started = time.monotonic()
        for command in benchmark_commands:
            process.stdin.write(command + "\n")
            process.stdin.flush()

        patterns = scenario.get("metric_patterns", {})
        if not patterns:
            raise ValueError("Scenario requires metric_patterns with at least one metric.")
        metrics = {}
        pending = dict(patterns)
        compiled = {name: re.compile(pattern, re.IGNORECASE) for name, pattern in pending.items()}
        deadline = time.monotonic() + int(scenario.get("measurement_timeout_seconds", 1800))
        while pending and time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"Server exited during benchmark (exit {process.returncode}).")
            try:
                line = lines.get(timeout=0.5)
            except queue.Empty:
                continue
            for name, pattern in list(compiled.items()):
                match = pattern.search(line)
                if match:
                    raw = match.groupdict().get("value") if match.groupdict() else match.group(1)
                    metrics[name] = float(raw)
                    pending.pop(name, None)
                    compiled.pop(name, None)
        if pending:
            raise TimeoutError(f"Missing metric output(s): {', '.join(pending)}")

        # Derive MSPT from the unrounded integer TPS field instead of the
        # two-decimal MSPT display text in the server log.
        for metric_name, definition in scenario.get("derived_metrics", {}).items():
            if definition.get("operation") != "reciprocal_scale":
                raise ValueError(f"Unsupported derived metric operation for {metric_name}.")
            source_metric = definition.get("source_metric")
            source_value = metrics.get(source_metric)
            scale = definition.get("scale", 1.0)
            if source_value is None or source_value <= 0:
                raise ValueError(
                    f"Cannot derive {metric_name}: source metric {source_metric} "
                    "is missing or non-positive."
                )
            metrics[metric_name] = float(scale) / float(source_value)

        metrics["server_startup_seconds"] = startup_seconds
        metrics["workload_setup_seconds"] = workload_setup_seconds
        metrics["benchmark_measurement_seconds"] = time.monotonic() - benchmark_started
        metrics["benchmark_commands_count"] = len(benchmark_commands)
        result = {
            "run_id": run_id,
            "config_id": config_id,
            "scenario_id": scenario_id,
            "metrics": metrics,
            "workload_parameters": scenario.get("parameters", {}),
            "benchmark_commands": benchmark_commands,
            "elapsed_seconds": round(time.monotonic() - started, 6),
            "server_pack_sha256": pack["sha256"],
            "server_log": str(log_path),
            "valid": True
        }
    finally:
        if process.poll() is None:
            try:
                process.stdin.write("stop\n")
                process.stdin.flush()
                process.wait(timeout=30)
            except (BrokenPipeError, subprocess.TimeoutExpired):
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
        reader.join(timeout=3)
        for stream in (process.stdin, process.stdout):
            if stream is not None:
                stream.close()
        shutil.rmtree(work, ignore_errors=True)

        # Each adapter invocation starts one Minecraft child process, so
        # RUSAGE_CHILDREN describes this run. Ubuntu reports peak RSS in KiB.
        if result is not None:
            child_usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
            result["metrics"]["server_process_cpu_seconds"] = (
                child_usage_after.ru_utime - child_usage_before.ru_utime
                + child_usage_after.ru_stime - child_usage_before.ru_stime
            )
            rss_multiplier = 1024 if sys.platform.startswith("linux") else 1
            result["metrics"]["server_process_peak_rss_bytes"] = int(
                child_usage_after.ru_maxrss * rss_multiplier
            )
            result["server_exit_code"] = process.returncode
            (output_dir / f"{run_id}.json").write_text(
                json.dumps(result, indent=2) + "\n", encoding="utf-8"
            )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"server adapter error: {exc}", file=sys.stderr)
        raise
