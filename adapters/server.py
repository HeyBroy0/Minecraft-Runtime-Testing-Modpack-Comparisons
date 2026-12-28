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
    from runtime_support import (
        apply_runtime_overlay,
        collect_runtime_metadata,
        thread_cpu_deltas,
        validate_cpu_preflight,
        validate_runtime_telemetry,
        validate_runtime_metadata,
        verify_effective_worker_count,
        read_thread_cpu_snapshot,
    )
    from minecraft_management import (
        ManagementProtocolError,
        ManagementProtocolUnavailable,
        read_credentials,
        wait_for_server,
    )
else:
    from .pack_hash import sha256_directory
    from .runtime_support import (
        apply_runtime_overlay,
        collect_runtime_metadata,
        thread_cpu_deltas,
        validate_cpu_preflight,
        validate_runtime_telemetry,
        validate_runtime_metadata,
        verify_effective_worker_count,
        read_thread_cpu_snapshot,
    )
    from .minecraft_management import (
        ManagementProtocolError,
        ManagementProtocolUnavailable,
        read_credentials,
        wait_for_server,
    )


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




def collect_setup_output(lines, process, scenario):
    """Collect setup output until every required acknowledgement arrives or times out.

    setup_wait_seconds is a minimum settling interval, not the acknowledgement
    deadline. This avoids rejecting valid commands whose server responses arrive
    near the old fixed-window boundary.
    """
    minimum_wait = max(0.0, float(scenario.get("setup_wait_seconds", 5)))
    timeout_seconds = max(
        minimum_wait,
        float(scenario.get("setup_timeout_seconds", max(30.0, minimum_wait))),
    )
    if timeout_seconds <= 0:
        raise ValueError("setup_timeout_seconds must be positive.")

    checks = scenario.get("setup_output_checks", [])
    compiled_checks = [
        (
            check["metric_name"],
            re.compile(check["pattern"], re.IGNORECASE),
            int(check["expected_count"]),
            check.get("metric_value"),
        )
        for check in checks
    ]
    counts = {name: 0 for name, _, _, _ in compiled_checks}
    forbidden = [
        (pattern, re.compile(pattern, re.IGNORECASE))
        for pattern in scenario.get("setup_forbidden_patterns", [])
    ]
    captured = []
    started = time.monotonic()
    minimum_deadline = started + minimum_wait
    deadline = started + timeout_seconds

    def capture(line):
        captured.append(line)
        for name, pattern, _, _ in compiled_checks:
            if pattern.search(line):
                counts[name] += 1
        for label, pattern in forbidden:
            if pattern.search(line):
                raise RuntimeError(
                    f"Workload setup produced forbidden output matching {label!r}: "
                    f"{line.strip()}"
                )

    while True:
        now = time.monotonic()
        complete = all(counts[name] == expected for name, _, expected, _ in compiled_checks)
        exceeded = any(counts[name] > expected for name, _, expected, _ in compiled_checks)
        if now >= minimum_deadline and (complete or exceeded):
            break
        remaining = deadline - now
        if remaining <= 0:
            break
        try:
            capture(lines.get(timeout=min(0.1, remaining)))
        except queue.Empty:
            continue

    # Drain every line already delivered by the output-reader thread before
    # validating exact counts, so buffered acknowledgements cannot be missed.
    while True:
        try:
            capture(lines.get_nowait())
        except queue.Empty:
            break

    elapsed = max(0.0, time.monotonic() - started)
    errors = []
    for name, _, expected, _ in compiled_checks:
        observed = counts[name]
        if observed != expected:
            errors.append(f"{name} expected {expected}, observed {observed}")
    if errors:
        raise TimeoutError(
            "Setup acknowledgement deadline reached after "
            f"{elapsed:.2f}s: " + "; ".join(errors)
        )

    metrics = {"setup_output_lines_captured": len(captured)}
    for name, _, _, metric_value in compiled_checks:
        metrics[name] = counts[name] if metric_value is None else metric_value
    metrics["setup_output_wait_seconds"] = elapsed
    return captured, metrics


def _read_one_process_snapshot(pid, captured_at):
    proc = Path("/proc") / str(pid)
    try:
        raw_stat = (proc / "stat").read_text(encoding="utf-8")
        # The comm field is parenthesized and may itself contain spaces or ')'.
        tail = raw_stat[raw_stat.rfind(")") + 1:].strip().split()
        if len(tail) < 22:
            return None
        ticks_per_second = float(os.sysconf("SC_CLK_TCK"))
        page_size = int(os.sysconf("SC_PAGE_SIZE"))
        snapshot = {
            "pid": int(pid),
            "captured_monotonic": captured_at,
            "cpu_seconds": (int(tail[11]) + int(tail[12])) / ticks_per_second,
            "minor_page_faults": int(tail[7]),
            "major_page_faults": int(tail[9]),
            "thread_count": int(tail[17]),
            "rss_bytes": max(0, int(tail[21])) * page_size,
        }
    except (OSError, ValueError, IndexError, AttributeError):
        return None

    try:
        for line in (proc / "status").read_text(encoding="utf-8").splitlines():
            key, separator, value = line.partition(":")
            if not separator:
                continue
            if key == "voluntary_ctxt_switches":
                snapshot["voluntary_context_switches"] = int(value.strip())
            elif key == "nonvoluntary_ctxt_switches":
                snapshot["nonvoluntary_context_switches"] = int(value.strip())
    except (OSError, ValueError):
        pass

    try:
        for line in (proc / "io").read_text(encoding="utf-8").splitlines():
            key, separator, value = line.partition(":")
            if separator and key in {"read_bytes", "write_bytes"}:
                snapshot[key] = int(value.strip())
    except (OSError, ValueError):
        pass
    return snapshot


