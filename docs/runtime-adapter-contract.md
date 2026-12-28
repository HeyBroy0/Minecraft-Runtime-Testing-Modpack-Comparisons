# Runtime adapter contract

## Scope and enforcement boundary

The server adapter accepts opt-in runtime requirements in a server configuration and scenario. It can apply candidate-specific TOML overlays, verify the observed worker setting from startup diagnostics, collect process/cgroup/thread measurements, and reject incomplete structured telemetry. It does not instrument Minecraft gameplay itself.

The bridge is a separately versioned in-server integration that must emit evidence from the actual pinned mod/game build. Do not fabricate events from /tick sprint, TPS/MSPT, force-load acknowledgements, block-placement messages, summon acknowledgements, or persisted region-file deltas.

## Candidate overlay schema

A configuration may include runtime_overlays, an array of overlay objects:

- mod_id, expected_version: exact Fabric metadata ID and version required in the extracted server pack.
- config_path: relative path under the server root; symlinks and traversal are rejected.
- worker_count: one of 1, 2, 3, or 4.
- worker_setting: key in settings whose value must equal worker_count.
- settings: TOML scalar assignments to merge at the top-level config table.
- overlay_file (recommended): repository-relative TOML template. The adapter parses it with tomllib and requires its values to match the declared settings.
- worker_verification_regex: startup diagnostic regex with a named workers capture group.
- worker_thread_prefix: OS thread-name prefix used for attribution when the runtime exposes it.

The helper verifies the exact mod ID/version before changing the candidate config. The adapter then requires a startup diagnostic whose worker count matches the requested setting. A changed file, JVM option, or OS thread count alone is not verification.

For the pinned campaign plans, C2ME uses config/c2me.toml with globalExecutorParallelism; Async uses config/async.toml with maxThreads. The campaign plan maps each workload and worker count to a template under configs/runtime-overlays/. It is declarative: the campaign orchestrator must select the matching object and pass it as the one-element configuration.runtime_overlays array for that observation.

## CPU preflight and attribution

When scenario.runtime_requirements.required_cpu_cores is set, the adapter requires readable cgroup-v2 CPU quota, effective cpuset, and process affinity. A finite quota must provide at least the requested cores; cpuset and affinity must also expose at least that many CPUs. An unlimited quota is acceptable only when cpuset and affinity are measurable. Missing cgroup data fails closed.

When require_per_thread_cpu is true, Linux /proc thread CPU counters are sampled at phase boundaries. Warm-up and post-warm-up deltas are kept separate. Candidate-specific prefixes are grouped by the mod ID. The campaign may name required_thread_pools; any required pool with zero measured post-warm-up CPU time invalidates the observation. Platforms without this procfs capability must not silently report zero or substitute process CPU totals.

## Structured telemetry protocol

The bridge writes one JSON event per console line, prefixed exactly with MCRT_TELEMETRY_V1 followed by a space and a JSON object.

All events have schema_version: 1. Required event types and fields:

### Warm-up window: exactly ten events

Example:

    {
      "schema_version": 1,
      "event_type": "warmup_window",
      "index": 0,
      "start_seconds": 0,
      "duration_seconds": 30,
      "monotonic_start_ns": 1000000000,
      "monotonic_end_ns": 31000000000,
      "server_tick_start": 0,
      "server_tick_end": 600,
      "completed_work": 120,
      "throughput_per_second": 4,
      "queue_depth_start": 8,
      "queue_depth_end": 6,
      "active_workers_peak": 3
    }

Indexes must be 0–9 and time ranges must be contiguous, beginning at 0. Each event must include `monotonic_start_ns` and `monotonic_end_ns` captured from `System.nanoTime()` in the server JVM (an arbitrary signed monotonic value; only differences and ordering are meaningful), plus nondecreasing `server_tick_start` and `server_tick_end` values from the global Minecraft server tick counter. The monotonic interval must measure approximately 30 real seconds (±1s), match `duration_seconds`, and be contiguous with adjacent windows within 100ms. All ten windows together must span 300 real seconds (±2s). `start_seconds` is relative to the first monotonic window start, not a count of game ticks. `completed_work` is a non-negative integer direct counter. If throughput_per_second is supplied, it must agree with completed work divided by duration. Queue depth must be supplied as a valid start/end pair or omitted for that window; steady state can then be labelled throughput-only if not every window in the streak has queue telemetry.

