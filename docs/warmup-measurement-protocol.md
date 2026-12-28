# Warm-up and post-warm-up measurement protocol

## Purpose

Measure two separate outcomes:

1. **Warm-up kinetics:** time required to reach stable useful-work throughput after a cold process starts.
2. **Post-warm-up performance:** useful work completed by the same process after a controlled warm-up exposure.

Server-ready, world-ready, and warm-up convergence timestamps are distinct. A ready log line does not prove that a mod's worker pools or JIT-compiled workload paths are warm.

## Per-observation sequence

Every observation starts from a clean equivalent fixture and a fresh server process.

1. Launch the server; record process start, mod initialization, server-ready, and world-ready timestamps.
2. Start representative workload after the world-ready barrier and fixture checks; do not add arbitrary idle sleep.
3. Run a fixed **300-second warm-up**, regardless of early stability.
4. Record ten contiguous **30-second wall-clock windows**, each with server-process monotonic start/end nanoseconds, the global Minecraft server tick counter at both boundaries, completed work/throughput, optional queue depth, active-worker peak, and work-check status.
5. Detect the first three consecutive windows with throughput range/median at most **5%**. When queue samples exist, ending queue depth must not exceed starting depth. Record the end of the third window as time-to-steady-state.
6. Measure a separate **120-second post-warm-up** interval in the same process using a fresh equivalent work slice. Label it steady-state only if convergence passed.
7. Save/shutdown and validate final state, work count, and persistence.

A run that does not stabilize in 300 seconds is retained as not stabilized. If queue data is unavailable, label convergence throughput-only. Wall-clock time is the denominator for throughput and phase duration; Minecraft tick counts are recorded separately as simulated-time progress. A lagging server therefore performs fewer ticks during the same real 30 seconds rather than receiving extra wall time.

## Event contract

The adapter accepts the versioned MCRT_TELEMETRY_V1 stream. Warm-up and post-warm-up events must carry `monotonic_start_ns` / `monotonic_end_ns` from the server JVM's `System.nanoTime()` clock and `server_tick_start` / `server_tick_end` from Minecraft's global server tick counter. The adapter independently checks elapsed wall time with Python's monotonic clock. Runtime bridge events include warm-up windows, post-warm-up results, and workload completion; adapter-generated runtime records include configuration metadata.

The adapter validates the schema and rejects missing/malformed windows, direct counters, correctness barriers, hashes, worker verification, or post-warm-up records. It does **not** invent gameplay telemetry. A pinned in-server bridge must emit genuine, workload-specific measurements.

## Workload isolation

- **C2ME:** use disjoint empty target coordinates per warm-up window and post-warm-up slice. Require direct completed-chunk counts, coordinate/status manifest, and final world hash.
- **Async entity AI:** keep equivalent population/behavior fixtures; require direct AI decision/path-step counters and deterministic state validation.
- **Async random ticks:** reset independent plots with known eligible states; require direct transition counts and state hashes.
- **Worldthreader/Fabrolia:** hold dimension/island manifests constant; verify actual worker overlap and completed work.

Do not reuse mutated work or restart between warm-up and post-warm-up. A fresh process per observation preserves comparable cold-start/JIT behavior.

## Interpretation

Report world-ready time, first-60-second work, first-300-second work, time-to-steady-state, post-warm-up throughput, monotonic wall seconds, and Minecraft server ticks per wall second separately. They answer different questions.

**Status:** adapter collection/validation and the fixed timing contract are implemented on PR #11. Required game-side emitters and workload correctness bridges are incomplete. No multithreaded campaign has validated these events against a live Minecraft server. See [campaign plan](../configs/cpu-scaling-campaign-plan.json) and [current status](../summary.md).
