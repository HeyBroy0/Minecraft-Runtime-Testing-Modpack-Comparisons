#!/usr/bin/env python3
"""Collect same-window Minecraft server CPU, RSS and Carpet MSPT samples on Linux."""
from __future__ import annotations

import json
import math
import os
import re
import threading
import time
from pathlib import Path

TICK_SAMPLE = re.compile(
    r"MCRT_TICK_V1\|(?P<epoch_ms>\d+)\|(?P<tick>\d+)\|(?P<mspt>(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)"
)
MINIMUM_TICK_SAMPLES = 100


def require_recent_tick_telemetry(server_log, *, max_age_ms=30_000, now_epoch_ms=None):
    """Fail fast unless the active server log contains a recent Carpet tick sample."""
    path = Path(server_log)
    if not path.is_file():
        raise FileNotFoundError(f"Minecraft server log does not exist: {path}")
    with path.open("rb") as stream:
        stream.seek(0, os.SEEK_END)
        size = stream.tell()
        stream.seek(max(0, size - 262144))
        tail = stream.read().decode("utf-8", errors="replace")
    samples = parse_tick_samples(tail.splitlines(), 1, 9_999_999_999_999)
    if not samples:
        raise RuntimeError("no MCRT_TICK_V1 samples found in the active Minecraft server log")
    latest_epoch = max(row[0] for row in samples)
    now_epoch_ms = int(time.time() * 1000) if now_epoch_ms is None else int(now_epoch_ms)
    age = now_epoch_ms - latest_epoch
    if age < -5000 or age > max_age_ms:
        raise RuntimeError(
            f"latest Carpet tick telemetry sample is {age} ms old; "
            f"expected a sample no more than {max_age_ms} ms old"
        )
    return latest_epoch


def parse_tick_samples(lines, start_epoch_ms, end_epoch_ms):
    """Extract finite positive tick durations from Carpet's timestamped log rows."""
    samples_by_tick = {}
    for line in lines:
        match = TICK_SAMPLE.search(line)
        if not match:
            continue
        epoch_ms = int(match.group("epoch_ms"))
        mspt = float(match.group("mspt"))
        if not math.isfinite(mspt) or mspt <= 0:
            continue
        # unix_time() is read at the start of the tick after this sample
        # completed. Exclude a tick that began before the measurement window.
        tick_start_epoch_ms = epoch_ms - mspt
        if tick_start_epoch_ms < start_epoch_ms or epoch_ms > end_epoch_ms:
            continue
        tick = int(match.group("tick"))
        # A script reload could briefly produce two records for the same tick;
        # retain the latest timestamped report for that tick.
        samples_by_tick[tick] = (epoch_ms, tick, mspt)
    return sorted(samples_by_tick.values(), key=lambda sample: sample[0])


def percentile(values, fraction):
    if not values:
        raise ValueError("cannot calculate a percentile without samples")
    if not 0 < fraction <= 1:
        raise ValueError("percentile fraction must be in (0, 1]")
    ordered = sorted(values)
    index = max(0, math.ceil(fraction * len(ordered)) - 1)
    return ordered[index]


def read_process_stat(pid):
    """Return (total_cpu_ticks, process_start_ticks) from /proc/<pid>/stat."""
    raw = Path(f"/proc/{pid}/stat").read_text(encoding="ascii")
    closing = raw.rfind(")")
    if closing < 0:
        raise ValueError(f"/proc/{pid}/stat has no command terminator")
    fields = raw[closing + 2 :].split()
    if len(fields) < 20:
        raise ValueError(f"/proc/{pid}/stat is truncated")
    # The remainder starts at field 3 (state): utime=14, stime=15,
    # starttime=22 in proc_pid_stat(5).
    user_ticks = int(fields[11])
    system_ticks = int(fields[12])
    start_ticks = int(fields[19])
    return user_ticks + system_ticks, start_ticks