Steady state is the first three consecutive windows whose throughput range divided by the median is no greater than 0.05. If queue depths exist for all three windows, the last ending queue depth must not exceed the first starting queue depth. Failure to stabilize in five minutes is a measured outcome, not an excuse to shorten warm-up or silently invalidate a run.

### Post-warm-up measurement: exactly one event

Example:

    {
      "schema_version": 1,
      "event_type": "post_warmup",
      "duration_seconds": 120,
      "monotonic_start_ns": 301000000000,
      "monotonic_end_ns": 421000000000,
      "server_tick_start": 6000,
      "server_tick_end": 8400,
      "completed_work": 4800,
      "throughput_per_second": 40
    }

The post-warm-up event must also include `monotonic_start_ns`, `monotonic_end_ns`, `server_tick_start`, and `server_tick_end`. Its measured monotonic duration must be approximately 120 real seconds (±2s) and must not overlap warm-up. It is separate from the ten warm-up windows and is measured in the same server process on an equivalent fresh work slice. The adapter independently times the collection phase with a host monotonic clock and rejects early completion or inconsistent throughput.

The adapter reports real elapsed seconds and Minecraft server tick deltas/rates as separate metrics. Never substitute tick count or nominal 20 TPS for wall-clock duration. In Minecraft, nominal game time advances by ticks, but a busy server may complete fewer ticks per real second; this slowdown is part of the measured outcome.

### Workload completion and correctness barrier: exactly one event

Example:

    {
      "schema_version": 1,
      "event_type": "workload_completion",
      "counters": {
        "completed_work_items": 120
      },
      "correctness_checks": {
        "no_missing_or_duplicate_work": true,
        "final_state_matches_reference": true
      },
      "reference_hashes": {
        "final_state_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
      }
    }

Every workload must declare non-empty required_counters, required_correctness_checks, and required_hashes. Required counters must be positive integers, required checks must be exactly true, and hashes must be 64-character SHA-256 hex. Any required counter expectation must match exactly. The adapter generates the fourth runtime_config event from the verified startup worker diagnostic; the bridge must not supply or override it.

## Workload-specific evidence requirements

The CPU scaling campaign plan declares candidate-specific contracts.

- C2ME cold chunk generation: requested and completed chunk count (225), exact coordinate-set equality, completion status for all targets, proof measurement coordinates were empty in the restored snapshot, generation manifest hash, and world-loadability after clean shutdown. Force-loading or region-table occupancy is not a completion counter.
- Async entity AI/pathfinding: direct completed AI decisions and path steps, exact fixture and navigation assertions, no duplicate/missing actions, final entity state hash/envelope, and verified maxThreads.
- Async random ticks: direct eligible block-state transition count, fixed initial-state hash/seed/random tick speed, reset proof, and final state hash within the predeclared correctness envelope. This scenario stays separate from Async entity AI.
- Redstone: direct observer activation counter, scheduled-vs-observed activation equality, final fixture state check/hash. Setup acknowledgement for observer placement is fixture validation only.
- ScalableLux: separate lighting-transition counter and final light-state hash. Never merge lighting outcomes with general region or dimension ticking.

These contracts specify the required evidence; they do not provide the Minecraft mixins, commands, or hooks that produce it. Until that pinned bridge exists and has exact-pack integration tests, these workload campaigns remain blocked.

## Runtime metadata

The adapter records host/platform and CPU identity, logical CPU count, process affinity, physical memory when available, Java executable/version/command line (with sensitive arguments redacted), server root/start command, Fabric mod IDs/versions/JAR checksums, and overlay hashes/settings. An unreadable mod directory is recorded as a metadata error; campaigns requiring exact-version metadata must reject it.

## Test and release gates

Before any campaign dispatch:

1. Test every overlay against the exact pinned server-pack JAR and assert the effective worker diagnostic for all four counts.
2. Run one-observation smoke tests for each workload, candidate, and worker count; inspect raw structured events, direct counters, barriers, hashes, worker diagnostics, cgroup preflight, thread CPU attribution, and artifacts.
3. Run the complete Python suite and repository validation workflow.
4. Confirm compatibility of every mod with Minecraft 26.3/Fabric and pin exact artifact checksums. Fabrolia remains blocked unless a 26.3 release is verified.
5. Preserve the parent/legal guardian EULA and Microsoft Services Agreement approval gate in the manual benchmark workflow. CI success does not constitute runtime approval.

No benchmark workflow is to be dispatched until every technical and approval gate is positively verified.