def read_process_snapshot(pid):
    """Aggregate counters for the server process and its live descendants."""
    captured_at = time.monotonic()
    pending = [int(pid)]
    seen = set()
    rows = []
    while pending:
        current_pid = pending.pop()
        if current_pid in seen:
            continue
        seen.add(current_pid)
        proc = Path("/proc") / str(current_pid)
        row = _read_one_process_snapshot(current_pid, captured_at)
        if row is None:
            continue
        rows.append(row)
        try:
            children = (
                proc / "task" / str(current_pid) / "children"
            ).read_text(encoding="ascii").split()
            pending.extend(int(child) for child in children)
        except (OSError, ValueError):
            pass

    if not rows:
        return None
    aggregate = {
        "captured_monotonic": captured_at,
        "process_count": len(rows),
    }
    for field in (
        "cpu_seconds",
        "minor_page_faults",
        "major_page_faults",
        "voluntary_context_switches",
        "nonvoluntary_context_switches",
        "read_bytes",
        "write_bytes",
        "rss_bytes",
        "thread_count",
    ):
        values = [row[field] for row in rows if isinstance(row.get(field), (int, float))]
        if values:
            aggregate[field] = sum(values)
    return aggregate


class ProcessSampler:
    """Low-frequency procfs sampler used for peak RSS/thread observations."""
    def __init__(self, pid, interval_seconds=0.20):
        self.pid = pid
        self.interval_seconds = interval_seconds
        self.samples = []
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._sample_loop, daemon=True)

    def start(self):
        self._record()
        self._thread.start()

    def _record(self):
        snapshot = read_process_snapshot(self.pid)
        if snapshot is not None:
            with self._lock:
                self.samples.append(snapshot)

    def _sample_loop(self):
        while not self._stop.wait(self.interval_seconds):
            self._record()

    def stop(self):
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout=2)
        self._record()

    def add_snapshot(self, snapshot):
        if snapshot is not None:
            with self._lock:
                self.samples.append(snapshot)

    def peak_between(self, field, start_time, end_time):
        with self._lock:
            values = [
                sample[field]
                for sample in self.samples
                if start_time <= sample["captured_monotonic"] <= end_time
                and isinstance(sample.get(field), (int, float))
            ]
        return max(values) if values else None


def add_process_interval_metrics(metrics, prefix, start_snapshot, end_snapshot):
    """Add monotonic process-counter deltas for one measured phase."""
    if not start_snapshot or not end_snapshot:
        return
    metric_fields = {
        "cpu_seconds": "cpu_seconds",
        "minor_page_faults": "minor_page_faults",
        "major_page_faults": "major_page_faults",
        "voluntary_context_switches": "voluntary_context_switches",
        "nonvoluntary_context_switches": "nonvoluntary_context_switches",
        "read_bytes": "read_bytes",
        "write_bytes": "write_bytes",
    }
    for output_name, source_name in metric_fields.items():
        before = start_snapshot.get(source_name)
        after = end_snapshot.get(source_name)
        if isinstance(before, (int, float)) and isinstance(after, (int, float)):
            metrics[f"{prefix}_{output_name}"] = max(0, after - before)



def parse_cpu_set(value):
    """Count CPUs in a Linux cpuset string such as '0-3,6,8-9'."""
    cpus = set()
    for part in str(value).strip().split(","):
        if not part:
            continue
        if "-" in part:
            start, end = part.split("-", 1)
            low, high = int(start), int(end)
            if low < 0 or high < low:
                raise ValueError(f"Invalid CPU range: {part!r}")
            cpus.update(range(low, high + 1))
        else:
            cpu = int(part)
            if cpu < 0:
                raise ValueError(f"Invalid CPU id: {part!r}")
            cpus.add(cpu)
    return len(cpus)


def parse_cpu_quota(value):
    """Return cgroup v2 CPU quota in cores, or None for an unlimited quota."""
    fields = str(value).strip().split()
    if len(fields) != 2:
        raise ValueError(f"Invalid cpu.max value: {value!r}")
    if fields[0] == "max":
        return None
    quota, period = int(fields[0]), int(fields[1])
    if quota <= 0 or period <= 0:
        raise ValueError(f"Invalid cpu.max quota/period: {value!r}")
    return quota / period


