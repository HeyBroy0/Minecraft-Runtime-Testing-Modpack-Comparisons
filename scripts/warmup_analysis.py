"""Analysis helpers for explicitly measured warm-up windows.

Each adapter observation may include a warmup object with 30-second
windows. The warm-up protocol uses a fixed five-minute exposure, even when
stability is detected earlier, so first-minute and first-five-minute work
remain comparable across configurations.
"""
from collections import defaultdict
import math
import statistics


def _finite(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def analyze_warmup_run(warmup):
    """Validate one warm-up payload and derive convergence/work metrics."""
    if not isinstance(warmup, dict):
        return {"status": "not_instrumented", "errors": ["warmup object is missing"]}
    if warmup.get("schema_version") != 1:
        return {"status": "invalid_telemetry", "errors": ["warmup.schema_version must equal 1"]}
    windows = warmup.get("windows")
    if not isinstance(windows, list) or not windows:
        return {"status": "invalid_telemetry", "errors": ["warmup.windows must be a non-empty array"]}

    required_streak = warmup.get("stable_windows_required", 3)
    tolerance = warmup.get("stability_tolerance_fraction", 0.05)
    if (
        type(required_streak) is not int or required_streak < 2 or required_streak > 20
        or not _finite(tolerance) or tolerance <= 0 or tolerance > 1
    ):
        return {"status": "invalid_telemetry", "errors": ["invalid stability settings"]}

    normalized = []
    errors = []
    previous_end = None
    for index, raw in enumerate(windows):
        if not isinstance(raw, dict):
            errors.append(f"window {index} is not an object")
            continue
        start = raw.get("start_seconds")
        duration = raw.get("duration_seconds")
        completed = raw.get("completed_work")
        rate = raw.get("throughput_per_second")
        if not _finite(start) or start < 0 or not _finite(duration) or duration <= 0:
            errors.append(f"window {index} has invalid start/duration")
            continue
        if completed is not None and (not _finite(completed) or completed < 0):
            errors.append(f"window {index} has invalid completed_work")
            continue
        if rate is not None and (not _finite(rate) or rate < 0):
            errors.append(f"window {index} has invalid throughput_per_second")
            continue
        if completed is None and rate is None:
            errors.append(f"window {index} has neither completed_work nor throughput_per_second")
            continue
        end = float(start) + float(duration)
        if previous_end is not None and abs(float(start) - previous_end) > 0.01:
            errors.append(f"window {index} is not contiguous with the previous window")
        previous_end = end
        effective_rate = float(rate) if rate is not None else float(completed) / float(duration)
        effective_work = float(completed) if completed is not None else effective_rate * float(duration)
        queue_start = raw.get("queue_depth_start")
        queue_end = raw.get("queue_depth_end")
        queue_present = queue_start is not None or queue_end is not None
        if queue_present and (
            not _finite(queue_start) or queue_start < 0
            or not _finite(queue_end) or queue_end < 0
        ):
            errors.append(f"window {index} has incomplete or invalid queue-depth telemetry")
            continue
        active = raw.get("active_workers_peak")
        if active is not None and (type(active) is not int or active < 0):
            errors.append(f"window {index} has invalid active_workers_peak")
            continue
        normalized.append({
            "start": float(start),
            "end": end,
            "duration": float(duration),
            "rate": effective_rate,
            "work": effective_work,
            "queue_start": float(queue_start) if queue_present else None,
            "queue_end": float(queue_end) if queue_present else None,
            "active_workers_peak": active,
        })

    if errors or len(normalized) != len(windows):
        return {"status": "invalid_telemetry", "errors": errors}

    stable = None
    for index in range(0, len(normalized) - required_streak + 1):
        streak = normalized[index:index + required_streak]
        if any(
            abs(streak[i]["start"] - streak[i - 1]["end"]) > 0.01
            for i in range(1, len(streak))
        ):
            continue
        rates = [item["rate"] for item in streak]
        center = statistics.median(rates)
        if center <= 0 or (max(rates) - min(rates)) / center > tolerance:
            continue
        queue_measured = all(
            item["queue_start"] is not None and item["queue_end"] is not None
            for item in streak
        )
        if queue_measured and streak[-1]["queue_end"] > streak[0]["queue_start"]:
            continue
        stable = {
            "time_seconds": streak[-1]["end"],
            "throughput_per_second": center,
            "queue_depth_checked": queue_measured,
            "window_indexes": list(range(index, index + required_streak)),
        }
        break

    def work_covered_by(target_seconds):
        selected = [item for item in normalized if item["end"] <= target_seconds + 0.01]
        if not selected or abs(selected[0]["start"]) > 0.01:
            return None
        cursor = 0.0
        total = 0.0
        for item in selected:
            if abs(item["start"] - cursor) > 0.01:
                return None
            total += item["work"]
            cursor = item["end"]
        return total if cursor >= target_seconds - 0.01 else None

    return {
        "status": "stabilized" if stable else "not_stabilized",
        "window_count": len(normalized),
        "warmup_duration_seconds": normalized[-1]["end"],
        "work_first_60_seconds": work_covered_by(60.0),
        "work_first_300_seconds": work_covered_by(300.0),
        "stable": stable,
        "queue_depth_checked": bool(stable and stable["queue_depth_checked"]),
        "errors": [],
    }


def derive_warmup_metrics(warmup):
    """Return finite scalar metrics to merge into standard paired analysis."""
    parsed = analyze_warmup_run(warmup)
    metrics = {}
    if parsed.get("work_first_60_seconds") is not None:
        metrics["warmup_completed_work_first_60_seconds"] = parsed["work_first_60_seconds"]
    if parsed.get("work_first_300_seconds") is not None:
        metrics["warmup_completed_work_first_300_seconds"] = parsed["work_first_300_seconds"]
    stable = parsed.get("stable")
    if stable:
        metrics["warmup_stabilized"] = 1.0
        metrics["warmup_time_to_steady_state_seconds"] = stable["time_seconds"]
        metrics["warmup_stable_throughput_per_second"] = stable["throughput_per_second"]
    elif parsed.get("status") == "not_stabilized":
        metrics["warmup_stabilized"] = 0.0
    if isinstance(warmup, dict) and parsed.get("status") in {"stabilized", "not_stabilized"}:
        post_warmup = warmup.get("post_warmup_metrics")
        if isinstance(post_warmup, dict):
            for name, value in post_warmup.items():
                if isinstance(name, str) and name and _finite(value) and value >= 0:
                    metrics[f"post_warmup_{name}"] = float(value)
        steady = warmup.get("steady_state_metrics")
        if isinstance(steady, dict) and parsed.get("status") == "stabilized":
            for name, value in steady.items():
                if isinstance(name, str) and name and _finite(value) and value >= 0:
                    metrics[f"steady_state_{name}"] = float(value)
    return metrics


def summarize_warmup(rows):
    """Summarize warm-up convergence for each configuration without pooling runs."""
    grouped = defaultdict(list)
    for row in rows:
        config = str(row.get("config_id") or "unknown")
        grouped[config].append(row)

    by_configuration = {}
    for config, attempts in sorted(grouped.items()):
        parsed_runs = []
        not_instrumented = 0
        invalid = 0
        for row in attempts:
            if row.get("valid", True) is not True:
                invalid += 1
                continue
            parsed = analyze_warmup_run(row.get("warmup"))
            if parsed["status"] == "not_instrumented":
                not_instrumented += 1
            elif parsed["status"] == "invalid_telemetry":
                invalid += 1
            else:
                parsed_runs.append(parsed)

        def median_of(field):
            values = [
                item[field] for item in parsed_runs
                if _finite(item.get(field))
            ]
            return statistics.median(values) if values else None

        stable_times = [
            item["stable"]["time_seconds"] for item in parsed_runs if item.get("stable")
        ]
        by_configuration[config] = {
            "attempted_runs": len(attempts),
            "instrumented_runs": len(parsed_runs),
            "stabilized_runs": sum(item["status"] == "stabilized" for item in parsed_runs),
            "not_stabilized_runs": sum(item["status"] == "not_stabilized" for item in parsed_runs),
            "not_instrumented_runs": not_instrumented,
            "invalid_warmup_telemetry_runs": invalid,
            "queue_depth_checked_runs": sum(item.get("queue_depth_checked", False) for item in parsed_runs),
            "median_time_to_steady_state_seconds": statistics.median(stable_times) if stable_times else None,
            "median_work_first_60_seconds": median_of("work_first_60_seconds"),
            "median_work_first_300_seconds": median_of("work_first_300_seconds"),
            "median_warmup_duration_seconds": median_of("warmup_duration_seconds"),
        }

    return {
        "schema_version": 1,
        "stability_rule": "Three consecutive contiguous windows with throughput range/median <= tolerance; if queue depth is measured, its final value must not exceed its initial value.",
        "by_configuration": by_configuration,
    }