def read_process_rss_bytes(pid):
    """Read current resident set size from /proc/<pid>/status."""
    for line in Path(f"/proc/{pid}/status").read_text(encoding="ascii").splitlines():
        if line.startswith("VmRSS:"):
            parts = line.split()
            if len(parts) < 2:
                break
            return int(parts[1]) * 1024
    raise ValueError(f"/proc/{pid}/status has no VmRSS field")


def _read_window(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError("measurement window marker has an unsupported schema")
    start = data.get("measurement_start_epoch_ms")
    end = data.get("measurement_end_epoch_ms")
    if type(start) is not int or start < 1 or type(end) is not int or end <= start:
        raise ValueError("measurement window marker requires valid positive start/end epoch milliseconds")
    if data.get("status") not in {"running", "complete"}:
        raise ValueError("measurement window marker status must be running or complete")
    return start, end


def _atomic_json(path, payload):
    path = Path(path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def sample_server_metrics(
    *,
    server_pid,
    server_log,
    measurement_window_json,
    output_json,
    interval_ms=50,
    wait_timeout_seconds=2400,
    stop_event=None,
):
    """Sample one Java server process and its Carpet tick log over the driver's exact interval.

    The marker is written by the Java protocol client at the beginning of the
    180-second measurement window. Process CPU is read at both boundaries,
    RSS is sampled throughout, and Carpet supplies timestamped per-tick MSPT.
    """
    if type(server_pid) is not int or server_pid < 1:
        raise ValueError("server_pid must be a positive integer")
    if type(interval_ms) is not int or not 10 <= interval_ms <= 1000:
        raise ValueError("interval_ms must be an integer from 10 to 1000")
    window_path = Path(measurement_window_json).resolve()
    log_path = Path(server_log).resolve()
    output_path = Path(output_json).resolve()
    if stop_event is None:
        stop_event = threading.Event()

    deadline = time.monotonic() + wait_timeout_seconds
    while not window_path.is_file():
        if stop_event.is_set():
            raise RuntimeError("network driver exited before publishing its measurement window")
        if time.monotonic() >= deadline:
            raise TimeoutError("network driver did not publish a measurement window")
        time.sleep(0.05)

    start_epoch_ms, end_epoch_ms = _read_window(window_path)
    starttime_identity = None
    clock_ticks_per_second = os.sysconf("SC_CLK_TCK")
    if not isinstance(clock_ticks_per_second, int) or clock_ticks_per_second <= 0:
        raise RuntimeError("Linux did not report a valid process clock tick rate")

    # Open and follow the existing Minecraft log. The Carpet app emits one
    # timestamped sample every five server ticks; timestamps, not read time,
    # decide whether a sample belongs to the measurement interval.
    if not log_path.is_file():
        raise FileNotFoundError(f"Minecraft server log does not exist: {log_path}")
    with log_path.open("r", encoding="utf-8", errors="replace") as stream:
        stream.seek(0, os.SEEK_END)
        tick_lines = []
        cpu_start_ticks = None
        cpu_end_ticks = None
        sample_start_epoch_ms = None
        sample_end_epoch_ms = None
        peak_rss_bytes = 0
        rss_samples = 0
        
        while int(time.time() * 1000) < start_epoch_ms:
            if stop_event.is_set():
                raise RuntimeError("network driver stopped before the measurement window began")
            if time.monotonic() >= deadline:
                raise TimeoutError("measurement start timestamp was not reached before the sampler deadline")
            time.sleep(0.005)

        cpu_start_ticks, starttime_identity = read_process_stat(server_pid)
        peak_rss_bytes = read_process_rss_bytes(server_pid)
        sample_start_epoch_ms = int(time.time() * 1000)
        rss_samples = 1
        next_rss_sample = time.monotonic() + interval_ms / 1000.0

        while int(time.time() * 1000) < end_epoch_ms:
            if stop_event.is_set():
                raise RuntimeError("network driver stopped before the measurement window ended")
            now = time.monotonic()
            if now >= next_rss_sample:
                cpu_now, identity_now = read_process_stat(server_pid)
                if identity_now != starttime_identity:
                    raise RuntimeError("server PID was reused during the measurement interval")
                peak_rss_bytes = max(peak_rss_bytes, read_process_rss_bytes(server_pid))
                rss_samples += 1
                next_rss_sample = now + interval_ms / 1000.0
            while True:
                line = stream.readline()
                if not line:
                    break
                if "MCRT_TICK_V1" in line:
                    tick_lines.append(line)
            time.sleep(min(0.01, max(0.001, (end_epoch_ms - int(time.time() * 1000)) / 1000.0)))

        cpu_end_ticks, identity_end = read_process_stat(server_pid)
        if identity_end != starttime_identity:
            raise RuntimeError("server PID was reused before the measurement interval ended")
        peak_rss_bytes = max(peak_rss_bytes, read_process_rss_bytes(server_pid))
        sample_end_epoch_ms = int(time.time() * 1000)
        rss_samples += 1
        # Allow the final server log write to be flushed before parsing the
        # tick samples that fall within the inclusive measurement boundaries.
        flush_deadline = time.monotonic() + 2.0
        while time.monotonic() < flush_deadline:
            line = stream.readline()
            if line:
                if "MCRT_TICK_V1" in line:
                    tick_lines.append(line)
            else:
                time.sleep(0.01)

    start_skew = sample_start_epoch_ms - start_epoch_ms
    end_skew = sample_end_epoch_ms - end_epoch_ms
    if abs(start_skew) > 250 or abs(end_skew) > 250:
        raise RuntimeError(
            "server process sampling boundaries differ from the client interval by more than 250 ms"
        )
    if cpu_end_ticks < cpu_start_ticks:
        raise RuntimeError("server process CPU counter decreased during the measurement interval")

    tick_samples = parse_tick_samples(tick_lines, start_epoch_ms, end_epoch_ms)
    if len(tick_samples) < MINIMUM_TICK_SAMPLES:
        raise RuntimeError(
            f"only {len(tick_samples)} Carpet MSPT samples fell inside the measurement window; "
            f"at least {MINIMUM_TICK_SAMPLES} are required"
        )
    tick_values = [sample[2] for sample in tick_samples]
    cpu_seconds = (cpu_end_ticks - cpu_start_ticks) / clock_ticks_per_second
    if not math.isfinite(cpu_seconds) or cpu_seconds < 0:
        raise RuntimeError("server process CPU delta is not finite and non-negative")
    if peak_rss_bytes < 1 or rss_samples < 2:
        raise RuntimeError("server RSS sampling did not produce a valid peak")

    result = {
        "schema_version": 1,
        "measurement_start_epoch_ms": start_epoch_ms,
        "measurement_end_epoch_ms": end_epoch_ms,
        "server_cpu_seconds": cpu_seconds,
        "server_peak_rss_bytes": peak_rss_bytes,
        "server_mspt_p50": percentile(tick_values, 0.50),
        "server_mspt_p95": percentile(tick_values, 0.95),
        "server_mspt_sample_count": len(tick_samples),
        "server_rss_sample_count": rss_samples,
        "server_rss_sampling_interval_ms": interval_ms,
        "server_cpu_sample_start_epoch_ms": sample_start_epoch_ms,
        "server_cpu_sample_end_epoch_ms": sample_end_epoch_ms,
        "server_cpu_start_skew_ms": abs(start_skew),
        "server_cpu_end_skew_ms": abs(end_skew),
        "server_cpu_clock_ticks_per_second": clock_ticks_per_second,
        "server_tick_sample_source": "Fabric Carpet 26.3 system_info('server_last_tick_times'):0",
        "server_process_source": f"/proc/{server_pid}/stat and /proc/{server_pid}/status",
        "server_process_start_ticks": starttime_identity,
    }
    _atomic_json(output_path, result)
    return result