def read_cgroup_snapshot(pid):
    """Read cgroup-v2 CPU, throttling, pressure, and memory counters for a PID."""
    if not sys.platform.startswith("linux"):
        return None
    cgroup_file = Path("/proc") / str(pid) / "cgroup"
    try:
        rows = cgroup_file.read_text(encoding="utf-8").splitlines()
        unified = next(
            (row.split(":", 2)[2] for row in rows
             if row.startswith("0::") and len(row.split(":", 2)) == 3),
            None,
        )
    except OSError:
        return None
    if unified is None:
        return None

    root = Path("/sys/fs/cgroup")
    relative = unified.lstrip("/")
    candidate = root / relative
    candidates = [candidate]
    parent = candidate
    while parent != root and root in parent.parents:
        parent = parent.parent
        candidates.append(parent)
    candidates.append(root)
    cgroup_dir = next(
        (item for item in candidates if (item / "cpu.stat").is_file()),
        None,
    )
    if cgroup_dir is None:
        return None

    snapshot = {"cgroup_path_depth": len(Path(relative).parts)}
    try:
        fields = {}
        for line in (cgroup_dir / "cpu.stat").read_text(encoding="ascii").splitlines():
            key, _, value = line.partition(" ")
            if key and value:
                fields[key] = int(value.strip())
        for key in (
            "usage_usec", "user_usec", "system_usec",
            "nr_periods", "nr_throttled", "throttled_usec",
        ):
            if key in fields:
                snapshot[f"cpu_{key}"] = fields[key]
    except (OSError, ValueError):
        pass

    try:
        snapshot["cpu_quota_cores"] = parse_cpu_quota(
            (cgroup_dir / "cpu.max").read_text(encoding="ascii")
        )
    except (OSError, ValueError):
        pass
    try:
        cpus = (cgroup_dir / "cpuset.cpus.effective").read_text(encoding="ascii").strip()
        if cpus:
            snapshot["cpuset_cpu_count"] = parse_cpu_set(cpus)
    except (OSError, ValueError):
        pass

    try:
        memory_current = (cgroup_dir / "memory.current").read_text(encoding="ascii").strip()
        snapshot["memory_current_bytes"] = int(memory_current)
    except (OSError, ValueError):
        pass
    try:
        memory_max = (cgroup_dir / "memory.max").read_text(encoding="ascii").strip()
        if memory_max != "max":
            snapshot["memory_max_bytes"] = int(memory_max)
    except (OSError, ValueError):
        pass

    try:
        for line in (cgroup_dir / "memory.events").read_text(encoding="ascii").splitlines():
            key, _, value = line.partition(" ")
            if key in {"high", "max", "oom", "oom_kill"}:
                snapshot[f"memory_event_{key}"] = int(value.strip())
    except (OSError, ValueError):
        pass

    try:
        for line in (cgroup_dir / "cpu.pressure").read_text(encoding="ascii").splitlines():
            fields = dict(
                part.split("=", 1)
                for part in line.split()[1:]
                if "=" in part
            )
            label = line.split()[0]
            if label == "some":
                if "avg10" in fields:
                    snapshot["cpu_pressure_some_avg10"] = float(fields["avg10"])
                if "total" in fields:
                    snapshot["cpu_pressure_some_total_usec"] = int(fields["total"])
            elif label == "full":
                if "avg10" in fields:
                    snapshot["cpu_pressure_full_avg10"] = float(fields["avg10"])
                if "total" in fields:
                    snapshot["cpu_pressure_full_total_usec"] = int(fields["total"])
    except (OSError, ValueError, IndexError):
        pass
    return snapshot


def add_cgroup_interval_metrics(metrics, start_snapshot, end_snapshot, prefix="benchmark_cgroup"):
    """Add cgroup quota, throttling, CPU-pressure, and memory-event deltas."""
    if not start_snapshot or not end_snapshot:
        return
    static_fields = {
        "cpu_quota_cores": "cpu_quota_cores",
        "cpuset_cpu_count": "cpuset_cpu_count",
        "memory_max_bytes": "memory_max_bytes",
        "cpu_pressure_some_avg10_start": "cpu_pressure_some_avg10",
        "cpu_pressure_full_avg10_start": "cpu_pressure_full_avg10",
    }
    for output, source in static_fields.items():
        value = start_snapshot.get(source)
        if isinstance(value, (int, float)):
            metrics[f"{prefix}_{output}"] = value
    delta_fields = {
        "cpu_usage_seconds": ("cpu_usage_usec", 1_000_000),
        "cpu_user_seconds": ("cpu_user_usec", 1_000_000),
        "cpu_system_seconds": ("cpu_system_usec", 1_000_000),
        "cpu_throttled_seconds": ("cpu_throttled_usec", 1_000_000),
        "cpu_throttled_periods": ("cpu_nr_throttled", 1),
        "cpu_total_periods": ("cpu_nr_periods", 1),
        "cpu_pressure_some_seconds": ("cpu_pressure_some_total_usec", 1_000_000),
        "cpu_pressure_full_seconds": ("cpu_pressure_full_total_usec", 1_000_000),
        "memory_high_events": ("memory_event_high", 1),
        "memory_max_events": ("memory_event_max", 1),
        "memory_oom_events": ("memory_event_oom", 1),
        "memory_oom_kill_events": ("memory_event_oom_kill", 1),
    }
    for output, (source, scale) in delta_fields.items():
        before = start_snapshot.get(source)
        after = end_snapshot.get(source)
        if isinstance(before, (int, float)) and isinstance(after, (int, float)):
            metrics[f"{prefix}_{output}"] = max(0, after - before) / scale
    current_start = start_snapshot.get("memory_current_bytes")
    current_end = end_snapshot.get("memory_current_bytes")
    if isinstance(current_start, (int, float)) and isinstance(current_end, (int, float)):
        metrics[f"{prefix}_memory_current_delta_bytes"] = (
            current_end - current_start
        )


