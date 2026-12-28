"""Strict runtime-side support for reproducible Minecraft observations.

This module deliberately does not infer gameplay completion from TPS, force-load
acknowledgements, or average tick duration. Candidate integrations must emit the
structured telemetry contract described in docs/runtime-adapter-contract.md.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import os
import platform
import re
import subprocess
import time
import queue
import tomllib
import zipfile
from pathlib import Path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _read_archive_mods(archive, label, digest, depth=0):
    """Read Fabric mod metadata, including declared nested jars."""
    if depth > 3:
        return []
    found = []
    try:
        with zipfile.ZipFile(archive) as zf:
            names = set(zf.namelist())
            if "fabric.mod.json" in names:
                try:
                    metadata = json.loads(zf.read("fabric.mod.json").decode("utf-8"))
                    if isinstance(metadata, dict):
                        found.append({
                            "id": metadata.get("id"),
                            "version": metadata.get("version"),
                            "name": metadata.get("name"),
                            "jar": label,
                            "sha256": digest,
                        })
                        for nested in metadata.get("jars", []):
                            nested_path = nested.get("file") if isinstance(nested, dict) else None
                            if isinstance(nested_path, str) and nested_path in names:
                                nested_bytes = zf.read(nested_path)
                                nested_digest = hashlib.sha256(nested_bytes).hexdigest()
                                found.extend(_read_archive_mods(
                                    io.BytesIO(nested_bytes),
                                    f"{label}!/{nested_path}",
                                    nested_digest,
                                    depth + 1,
                                ))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    pass
    except (OSError, zipfile.BadZipFile):
        return []
    return found


def read_fabric_mod_metadata(mods_dir):
    """Return metadata for Fabric mods in the extracted server pack."""
    mods_dir = Path(mods_dir)
    if not mods_dir.is_dir():
        raise ValueError(f"Fabric mods directory is missing: {mods_dir}")
    rows = []
    for jar in sorted(mods_dir.rglob("*.jar")):
        rows.extend(_read_archive_mods(jar, str(jar.relative_to(mods_dir)), _sha256(jar)))
    ids = [row["id"] for row in rows if isinstance(row.get("id"), str)]
    if len(ids) != len(set(ids)):
        # Fabric may expose nested metadata more than once; duplicate mod IDs
        # are ambiguous for exact version checks and therefore fail closed.
        duplicates = sorted({item for item in ids if ids.count(item) > 1})
        raise ValueError(f"Duplicate Fabric mod metadata IDs: {duplicates}")
    return rows


def _safe_child(root: Path, relative_path: str) -> Path:
    relative = Path(relative_path)
    if not isinstance(relative_path, str) or not relative_path.strip():
        raise ValueError("overlay path must be a non-empty relative path")
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("overlay path must remain inside the server root")
    root = root.resolve()
    candidate = root
    for part in relative.parts:
        candidate = candidate / part
        if candidate.is_symlink():
            raise ValueError("overlay path may not traverse symlinks")
    resolved = candidate.resolve()
    if resolved == root or root not in resolved.parents:
        raise ValueError("overlay path must remain inside the server root")
    return resolved


def _toml_scalar(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if type(value) is int:
        return str(value)
    if isinstance(value, str):
        return json.dumps(value)
    raise ValueError("runtime overlay values must be TOML booleans, integers, or strings")


def apply_runtime_overlay(server_root, overlay):
    """Apply a small root-level TOML overlay after verifying the pinned mod jar."""
    if not isinstance(overlay, dict):
        raise ValueError("each runtime overlay must be an object")
    required = ("mod_id", "expected_version", "config_path", "settings", "worker_count")
    missing = [name for name in required if name not in overlay]
    if missing:
        raise ValueError(f"runtime overlay is missing fields: {', '.join(missing)}")
    if type(overlay["worker_count"]) is not int or overlay["worker_count"] not in (1, 2, 3, 4, 8, 12):
        raise ValueError("runtime overlay worker_count must be one of 1, 2, 3, 4, 8, or 12")
    if not isinstance(overlay["settings"], dict) or not overlay["settings"]:
        raise ValueError("runtime overlay settings must be a non-empty object")
    if overlay.get("worker_setting") not in overlay["settings"]:
        raise ValueError("runtime overlay worker_setting must name a supplied setting")
    if overlay["settings"][overlay["worker_setting"]] != overlay["worker_count"]:
        raise ValueError("runtime overlay worker setting must equal requested worker_count")

    mods_dir = Path(server_root) / "mods"
    mods = read_fabric_mod_metadata(mods_dir)
    matches = [
        item for item in mods
        if item.get("id") == overlay["mod_id"]
        and item.get("version") == overlay["expected_version"]
    ]
    if len(matches) != 1:
        observed = [
            {"id": item.get("id"), "version": item.get("version")}
            for item in mods if item.get("id") == overlay["mod_id"]
        ]
        raise ValueError(
            f"pinned mod mismatch for {overlay['mod_id']}: expected exactly one "
            f"{overlay['expected_version']}, observed {observed}"
        )

    overlay_file = overlay.get("overlay_file")
    if overlay_file is not None:
        source_path = _safe_child(Path.cwd(), overlay_file)
        if not source_path.is_file():
            raise ValueError(f"runtime overlay source file is missing: {overlay_file}")
        try:
            source_settings = tomllib.loads(source_path.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError) as exc:
            raise ValueError(f"invalid TOML runtime overlay {overlay_file}: {exc}") from exc
        if source_settings != overlay["settings"]:
            raise ValueError(f"runtime overlay source file does not match declared settings: {overlay_file}")

    path = _safe_child(Path(server_root), overlay["config_path"])
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    # TOML keys after a table header belong to that table. Insert/replace
    # candidate knobs in the root table only, before the first table header.
    section_start = next(
        (index for index, line in enumerate(lines) if re.match(r"^\s*\[", line)),
        len(lines),
    )
    root_lines = lines[:section_start]
    section_lines = lines[section_start:]
    for key, value in overlay["settings"].items():
        if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", key):
            raise ValueError(f"invalid root TOML setting name: {key!r}")
        assignment = re.compile(r"^\s*" + re.escape(key) + r"\s*=")
        indexes = [index for index, line in enumerate(root_lines) if assignment.match(line)]
        rendered = f"{key} = {_toml_scalar(value)}"
        if len(indexes) > 1:
            raise ValueError(f"duplicate root TOML setting {key!r} in {path}")
        if indexes:
            root_lines[indexes[0]] = rendered
        else:
            root_lines.append(rendered)
    lines = root_lines + section_lines
    rendered_config = "\n".join(lines).rstrip() + "\n"
    try:
        parsed_config = tomllib.loads(rendered_config)
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(f"candidate TOML config is invalid after overlay: {exc}") from exc
    for key, value in overlay["settings"].items():
        if parsed_config.get(key) != value:
            raise ValueError(f"candidate root TOML setting {key!r} was not applied")
    path.write_text(rendered_config, encoding="utf-8")
    return {
        "mod_id": overlay["mod_id"],
        "mod_version": overlay["expected_version"],
        "config_path": str(path.relative_to(Path(server_root).resolve())),
        "settings": dict(overlay["settings"]),
        "worker_count": overlay["worker_count"],
        "sha256": _sha256(path),
        "worker_verification_regex": overlay.get("worker_verification_regex"),
        "worker_thread_prefix": overlay.get("worker_thread_prefix"),
        "overlay_file": overlay_file,
    }


def verify_effective_worker_count(overlay_result, startup_lines, lines, process, timeout_seconds=30):
    """Require an exact runtime diagnostic; a written config file is not proof."""
    pattern_text = overlay_result.get("worker_verification_regex")
    expected = overlay_result.get("worker_count")
    if not isinstance(pattern_text, str) or not pattern_text:
        raise ValueError("runtime overlay requires worker_verification_regex")
    pattern = re.compile(pattern_text, re.IGNORECASE)
    observed = []

    def inspect(line):
        match = pattern.search(line)
        if match:
            group = match.groupdict().get("workers")
            if group is None:
                raise ValueError("worker verification regex must define a named 'workers' group")
            observed.append(int(group))

    for line in startup_lines:
        inspect(line)
    deadline = time.monotonic() + timeout_seconds
    while not observed and time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(
                f"server exited before worker-count verification (exit {process.returncode})"
            )
        try:
            inspect(lines.get(timeout=min(0.25, max(0.01, deadline - time.monotonic()))))
        except queue.Empty:
            continue
    if not observed:
        raise TimeoutError(f"missing effective worker-count diagnostic for {overlay_result['mod_id']}")
    if len(set(observed)) != 1:
        raise RuntimeError(
            f"conflicting effective worker-count diagnostics for {overlay_result['mod_id']}: {observed}"
        )
    if observed[0] != expected:
        raise RuntimeError(
            f"effective worker count mismatch for {overlay_result['mod_id']}: "
            f"requested {expected}, runtime reported {observed[0]}"
        )
    return observed[0]


def validate_cpu_preflight(cgroup_snapshot, required_cores, affinity_count):
    """Fail closed unless cgroup quota, cpuset, and process affinity are inspectable."""
    errors = []
    if type(required_cores) is not int or required_cores < 1:
        return {"valid": False, "errors": ["required_cores must be a positive integer"]}
    if not isinstance(cgroup_snapshot, dict):
        return {"valid": False, "errors": ["cgroup-v2 CPU telemetry is unavailable"]}
    if "cpu_quota_cores" not in cgroup_snapshot:
        errors.append("cgroup cpu.max quota could not be read")
    elif cgroup_snapshot["cpu_quota_cores"] is not None:
        quota = cgroup_snapshot["cpu_quota_cores"]
        if not isinstance(quota, (int, float)) or isinstance(quota, bool) or quota < required_cores:
            errors.append(f"cgroup CPU quota is below required {required_cores} cores")
    cpuset = cgroup_snapshot.get("cpuset_cpu_count")
    if type(cpuset) is not int or cpuset < required_cores:
        errors.append(f"effective cgroup cpuset has fewer than {required_cores} CPUs")
    if type(affinity_count) is not int or affinity_count < required_cores:
        errors.append(f"process CPU affinity has fewer than {required_cores} CPUs")
    return {
        "valid": not errors,
        "required_cores": required_cores,
        "quota_cores": cgroup_snapshot.get("cpu_quota_cores"),
        "quota_unlimited": cgroup_snapshot.get("cpu_quota_cores") is None,
        "cpuset_cpu_count": cpuset,
        "process_affinity_cpu_count": affinity_count,
        "errors": errors,
    }


def _process_tree_pids(pid):
    pending = [int(pid)]
    seen = set()
    while pending:
        current = pending.pop()
        if current in seen:
            continue
        seen.add(current)
        yield current
        try:
            children = (
                Path("/proc") / str(current) / "task" / str(current) / "children"
            ).read_text(encoding="ascii").split()
            pending.extend(int(child) for child in children)
        except (OSError, ValueError):
            pass


def read_thread_cpu_snapshot(pid):
    """Read Linux per-TID user+system CPU counters for a process tree."""
    if not Path("/proc").is_dir():
        return None
    ticks = float(os.sysconf("SC_CLK_TCK"))
    snapshot = {}
    for process_id in _process_tree_pids(pid):
        task_root = Path("/proc") / str(process_id) / "task"
        try:
            tids = list(task_root.iterdir())
        except OSError:
            continue
        for task in tids:
            try:
                tid = int(task.name)
                raw_stat = (task / "stat").read_text(encoding="utf-8")
                tail = raw_stat[raw_stat.rfind(")") + 1:].strip().split()
                if len(tail) < 13:
                    continue
                name = (task / "comm").read_text(encoding="utf-8").strip()
                cpu_seconds = (int(tail[11]) + int(tail[12])) / ticks
                snapshot[(process_id, tid)] = {
                    "pid": process_id,
                    "tid": tid,
                    "name": name,
                    "cpu_seconds": cpu_seconds,
                }
            except (OSError, ValueError, IndexError):
                continue
    return snapshot


def thread_cpu_deltas(start_snapshot, end_snapshot, worker_prefixes=None):
    """Return per-thread CPU deltas for TIDs observed at both phase boundaries."""
    if not isinstance(start_snapshot, dict) or not isinstance(end_snapshot, dict):
        return {"supported": False, "threads": [], "errors": ["thread CPU snapshots unavailable"]}
    rows = []
    prefixes = worker_prefixes or {}
    for key, after in end_snapshot.items():
        before = start_snapshot.get(key)
        if before is None:
            continue
        delta = max(0.0, float(after["cpu_seconds"]) - float(before["cpu_seconds"]))
        name = after["name"]
        row = {
            "pid": after["pid"],
            "tid": after["tid"],
            "name": name,
            "cpu_seconds": delta,
        }
        for group, prefix in prefixes.items():
            if isinstance(prefix, str) and name.startswith(prefix):
                row["pool"] = group
                break
        rows.append(row)
    by_pool = {}
    for row in rows:
        pool = row.get("pool")
        if pool:
            by_pool[pool] = by_pool.get(pool, 0.0) + row["cpu_seconds"]
    return {
        "supported": True,
        "threads": sorted(rows, key=lambda item: (item["pid"], item["tid"])),
        "matched_thread_count": len(rows),
        "cpu_seconds_by_pool": by_pool,
    }


def _cpu_model_name():
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.is_file():
        try:
            for line in cpuinfo.read_text(encoding="utf-8", errors="replace").splitlines():
                key, separator, value = line.partition(":")
                if separator and key.strip().lower() in {"model name", "hardware"}:
                    return value.strip()
        except OSError:
            pass
    return platform.processor() or None


def _redact_command(arguments):
    sensitive = ("password", "token", "secret", "authorization", "credential", "apikey", "api-key")
    output = []
    redact_next = False
    for argument in arguments:
        value = str(argument)
        lowered = value.lower()
        if redact_next:
            output.append("[REDACTED]")
            redact_next = False
        elif any(word in lowered for word in sensitive):
            if "=" in value:
                output.append(value.split("=", 1)[0] + "=[REDACTED]")
            else:
                output.append(value)
                redact_next = True
        else:
            output.append(value)
    return output


def collect_runtime_metadata(server_root, process_pid, start_command, overlay_results=None):
    """Capture reproducibility metadata without changing benchmark state."""
    root = Path(server_root)
    affinity = None
    if hasattr(os, "sched_getaffinity"):
        try:
            affinity = len(os.sched_getaffinity(0))
        except OSError:
            pass
    try:
        memory_bytes = int(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"))
    except (OSError, ValueError, AttributeError):
        memory_bytes = None

    java_executable = None
    java_command_line = None
    java_version = None
    java_probe_error = None
    for child_pid in _process_tree_pids(process_pid):
        exe = Path("/proc") / str(child_pid) / "exe"
        try:
            target = os.readlink(exe)
            if Path(target).name.lower() in {"java", "java.exe", "javaw.exe"}:
                java_executable = target
                raw_cmdline = (Path("/proc") / str(child_pid) / "cmdline").read_bytes()
                java_command_line = _redact_command([
                    part.decode("utf-8", errors="replace")
                    for part in raw_cmdline.split(b"\\0") if part
                ])
                break
        except OSError:
            continue
    if java_executable:
        try:
            probe = subprocess.run(
                [java_executable, "-version"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            java_version = (probe.stderr or probe.stdout).strip().splitlines()
            if probe.returncode != 0:
                java_probe_error = f"java -version exited with {probe.returncode}"
        except (OSError, subprocess.TimeoutExpired) as exc:
            java_probe_error = str(exc)

    try:
        mods = read_fabric_mod_metadata(root / "mods")
    except (OSError, ValueError) as exc:
        mods = []
        mod_metadata_error = str(exc)
    else:
        mod_metadata_error = None

    return {
        "hardware": {
            "platform": platform.platform(),
            "machine": platform.machine(),
            "processor": _cpu_model_name(),
            "logical_cpu_count": os.cpu_count(),
            "process_affinity_cpu_count": affinity,
            "physical_memory_bytes": memory_bytes,
        },
        "jvm": {
            "executable": java_executable,
            "command_line": java_command_line,
            "version_output": java_version,
            "probe_error": java_probe_error,
        },
        "server": {
            "server_root": str(root),
            "start_command": _redact_command(start_command),
        },
        "mods": mods,
        "mod_metadata_error": mod_metadata_error,
        "runtime_overlays": overlay_results or [],
    }


def validate_runtime_metadata(
    metadata,
    expected_java_major=None,
    expected_minecraft_version=None,
    expected_server_pack_sha256=None,
):
    """Fail closed on missing hardware, JVM, server, and Fabric mod identity."""
    errors = []
    if not isinstance(metadata, dict):
        return {"valid": False, "errors": ["runtime metadata must be an object"]}

    hardware = metadata.get("hardware")
    if not isinstance(hardware, dict):
        errors.append("hardware metadata must be an object")
        hardware = {}
    for field in ("processor", "logical_cpu_count", "physical_memory_bytes"):
        value = hardware.get(field)
        if (
            value is None
            or (field != "processor" and (type(value) is not int or value < 1))
            or (field == "processor" and (not isinstance(value, str) or not value.strip()))
        ):
            errors.append(f"required hardware metadata field {field!r} is missing or invalid")

    if metadata.get("mod_metadata_error"):
        errors.append("Fabric mod metadata could not be read")
    mods = metadata.get("mods")
    if not isinstance(mods, list) or not mods:
        errors.append("Fabric mod metadata list is empty")
        mods = []
    for index, mod in enumerate(mods):
        if not isinstance(mod, dict):
            errors.append(f"mods[{index}] must be an object")
            continue
        for field in ("id", "version", "sha256"):
            value = mod.get(field)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"mods[{index}].{field} is missing")
        digest = mod.get("sha256")
        if isinstance(digest, str) and not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
            errors.append(f"mods[{index}].sha256 is not a SHA-256 digest")

    jvm = metadata.get("jvm")
    if not isinstance(jvm, dict):
        errors.append("JVM metadata must be an object")
        jvm = {}
    version_lines = jvm.get("version_output")
    if not isinstance(version_lines, list) or not version_lines:
        errors.append("JVM version output is missing")
        version_lines = []
    if jvm.get("probe_error"):
        errors.append("Java executable version probe failed")
    version_text = "\n".join(str(line) for line in version_lines)
    version_match = re.search(
        r'(?:version\s+["]|openjdk\s+)([0-9]+)',
        version_text,
        re.IGNORECASE,
    )
    observed_java_major = int(version_match.group(1)) if version_match else None
    if observed_java_major is None:
        errors.append("JVM major version could not be parsed")
    elif expected_java_major is not None:
        try:
            expected_java_major = int(expected_java_major)
        except (TypeError, ValueError):
            errors.append("expected Java major must be an integer")
        else:
            if observed_java_major != expected_java_major:
                errors.append(
                    f"JVM major mismatch: expected {expected_java_major}, observed {observed_java_major}"
                )

    server = metadata.get("server")
    if not isinstance(server, dict):
        errors.append("server metadata must be an object")
        server = {}
    if not isinstance(server.get("minecraft_version"), str) or not server["minecraft_version"]:
        errors.append("server Minecraft version is missing")
    elif expected_minecraft_version is not None and server["minecraft_version"] != expected_minecraft_version:
        errors.append(
            f"Minecraft version mismatch: expected {expected_minecraft_version}, "
            f"observed {server['minecraft_version']}"
        )
    if not isinstance(server.get("loader"), str) or not server["loader"]:
        errors.append("server loader metadata is missing")
    pack_digest = server.get("server_pack_sha256")
    if not isinstance(pack_digest, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", pack_digest):
        errors.append("server-pack SHA-256 metadata is missing or invalid")
    elif expected_server_pack_sha256 is not None and pack_digest != expected_server_pack_sha256:
        errors.append("server-pack SHA-256 does not match the pinned configuration")

    return {
        "valid": not errors,
        "errors": errors,
        "observed_java_major": observed_java_major,
        "minecraft_version": server.get("minecraft_version"),
        "mod_count": len(mods),
    }


def _finite_nonnegative(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value >= 0
    )


def validate_runtime_telemetry(events, spec, effective_worker_counts=None):
    """Validate 300s warm-up, 120s post-warm-up, counters, hashes, and barriers."""
    errors = []
    if not isinstance(spec, dict):
        return {"valid": False, "errors": ["runtime_telemetry specification must be an object"]}
    if not isinstance(events, list):
        return {"valid": False, "errors": ["telemetry events must be an array"]}

    schema_version = spec.get("schema_version", 1)
    if schema_version != 1:
        errors.append("runtime telemetry schema_version must equal 1")
    warmup_seconds = spec.get("warmup_duration_seconds", 300)
    window_seconds = spec.get("window_seconds", 30)
    post_seconds = spec.get("post_warmup_duration_seconds", 120)
    if (
        not _finite_nonnegative(warmup_seconds) or warmup_seconds != 300
        or not _finite_nonnegative(window_seconds) or window_seconds != 30
        or not _finite_nonnegative(post_seconds) or post_seconds != 120
    ):
        errors.append("runtime protocol requires exactly 300s warm-up, 30s windows, and 120s post-warm-up")
    expected_windows = 10
    windows = [item for item in events if isinstance(item, dict) and item.get("event_type") == "warmup_window"]
    post = [item for item in events if isinstance(item, dict) and item.get("event_type") == "post_warmup"]
    completion = [item for item in events if isinstance(item, dict) and item.get("event_type") == "workload_completion"]
    runtime = [item for item in events if isinstance(item, dict) and item.get("event_type") == "runtime_config"]
    if len(windows) != expected_windows:
        errors.append(f"expected {expected_windows} warm-up windows, observed {len(windows)}")
    if len(post) != 1:
        errors.append(f"expected exactly one post_warmup event, observed {len(post)}")
    if len(completion) != 1:
        errors.append(f"expected exactly one workload_completion event, observed {len(completion)}")
    if len(runtime) != 1:
        errors.append(f"expected exactly one runtime_config event, observed {len(runtime)}")

    supported_types = {"warmup_window", "post_warmup", "workload_completion", "runtime_config"}
    for event_index, event in enumerate(events):
        if not isinstance(event, dict):
            errors.append(f"telemetry event {event_index} must be an object")
        elif event.get("event_type") not in supported_types:
            errors.append(f"telemetry event {event_index} has an unsupported event_type")

    required_counters = spec.get("required_counters")
    required_checks = spec.get("required_correctness_checks")
    required_hashes = spec.get("required_hashes")
    if (
        not isinstance(required_counters, list) or not required_counters
        or any(not isinstance(name, str) or not name.strip() for name in required_counters)
    ):
        errors.append("runtime telemetry must declare non-empty string required_counters")
        required_counters = []
    if (
        not isinstance(required_checks, list) or not required_checks
        or any(not isinstance(name, str) or not name.strip() for name in required_checks)
    ):
        errors.append("runtime telemetry must declare non-empty string required_correctness_checks")
        required_checks = []
    if (
        not isinstance(required_hashes, list) or not required_hashes
        or any(not isinstance(name, str) or not name.strip() for name in required_hashes)
    ):
        errors.append("runtime telemetry must declare non-empty string required_hashes")
        required_hashes = []

    counter_expectations = spec.get("counter_expectations", {})
    if not isinstance(counter_expectations, dict):
        errors.append("runtime telemetry counter_expectations must be an object")
        counter_expectations = {}

    normalized = []
    for index, event in enumerate(sorted(
        windows,
        key=lambda item: item.get("index") if type(item.get("index")) is int else -1
    )):
        if event.get("schema_version") != schema_version:
            errors.append(f"warm-up window {index} has the wrong schema_version")
        if type(event.get("index")) is not int or event.get("index") != index:
            errors.append(f"warm-up window {index} has a missing or non-sequential index")
        start = event.get("start_seconds")
        duration = event.get("duration_seconds")
        work = event.get("completed_work")
        if not _finite_nonnegative(start) or abs(start - index * 30) > 1.0:
            errors.append(f"warm-up window {index} has an invalid wall-clock start_seconds")
        if not _finite_nonnegative(duration) or abs(duration - 30) > 1.0:
            errors.append(f"warm-up window {index} duration must be approximately 30 wall-clock seconds")
        monotonic_start_ns = event.get("monotonic_start_ns")
        monotonic_end_ns = event.get("monotonic_end_ns")
        server_tick_start = event.get("server_tick_start")
        server_tick_end = event.get("server_tick_end")
        wall_duration = None
        if (
            type(monotonic_start_ns) is not int
            or type(monotonic_end_ns) is not int or monotonic_end_ns <= monotonic_start_ns
        ):
            errors.append(f"warm-up window {index} requires an increasing monotonic nanosecond interval")
        else:
            wall_duration = (monotonic_end_ns - monotonic_start_ns) / 1_000_000_000
            if abs(wall_duration - 30.0) > 1.0:
                errors.append(f"warm-up window {index} monotonic wall duration is not approximately 30 seconds")
            if _finite_nonnegative(duration) and abs(wall_duration - float(duration)) > 0.01:
                errors.append(f"warm-up window {index} duration_seconds does not match its monotonic interval")
        if (
            type(server_tick_start) is not int or server_tick_start < 0
            or type(server_tick_end) is not int or server_tick_end < server_tick_start
        ):
            errors.append(f"warm-up window {index} requires nondecreasing server tick counters")
        if not _finite_nonnegative(work) or type(work) is not int:
            errors.append(f"warm-up window {index} completed_work must be a non-negative integer")
            continue
        rate = event.get("throughput_per_second")
        derived_rate = (
            float(work) / float(duration)
            if _finite_nonnegative(duration) and float(duration) > 0
            else 0.0
        )
        if rate is not None and (
            not _finite_nonnegative(rate)
            or not math.isclose(float(rate), derived_rate, rel_tol=0.01, abs_tol=0.001)
        ):
            errors.append(f"warm-up window {index} throughput does not match completed_work/duration")
        queue_start = event.get("queue_depth_start")
        queue_end = event.get("queue_depth_end")
        if (queue_start is None) != (queue_end is None):
            errors.append(f"warm-up window {index} has incomplete queue-depth telemetry")
        elif queue_start is not None and (
            not _finite_nonnegative(queue_start) or not _finite_nonnegative(queue_end)
        ):
            errors.append(f"warm-up window {index} has invalid queue-depth telemetry")
        active = event.get("active_workers_peak")
        if active is not None and (type(active) is not int or active < 0):
            errors.append(f"warm-up window {index} active_workers_peak must be a non-negative integer")
        normalized.append({
            "index": index,
            "start_seconds": float(start) if _finite_nonnegative(start) else None,
            "duration_seconds": float(duration) if _finite_nonnegative(duration) else None,
            "completed_work": float(work),
            "throughput_per_second": derived_rate,
            "queue_depth_start": queue_start,
            "queue_depth_end": queue_end,
            "active_workers_peak": active,
            "monotonic_start_ns": monotonic_start_ns if type(monotonic_start_ns) is int else None,
            "monotonic_end_ns": monotonic_end_ns if type(monotonic_end_ns) is int else None,
            "server_tick_start": server_tick_start if type(server_tick_start) is int else None,
            "server_tick_end": server_tick_end if type(server_tick_end) is int else None,
        })
        for metric_name in ("mspt_mean_ms", "mspt_p50_ms", "mspt_p95_ms", "mspt_p99_ms"):
            metric_value = event.get(metric_name)
            if not _finite_nonnegative(metric_value):
                errors.append(f"warm-up window {index} requires finite non-negative {metric_name}")
        if type(event.get("mspt_sample_count")) is not int or event["mspt_sample_count"] < 1:
            errors.append(f"warm-up window {index} requires at least one tick-duration sample")
        if event.get("tick_measurement_source") != "MinecraftServer.tickServer/System.nanoTime":
            errors.append(f"warm-up window {index} has an unsupported tick measurement source")
        jit_available = event.get("jit_compilation_time_ms_available")
        jit_delta = event.get("jit_compilation_time_ms_delta")
        if type(jit_available) is not bool or (jit_available and not _finite_nonnegative(jit_delta)):
            errors.append(f"warm-up window {index} has incomplete JIT compilation telemetry")

    warmup_wall_duration = None
    warmup_tick_delta = None
    if len(normalized) == expected_windows:
        clock_rows = all(
            type(item["monotonic_start_ns"]) is int and type(item["monotonic_end_ns"]) is int
            for item in normalized
        )
        tick_rows = all(
            type(item["server_tick_start"]) is int and type(item["server_tick_end"]) is int
            for item in normalized
        )
        if clock_rows:
            warmup_wall_duration = (
                normalized[-1]["monotonic_end_ns"] - normalized[0]["monotonic_start_ns"]
            ) / 1_000_000_000
            if abs(warmup_wall_duration - 300.0) > 2.0:
                errors.append("warm-up monotonic interval must cover 300 wall-clock seconds (within 2s)")
            for index in range(1, len(normalized)):
                gap_ns = normalized[index]["monotonic_start_ns"] - normalized[index - 1]["monotonic_end_ns"]
                if abs(gap_ns) > 100_000_000:
                    errors.append("warm-up monotonic windows must be contiguous within 100ms")
        if tick_rows:
            warmup_tick_delta = normalized[-1]["server_tick_end"] - normalized[0]["server_tick_start"]
            for index in range(1, len(normalized)):
                if normalized[index]["server_tick_start"] < normalized[index - 1]["server_tick_end"]:
                    errors.append("server tick counters must not move backwards between warm-up windows")

    if len(normalized) == expected_windows and not errors:
        if abs(normalized[0]["start_seconds"]) > 1.0:
            errors.append("warm-up windows must start at zero on the wall clock")
        for index in range(1, len(normalized)):
            if abs(normalized[index]["start_seconds"] - index * 30) > 1.0:
                errors.append("warm-up window start_seconds must follow 30-second wall-clock spacing")

    stable = None
    required_streak = spec.get("stable_windows_required", 3)
    tolerance = spec.get("stability_tolerance_fraction", 0.05)
    if type(required_streak) is not int or required_streak != 3:
        errors.append("stable_windows_required must equal 3")
    if not _finite_nonnegative(tolerance) or tolerance != 0.05:
        errors.append("stability_tolerance_fraction must equal 0.05")
    if not errors and len(normalized) == expected_windows:
        for index in range(len(normalized) - required_streak + 1):
            streak = normalized[index:index + required_streak]
            rates = [item["throughput_per_second"] for item in streak]
            median = sorted(rates)[len(rates) // 2]
            if median <= 0 or (max(rates) - min(rates)) / median > tolerance:
                continue
            queue_measured = all(item["queue_depth_start"] is not None for item in streak)
            if queue_measured and streak[-1]["queue_depth_end"] > streak[0]["queue_depth_start"]:
                continue
            stable = {
                "time_to_steady_state_seconds": (
                    streak[-1]["start_seconds"] + streak[-1]["duration_seconds"]
                ),
                "stabilized_throughput_per_second": median,
                "queue_depth_checked": queue_measured,
                "window_indexes": [item["index"] for item in streak],
            }
            break

    post_metrics = None
    if len(post) == 1:
        event = post[0]
        work = event.get("completed_work")
        duration = event.get("duration_seconds")
        rate = event.get("throughput_per_second")
        if event.get("schema_version") != schema_version:
            errors.append("post_warmup event has the wrong schema_version")
        for metric_name in ("mspt_mean_ms", "mspt_p50_ms", "mspt_p95_ms", "mspt_p99_ms"):
            if not _finite_nonnegative(event.get(metric_name)):
                errors.append(f"post_warmup requires finite non-negative {metric_name}")
        if type(event.get("mspt_sample_count")) is not int or event["mspt_sample_count"] < 1:
            errors.append("post_warmup requires at least one tick-duration sample")
        if event.get("tick_measurement_source") != "MinecraftServer.tickServer/System.nanoTime":
            errors.append("post_warmup has an unsupported tick measurement source")
        jit_available = event.get("jit_compilation_time_ms_available")
        jit_delta = event.get("jit_compilation_time_ms_delta")
        if type(jit_available) is not bool or (jit_available and not _finite_nonnegative(jit_delta)):
            errors.append("post_warmup has incomplete JIT compilation telemetry")
        if not _finite_nonnegative(duration) or abs(duration - 120) > 2.0:
            errors.append("post_warmup duration_seconds must be approximately 120 wall-clock seconds")
        post_monotonic_start_ns = event.get("monotonic_start_ns")
        post_monotonic_end_ns = event.get("monotonic_end_ns")
        post_server_tick_start = event.get("server_tick_start")
        post_server_tick_end = event.get("server_tick_end")
        post_wall_duration = None
        post_tick_delta = None
        if (
            type(post_monotonic_start_ns) is not int
            or type(post_monotonic_end_ns) is not int or post_monotonic_end_ns <= post_monotonic_start_ns
        ):
            errors.append("post_warmup requires an increasing monotonic nanosecond interval")
        else:
            post_wall_duration = (post_monotonic_end_ns - post_monotonic_start_ns) / 1_000_000_000
            if abs(post_wall_duration - 120.0) > 2.0:
                errors.append("post_warmup monotonic wall duration must be approximately 120 seconds")
            if _finite_nonnegative(duration) and abs(post_wall_duration - float(duration)) > 0.01:
                errors.append("post_warmup duration_seconds does not match its monotonic interval")
            if normalized and type(normalized[-1]["monotonic_end_ns"]) is int:
                if post_monotonic_start_ns < normalized[-1]["monotonic_end_ns"]:
                    errors.append("post_warmup monotonic interval overlaps the warm-up interval")
        if (
            type(post_server_tick_start) is not int or post_server_tick_start < 0
            or type(post_server_tick_end) is not int or post_server_tick_end < post_server_tick_start
        ):
            errors.append("post_warmup requires nondecreasing server tick counters")
        else:
            post_tick_delta = post_server_tick_end - post_server_tick_start
            if normalized and type(normalized[-1]["server_tick_end"]) is int:
                if post_server_tick_start < normalized[-1]["server_tick_end"]:
                    errors.append("post_warmup server tick counter regressed from warm-up")
        if type(work) is not int or work < 0:
            errors.append("post_warmup completed_work must be a non-negative integer")
        elif _finite_nonnegative(duration) and duration > 0:
            derived = float(work) / float(duration)
            if rate is not None and (
                not _finite_nonnegative(rate)
                or not math.isclose(float(rate), derived, rel_tol=0.01, abs_tol=0.001)
            ):
                errors.append("post_warmup throughput does not match completed_work/duration")
            post_metrics = {
                "duration_seconds": float(duration),
                "completed_work": float(work),
                "throughput_per_second": derived,
            }

    if len(runtime) == 1:
        event = runtime[0]
        if event.get("schema_version") != schema_version:
            errors.append("runtime_config event has the wrong schema_version")
        effective = event.get("effective_worker_count")
        if effective is not None:
            if type(effective) is not int or effective < 1:
                errors.append("runtime_config effective_worker_count must be a positive integer")
            elif effective_worker_counts and effective not in set(effective_worker_counts):
                errors.append("runtime_config effective_worker_count does not match verified overlay count")
        else:
            factor = event.get("concurrency_factor")
            if not isinstance(factor, str) or not factor:
                errors.append("runtime_config requires an effective_worker_count or explicit concurrency_factor")
            if spec.get("concurrency_factor") != factor:
                errors.append("runtime_config concurrency_factor does not match workload specification")
            level = event.get("concurrency_level")
            expected_level = spec.get("concurrency_level")
            if expected_level is not None and level != expected_level:
                errors.append("runtime_config concurrency_level does not match requested workload level")

    completion_result = None
    if len(completion) == 1:
        event = completion[0]
        if event.get("schema_version") != schema_version:
            errors.append("workload_completion event has the wrong schema_version")
        counters = event.get("counters")
        checks = event.get("correctness_checks")
        hashes = event.get("reference_hashes")
        if not isinstance(counters, dict):
            errors.append("workload_completion counters must be an object")
            counters = {}
        if not isinstance(checks, dict):
            errors.append("workload_completion correctness_checks must be an object")
            checks = {}
        if not isinstance(hashes, dict):
            errors.append("workload_completion reference_hashes must be an object")
            hashes = {}
        for name in required_counters:
            value = counters.get(name)
            if type(value) is not int or value <= 0:
                errors.append(f"required direct work counter {name!r} is missing, non-integer, or zero")
        for name, expected in counter_expectations.items():
            if counters.get(name) != expected:
                errors.append(f"direct work counter {name!r} expected {expected!r}, observed {counters.get(name)!r}")
        for name in required_checks:
            if checks.get(name) is not True:
                errors.append(f"correctness barrier {name!r} did not pass")
        for name in required_hashes:
            value = hashes.get(name)
            if not isinstance(value, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", value):
                errors.append(f"required SHA-256 correctness hash {name!r} is missing or invalid")
        completion_result = {
            "counters": counters,
            "correctness_checks": checks,
            "reference_hashes": hashes,
        }

    if errors:
        return {"valid": False, "errors": errors}

    work_first_60 = sum(item["completed_work"] for item in normalized[:2])
    work_first_300 = sum(item["completed_work"] for item in normalized)
    result_metrics = {
        "warmup_duration_seconds": 300,
        "warmup_real_elapsed_seconds": warmup_wall_duration,
        "warmup_server_tick_delta": warmup_tick_delta,
        "warmup_server_ticks_per_real_second": (
            warmup_tick_delta / warmup_wall_duration
            if warmup_tick_delta is not None and warmup_wall_duration and warmup_wall_duration > 0
            else None
        ),
        "warmup_completed_work_first_60_seconds": work_first_60,
        "warmup_completed_work_first_300_seconds": work_first_300,
        "warmup_stabilized": 1 if stable else 0,
        "warmup_time_to_steady_state_seconds": stable["time_to_steady_state_seconds"] if stable else None,
        "warmup_stable_throughput_per_second": stable["stabilized_throughput_per_second"] if stable else None,
        "post_warmup_real_elapsed_seconds": post_wall_duration,
        "post_warmup_server_tick_delta": post_tick_delta,
        "post_warmup_server_ticks_per_real_second": (
            post_tick_delta / post_wall_duration
            if post_tick_delta is not None and post_wall_duration and post_wall_duration > 0
            else None
        ),
        "post_warmup_completed_work": post_metrics["completed_work"],
        "post_warmup_throughput_per_second": post_metrics["throughput_per_second"],
    }
    return {
        "valid": True,
        "errors": [],
        "metrics": result_metrics,
        "warmup": {
            "schema_version": 1,
            "stable_windows_required": required_streak,
            "stability_tolerance_fraction": tolerance,
            "windows": normalized,
            "stable": stable,
            "post_warmup_metrics": post_metrics,
            "steady_state_metrics": stable,
        },
        "workload_completion": completion_result,
        "runtime_config": runtime[0],
    }