def count_persisted_region_chunks(root):
    """Count occupied chunk slots in Anvil region-file location tables."""
    root = Path(root)
    # Terrain chunk payloads live in region/; entities/ and poi/ hold separate
    # indexes for the same coordinates and must not be counted as extra chunks.
    region_files = [
        path for path in root.rglob("*.mca")
        if path.parent.name == "region"
    ] if root.exists() else []
    if not region_files:
        return None
    total = 0
    readable = 0
    for region_path in region_files:
        try:
            with region_path.open("rb") as source:
                header = source.read(4096)
            if len(header) != 4096:
                continue
            readable += 1
            total += sum(
                1
                for offset in range(0, 4096, 4)
                if int.from_bytes(header[offset:offset + 3], "big") > 0
            )
        except OSError:
            continue
    return total if readable else None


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
    if "dispatch_blocked" in scenario and type(scenario["dispatch_blocked"]) is not bool:
        raise ValueError(f"Scenario {scenario_id!r} dispatch_blocked must be boolean")
    legacy_uninstrumented = {"entity-ai", "redstone-clock", "chunk-generation"}
    if scenario.get("dispatch_blocked") is True or scenario_id in legacy_uninstrumented:
        reason = scenario.get("dispatch_block_reason") or (
            "direct workload counters and correctness barriers are not implemented"
        )
        raise RuntimeError(
            f"Benchmark scenario {scenario_id!r} is blocked from dispatch: {reason}"
        )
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

    runtime_requirements = scenario.get("runtime_requirements", {})
    if not isinstance(runtime_requirements, dict):
        raise ValueError("scenario.runtime_requirements must be an object")

    management_protocol_spec = pack.get("management_protocol")
    if management_protocol_spec is not None and not isinstance(management_protocol_spec, dict):
        raise ValueError("server_pack.management_protocol must be an object")
    if runtime_requirements.get("require_management_protocol") is True and not management_protocol_spec:
        raise RuntimeError("runtime requirements demand MSMP readiness, but server_pack.management_protocol is not configured")

    runtime_overlay_specs = config.get("runtime_overlays", [])
    if not isinstance(runtime_overlay_specs, list):
        raise ValueError("configuration.runtime_overlays must be an array")
    runtime_overlay_results = [
        apply_runtime_overlay(server_root, overlay)
        for overlay in runtime_overlay_specs
    ]
    if runtime_requirements.get("require_worker_verification") is True and not runtime_overlay_results:
        raise RuntimeError("runtime gate requires a candidate-specific worker overlay")
    runtime_telemetry_spec = scenario.get("runtime_telemetry")
    if runtime_telemetry_spec is not None:
        if not isinstance(runtime_telemetry_spec, dict):
            raise ValueError("scenario.runtime_telemetry must be an object")
        warmup_commands = runtime_telemetry_spec.get("warmup_commands")
        if (
            not isinstance(warmup_commands, list)
            or not warmup_commands
            or any(not isinstance(command, str) or not command.strip() for command in warmup_commands)
        ):
            raise ValueError("runtime telemetry requires explicit non-empty warmup_commands")
        if runtime_requirements.get("require_worker_verification") is True and not runtime_overlay_specs:
            raise RuntimeError("runtime telemetry requires a worker overlay when worker verification is enabled")
        if not runtime_requirements.get("require_worker_verification", False) and not runtime_telemetry_spec.get("concurrency_factor"):
            raise RuntimeError("workerless runtime telemetry must declare a measurable concurrency_factor")

    required_cpu_cores = runtime_requirements.get("required_cpu_cores")
    runtime_cpu_preflight = None
    if required_cpu_cores is not None:
        if hasattr(os, "sched_getaffinity"):
            affinity_count = len(os.sched_getaffinity(0))
        else:
            affinity_count = None
        cgroup_before_start = read_cgroup_snapshot(os.getpid())
        runtime_cpu_preflight = validate_cpu_preflight(
            cgroup_before_start, required_cpu_cores, affinity_count
        )
        if not runtime_cpu_preflight["valid"]:
            raise RuntimeError(
                "CPU/cgroup preflight failed closed: "
                + "; ".join(runtime_cpu_preflight["errors"])
            )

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
    child_env = os.environ.copy()
    jfr_enabled = child_env.get("MCRT_ENABLE_JFR", "false").strip().lower() in {"1", "true", "yes"}
    jfr_path = (output_dir / f"{run_id}.jfr").resolve()
    jfr_settings = child_env.get("MCRT_JFR_SETTINGS", "profile").strip().lower()
    if jfr_settings not in {"default", "profile"}:
        raise ValueError("MCRT_JFR_SETTINGS must be 'default' or 'profile'.")
    if jfr_enabled:
        jfr_option = (
            f"-XX:StartFlightRecording=filename={jfr_path},settings={jfr_settings},"
            "dumponexit=true,maxsize=256m"
        )
        child_env["JAVA_TOOL_OPTIONS"] = (
            child_env.get("JAVA_TOOL_OPTIONS", "").strip() + " " + jfr_option
        ).strip()
    process = subprocess.Popen(
        start_command, cwd=server_root, stdin=subprocess.PIPE,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
        env=child_env
    )
    reader = threading.Thread(target=output_reader, args=(process.stdout, lines, log_path), daemon=True)
    reader.start()
    sampler = ProcessSampler(process.pid)
    sampler.start()
    result = None
    benchmark_start_snapshot = None
    benchmark_end_snapshot = None
    benchmark_cgroup_start_snapshot = None
    benchmark_cgroup_end_snapshot = None
    benchmark_started_monotonic = None
    benchmark_thread_start_snapshot = None
    benchmark_thread_end_snapshot = None
    runtime_metadata = None
    management_status = None
    effective_worker_counts = []
    runtime_events = []
    runtime_telemetry_result = None
    runtime_thread_start_snapshot = None
    runtime_warmup_thread_end_snapshot = None
    runtime_warmup_process_start = None
    runtime_warmup_process_end = None
    runtime_warmup_cgroup_start = None
    runtime_warmup_cgroup_end = None
    runtime_warmup_started_monotonic = None
    runtime_warmup_finished_monotonic = None
    runtime_warmup_wall_seconds = None
    setup_end_snapshot = None
    region_chunks_before_benchmark = None
    region_chunks_after_shutdown = None
    try:
        if management_protocol_spec:
            credentials = read_credentials(
                server_root,
                management_protocol_spec.get("credential_file", "mcrt-management.json"),
            )
            management_status = wait_for_server(
                credentials,
                expected_minecraft_version=management_protocol_spec.get(
                    "expected_minecraft_version", matrix.get("minecraft_version", "26.3")
                ),
                expected_protocol=management_protocol_spec.get("expected_protocol", 777),
                timeout_seconds=float(management_protocol_spec.get("startup_timeout_seconds", timeout)),
                process=process,
            )
            startup_lines = []
        else:
            startup_lines = wait_for_pattern(
                lines, ready_pattern, timeout, process, "server readiness"
            )
        for overlay_result in runtime_overlay_results:
            effective = verify_effective_worker_count(
                overlay_result,
                startup_lines,
                lines,
                process,
                timeout_seconds=int(runtime_requirements.get("worker_verification_timeout_seconds", 30)),
            )
            effective_worker_counts.append(effective)
        if runtime_telemetry_spec is not None:
            if runtime_requirements.get("require_worker_verification") is True:
                if (len(effective_worker_counts) != len(runtime_overlay_results)
                        or len(set(effective_worker_counts)) != 1):
                    raise RuntimeError("runtime telemetry requires one unambiguous effective worker count")
            elif not runtime_telemetry_spec.get("concurrency_factor"):
                raise RuntimeError("runtime telemetry without worker pools requires a concurrency factor")

        runtime_metadata = collect_runtime_metadata(
            server_root, process.pid, start_command, runtime_overlay_results
        )
        runtime_metadata["server"].update({
            "minecraft_version": matrix.get("minecraft_version"),
            "loader": matrix.get("loader"),
            "expected_java_major": runtime_requirements.get(
                "expected_java_major", matrix.get("java_version")
            ),
            "server_pack_sha256": pack.get("sha256"),
        })
        if (
            runtime_telemetry_spec is not None
            or runtime_requirements.get("require_runtime_metadata") is True
        ):
            metadata_check = validate_runtime_metadata(
                runtime_metadata,
                expected_java_major=runtime_requirements.get(
                    "expected_java_major", matrix.get("java_version")
                ),
                expected_minecraft_version=runtime_requirements.get(
                    "expected_minecraft_version"
                ),
                expected_server_pack_sha256=pack.get("sha256"),
            )
            runtime_metadata["validation"] = metadata_check
            if not metadata_check["valid"]:
                raise RuntimeError(
                    "required runtime metadata rejected: "
                    + "; ".join(metadata_check["errors"])
                )
        startup_seconds = time.monotonic() - started
        setup_started = time.monotonic()
        setup_start_snapshot = read_process_snapshot(process.pid)
        for command in scenario.get("setup_commands", []):
            process.stdin.write(command + "\n")
            process.stdin.flush()

        setup_output_lines, setup_metrics = collect_setup_output(
            lines, process, scenario
        )

        setup_end_snapshot = read_process_snapshot(process.pid)
        workload_setup_seconds = time.monotonic() - setup_started

        if runtime_telemetry_spec is not None:
            runtime_thread_start_snapshot = read_thread_cpu_snapshot(process.pid)
            runtime_warmup_process_start = read_process_snapshot(process.pid)
            runtime_warmup_cgroup_start = read_cgroup_snapshot(process.pid)
            runtime_warmup_started_monotonic = time.monotonic()
            warmup_commands = runtime_telemetry_spec.get("warmup_commands")
            workload_commands = runtime_telemetry_spec.get("warmup_workload_commands")
            if (
                not isinstance(warmup_commands, list) or not warmup_commands
                or any(not isinstance(command, str) or not command.strip() for command in warmup_commands)
            ):
                raise ValueError("runtime telemetry requires non-empty warmup_commands")
            if (
                not isinstance(workload_commands, list) or not workload_commands
                or any(not isinstance(command, str) or not command.strip() for command in workload_commands)
            ):
                raise ValueError(
                    "runtime telemetry requires warmup_workload_commands so representative work runs during all 300 warm-up seconds"
                )
            for command in warmup_commands:
                process.stdin.write(command + "\n")
                process.stdin.flush()
            for command in workload_commands:
                process.stdin.write(command + "\n")
                process.stdin.flush()

            expected_windows = 10
            warmup_timeout = float(
                runtime_telemetry_spec.get("warmup_collection_timeout_seconds", 360)
            )
            if warmup_timeout < 300:
                raise ValueError("warmup_collection_timeout_seconds must be at least 300")
            warmup_deadline = time.monotonic() + warmup_timeout
            while sum(
                1 for event in runtime_events
                if event.get("event_type") == "warmup_window"
            ) < expected_windows and time.monotonic() < warmup_deadline:
                if process.poll() is not None:
                    raise RuntimeError(
                        f"server exited during warm-up telemetry (exit {process.returncode})"
                    )
                try:
                    line = lines.get(timeout=min(0.5, max(0.01, warmup_deadline - time.monotonic())))
                except queue.Empty:
                    continue
                if line.startswith("MCRT_TELEMETRY_V1 "):
                    try:
                        event = json.loads(line[len("MCRT_TELEMETRY_V1 "):])
                    except json.JSONDecodeError as exc:
                        raise RuntimeError(f"invalid structured warm-up telemetry JSON: {exc}") from exc
                    if not isinstance(event, dict) or event.get("event_type") != "warmup_window":
                        raise RuntimeError(
                            "only warmup_window events are accepted before post-warm-up measurement"
                        )
                    runtime_events.append(event)
            if sum(
                1 for event in runtime_events
                if event.get("event_type") == "warmup_window"
            ) != expected_windows:
                raise TimeoutError("did not receive all ten 30-second warm-up telemetry windows")
            runtime_warmup_finished_monotonic = time.monotonic()
            runtime_warmup_thread_end_snapshot = read_thread_cpu_snapshot(process.pid)
            runtime_warmup_process_end = read_process_snapshot(process.pid)
            runtime_warmup_cgroup_end = read_cgroup_snapshot(process.pid)
            runtime_warmup_wall_seconds = (
                runtime_warmup_finished_monotonic - runtime_warmup_started_monotonic
            )
            if runtime_warmup_wall_seconds < 298:
                raise RuntimeError(
                    f"warm-up telemetry completed too early ({runtime_warmup_wall_seconds:.2f}s)"
                )
            if effective_worker_counts and len(effective_worker_counts) != 1:
                raise RuntimeError("runtime telemetry accepts exactly one verified worker pool per candidate")
            if not effective_worker_counts and not runtime_telemetry_spec.get("concurrency_factor"):
                raise RuntimeError(
                    "runtime telemetry requires one verified worker pool or an explicit non-worker concurrency_factor"
                )
            runtime_config_event = {
                "schema_version": 1,
                "event_type": "runtime_config",
            }
            if effective_worker_counts:
                runtime_config_event["effective_worker_count"] = effective_worker_counts[0]
            else:
                runtime_config_event["concurrency_factor"] = runtime_telemetry_spec["concurrency_factor"]
                concurrency_level = runtime_telemetry_spec.get("concurrency_level")
                if concurrency_level is not None:
                    runtime_config_event["concurrency_level"] = concurrency_level
            runtime_events.append(runtime_config_event)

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

        region_chunks_before_benchmark = count_persisted_region_chunks(server_root)
        benchmark_start_snapshot = read_process_snapshot(process.pid)
        benchmark_cgroup_start_snapshot = read_cgroup_snapshot(process.pid)
        benchmark_thread_start_snapshot = (
            read_thread_cpu_snapshot(process.pid)
            if runtime_requirements.get("require_per_thread_cpu") is True
            else None
        )
        benchmark_started_monotonic = time.monotonic()
        benchmark_started = benchmark_started_monotonic
        if runtime_telemetry_spec is not None:
            # The in-server telemetry clock must begin the post-warm-up interval
            # before the measured workload is triggered.
            process.stdin.write(runtime_telemetry_spec.get("post_warmup_command", "/mcrt post") + "\n")
            process.stdin.flush()
        for command in benchmark_commands:
            process.stdin.write(command + "\n")
            process.stdin.flush()

        patterns = scenario.get("metric_patterns", {})
        if not patterns:
            raise ValueError("Scenario requires metric_patterns with at least one metric.")
        metrics = dict(setup_metrics)
        pending = dict(patterns)
        compiled = {name: re.compile(pattern, re.IGNORECASE) for name, pattern in pending.items()}
        deadline = time.monotonic() + int(scenario.get("measurement_timeout_seconds", 1800))
        required_runtime_events = (
            {"post_warmup", "workload_completion"}
            if runtime_telemetry_spec is not None else set()
        )
        while (
            (pending or not required_runtime_events.issubset({
                event.get("event_type") for event in runtime_events
            }))
            and time.monotonic() < deadline
        ):
            if process.poll() is not None:
                raise RuntimeError(f"Server exited during benchmark (exit {process.returncode}).")
            try:
                line = lines.get(timeout=0.5)
            except queue.Empty:
                continue
            if runtime_telemetry_spec is not None and line.startswith("MCRT_TELEMETRY_V1 "):
                try:
                    event = json.loads(line[len("MCRT_TELEMETRY_V1 "):])
                except json.JSONDecodeError as exc:
                    raise RuntimeError(f"invalid structured benchmark telemetry JSON: {exc}") from exc
                if not isinstance(event, dict) or event.get("event_type") not in {
                    "post_warmup", "workload_completion"
                }:
                    raise RuntimeError("unexpected structured telemetry event during post-warm-up measurement")
                runtime_events.append(event)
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
        if runtime_telemetry_spec is not None and not required_runtime_events.issubset({
            event.get("event_type") for event in runtime_events
        }):
            raise TimeoutError("post-warm-up or workload-completion telemetry event is missing")
        benchmark_end_snapshot = read_process_snapshot(process.pid)
        benchmark_cgroup_end_snapshot = read_cgroup_snapshot(process.pid)
        benchmark_thread_end_snapshot = (
            read_thread_cpu_snapshot(process.pid)
            if runtime_requirements.get("require_per_thread_cpu") is True
            else None
        )
        benchmark_finished_monotonic = time.monotonic()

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

        benchmark_wall_seconds = max(0.0, benchmark_finished_monotonic - benchmark_started_monotonic)
        if runtime_telemetry_spec is not None:
            if benchmark_wall_seconds < 118:
                raise RuntimeError(
                    f"post-warm-up measurement completed too early ({benchmark_wall_seconds:.2f}s)"
                )
            runtime_telemetry_result = validate_runtime_telemetry(
                runtime_events, runtime_telemetry_spec, effective_worker_counts
            )
            if not runtime_telemetry_result["valid"]:
                raise RuntimeError(
                    "runtime telemetry rejected: "
                    + "; ".join(runtime_telemetry_result["errors"])
                )
            metrics.update(runtime_telemetry_result["metrics"])
            metrics["warmup_host_wall_seconds"] = round(runtime_warmup_wall_seconds, 6)
            metrics["post_warmup_host_wall_seconds"] = round(benchmark_wall_seconds, 6)
            metrics["runtime_timing_basis"] = "real_wall_clock_monotonic; Minecraft server ticks reported separately"
            for counter_name, counter_value in runtime_telemetry_result["workload_completion"]["counters"].items():
                metrics[f"direct_work_{counter_name}"] = counter_value

        if runtime_requirements.get("require_per_thread_cpu") is True:
            worker_prefixes = {
                item.get("mod_id", "candidate"): item.get("worker_thread_prefix")
                for item in runtime_overlay_results
                if item.get("worker_thread_prefix")
            }
            warmup_thread_result = thread_cpu_deltas(
                runtime_thread_start_snapshot,
                runtime_warmup_thread_end_snapshot,
                worker_prefixes,
            )
            thread_result = thread_cpu_deltas(
                benchmark_thread_start_snapshot,
                benchmark_thread_end_snapshot,
                worker_prefixes,
            )
            if not warmup_thread_result["supported"] or not thread_result["supported"]:
                raise RuntimeError("required per-thread CPU attribution is unsupported")
            metrics["warmup_thread_cpu_seconds_by_pool"] = warmup_thread_result["cpu_seconds_by_pool"]
            metrics["warmup_thread_cpu_thread_count"] = warmup_thread_result["matched_thread_count"]
            metrics["post_warmup_thread_cpu_seconds_by_pool"] = thread_result["cpu_seconds_by_pool"]
            metrics["post_warmup_thread_cpu_thread_count"] = thread_result["matched_thread_count"]
            required_pools = runtime_requirements.get("required_thread_pools", [])
            missing_pools = [
                pool for pool in required_pools
                if thread_result["cpu_seconds_by_pool"].get(pool, 0) <= 0
            ]
            if missing_pools:
                raise RuntimeError(
                    "required per-thread CPU attribution missing worker pool(s): "
                    + ", ".join(missing_pools)
                )
            metrics["benchmark_thread_cpu_attribution_supported"] = 1
            metrics["benchmark_thread_cpu_seconds_by_pool"] = thread_result["cpu_seconds_by_pool"]
            metrics["benchmark_thread_cpu_thread_count"] = thread_result["matched_thread_count"]
            metrics["benchmark_thread_cpu_deltas"] = thread_result["threads"]

        if runtime_warmup_process_start and runtime_warmup_process_end:
            add_process_interval_metrics(
                metrics, "warmup_process",
                runtime_warmup_process_start, runtime_warmup_process_end
            )
        if runtime_warmup_cgroup_start and runtime_warmup_cgroup_end:
            add_cgroup_interval_metrics(
                metrics, runtime_warmup_cgroup_start, runtime_warmup_cgroup_end,
                prefix="warmup_cgroup",
            )
        if runtime_warmup_wall_seconds is not None:
            metrics["warmup_collection_wall_seconds"] = runtime_warmup_wall_seconds
        metrics["server_startup_seconds"] = startup_seconds
        metrics["workload_setup_seconds"] = workload_setup_seconds
        add_process_interval_metrics(
            metrics, "setup_process", setup_start_snapshot, setup_end_snapshot
        )
        metrics["benchmark_measurement_seconds"] = benchmark_wall_seconds
        metrics["benchmark_wall_seconds"] = benchmark_wall_seconds
        metrics["benchmark_commands_count"] = len(benchmark_commands)

        parameters = scenario.get("parameters", {})
        synthetic_ticks = parameters.get("synthetic_ticks")
        if isinstance(synthetic_ticks, (int, float)) and not isinstance(synthetic_ticks, bool) and synthetic_ticks > 0:
            synthetic_ticks = int(synthetic_ticks)
            if "ticks_per_second" not in metrics:
                raise RuntimeError("Synthetic sprint completion was not confirmed by the expected TPS output.")
            metrics["synthetic_ticks_requested"] = synthetic_ticks
            # Minecraft emits the sprint-completion record only after the requested sprint returns.
            # This is command-level completion evidence, not an independent per-tick counter.
            metrics["synthetic_ticks_completed"] = synthetic_ticks
            metrics["sprint_completion_observed"] = 1
            if benchmark_wall_seconds > 0:
                metrics["synthetic_ticks_per_wall_second"] = synthetic_ticks / benchmark_wall_seconds
            add_process_interval_metrics(
                metrics, "benchmark_process", benchmark_start_snapshot, benchmark_end_snapshot
            )
            add_cgroup_interval_metrics(
                metrics, benchmark_cgroup_start_snapshot, benchmark_cgroup_end_snapshot
            )
            benchmark_cpu = metrics.get("benchmark_process_cpu_seconds")
            if isinstance(benchmark_cpu, (int, float)) and benchmark_cpu > 0:
                metrics["synthetic_ticks_per_cpu_second"] = synthetic_ticks / benchmark_cpu
            if isinstance(benchmark_cpu, (int, float)) and benchmark_wall_seconds > 0:
                metrics["benchmark_cpu_cores_used"] = benchmark_cpu / benchmark_wall_seconds
                metrics["benchmark_cpu_utilization_percent"] = (
                    100.0 * benchmark_cpu / benchmark_wall_seconds
                )
            if parameters.get("villager_count"):
                metrics["nominal_entity_ticks"] = (
                    synthetic_ticks * int(parameters["villager_count"])
                )
            if parameters.get("observer_count"):
                metrics["nominal_observer_block_ticks"] = (
                    synthetic_ticks * int(parameters["observer_count"])
                )
            if parameters.get("chunks_requested"):
                metrics["chunks_requested"] = int(parameters["chunks_requested"])

        work_checks = []
        if isinstance(synthetic_ticks, int) and synthetic_ticks > 0:
            work_checks.append({
                "metric": "synthetic_ticks_completed",
                "parameter": "synthetic_ticks",
                "expected": synthetic_ticks,
                "actual": metrics.get("synthetic_ticks_completed"),
                "passed": metrics.get("synthetic_ticks_completed") == synthetic_ticks,
            })
        for metric_name, parameter_name in scenario.get("work_metric_expectations", {}).items():
            expected = parameters.get(parameter_name)
            actual = metrics.get(metric_name)
            passed = (
                isinstance(expected, (int, float))
                and not isinstance(expected, bool)
                and isinstance(actual, (int, float))
                and not isinstance(actual, bool)
                and int(actual) == int(expected)
            )
            work_checks.append({
                "metric": metric_name,
                "parameter": parameter_name,
                "expected": expected,
                "actual": actual,
                "passed": passed,
            })
            if not passed:
                raise RuntimeError(
                    f"Work-equivalence check {metric_name} expected {expected!r} "
                    f"from parameter {parameter_name}, observed {actual!r}."
                )
        if runtime_telemetry_result is not None:
            for name, value in runtime_telemetry_result["workload_completion"]["counters"].items():
                work_checks.append({
                    "metric": name,
                    "parameter": None,
                    "expected": None,
                    "actual": value,
                    "passed": isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0,
                    "evidence": "structured workload_completion event",
                })
            for name, passed in runtime_telemetry_result["workload_completion"]["correctness_checks"].items():
                work_checks.append({
                    "metric": name,
                    "parameter": None,
                    "expected": True,
                    "actual": passed,
                    "passed": passed is True,
                    "evidence": "structured correctness barrier",
                })
        metrics["work_checks_passed"] = sum(1 for item in work_checks if item["passed"])
        metrics["work_checks_total"] = len(work_checks)
        metrics["jfr_recording_enabled"] = int(jfr_enabled)
        result = {
            "run_id": run_id,
            "config_id": config_id,
            "scenario_id": scenario_id,
            "metrics": metrics,
            "work_checks": work_checks,
            "warmup": runtime_telemetry_result["warmup"] if runtime_telemetry_result else None,
            "workload_completion": runtime_telemetry_result["workload_completion"] if runtime_telemetry_result else None,
            "runtime_events": runtime_events if runtime_telemetry_spec is not None else None,
            "runtime_metadata": runtime_metadata,
            "management_protocol": management_status,
            "runtime_cpu_preflight": runtime_cpu_preflight,
            "runtime_overlays": runtime_overlay_results,
            "workload_parameters": scenario.get("parameters", {}),
            "benchmark_commands": benchmark_commands,
            "elapsed_seconds": round(time.monotonic() - started, 6),
            "server_pack_sha256": pack["sha256"],
            "server_log": str(log_path),
            "jfr_recording_enabled": jfr_enabled,
            "jfr_settings": jfr_settings if jfr_enabled else None,
            "jfr_file": str(jfr_path) if jfr_enabled else None,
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
        sampler.stop()
        if region_chunks_before_benchmark is not None:
            region_chunks_after_shutdown = count_persisted_region_chunks(server_root)
        if benchmark_start_snapshot is not None:
            sampler.add_snapshot(benchmark_start_snapshot)
        if benchmark_end_snapshot is not None:
            sampler.add_snapshot(benchmark_end_snapshot)
        for stream in (process.stdin, process.stdout):
            if stream is not None:
                try:
                    stream.close()
                except (BrokenPipeError, OSError, ValueError):
                    # A fast-exiting child may close the pipe before adapter teardown.
                    # Do not let cleanup obscure the original benchmark error.
                    pass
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
            if (
                region_chunks_before_benchmark is not None
                and region_chunks_after_shutdown is not None
            ):
                persisted_delta = max(
                    0, region_chunks_after_shutdown - region_chunks_before_benchmark
                )
                result["metrics"]["persisted_region_chunks_before_benchmark"] = (
                    region_chunks_before_benchmark
                )
                result["metrics"]["persisted_region_chunks_after_shutdown"] = (
                    region_chunks_after_shutdown
                )
                result["metrics"]["newly_persisted_region_chunks"] = persisted_delta
                if result["metrics"].get("benchmark_wall_seconds", 0) > 0:
                    result["metrics"]["newly_persisted_chunks_per_wall_second"] = (
                        persisted_delta / result["metrics"]["benchmark_wall_seconds"]
                    )
                benchmark_cpu = result["metrics"].get("benchmark_process_cpu_seconds")
                if isinstance(benchmark_cpu, (int, float)) and benchmark_cpu > 0:
                    result["metrics"]["newly_persisted_chunks_per_cpu_second"] = (
                        persisted_delta / benchmark_cpu
                    )
            if benchmark_started_monotonic is not None and benchmark_end_snapshot is not None:
                peak_rss = sampler.peak_between(
                    "rss_bytes", benchmark_started_monotonic,
                    benchmark_end_snapshot.get("captured_monotonic", benchmark_started_monotonic)
                )
                peak_threads = sampler.peak_between(
                    "thread_count", benchmark_started_monotonic,
                    benchmark_end_snapshot.get("captured_monotonic", benchmark_started_monotonic)
                )
                if peak_rss is not None:
                    result["metrics"]["benchmark_peak_rss_bytes"] = peak_rss
                if peak_threads is not None:
                    result["metrics"]["benchmark_peak_thread_count"] = peak_threads
                start_rss = benchmark_start_snapshot.get("rss_bytes") if benchmark_start_snapshot else None
                end_rss = benchmark_end_snapshot.get("rss_bytes")
                if start_rss is not None:
                    result["metrics"]["benchmark_start_rss_bytes"] = start_rss
                if end_rss is not None:
                    result["metrics"]["benchmark_end_rss_bytes"] = end_rss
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
