# Warm-up and post-warm-up measurement protocol

## Purpose

Measure two different effects without conflating them:

1. **Warm-up kinetics:** how quickly a configuration reaches stable useful-work throughput after a cold server process starts.
2. **Post-warm-up performance:** how much work the same process completes after the controlled warm-up exposure.

Server-ready time, world-ready time, and warm-up convergence are separate measurements. A server-ready log line is not proof that mod worker pools or JIT-compiled workload paths are warm.

## Fixed per-observation sequence

Every configuration observation starts from the same clean server/world fixture and uses a fresh server process.

1. Launch server and record process start, mod initialization, server-ready, and world-ready timestamps.
2. Start the workload as soon as the world-ready barrier and fixture checks pass. Do not add an arbitrary idle wait.
3. Run a **fixed 300-second warm-up exposure**. Continue the workload for all 300 seconds even if stability is detected earlier; this keeps first-minute and first-five-minute work directly comparable.
4. Emit ten contiguous 30-second windows. Each window records start/duration, completed useful work, throughput, queue depth at both ends where available, active-worker peak, and work-check status.
5. Analyze the first point at which three consecutive contiguous windows have a throughput range divided by their median of at most 5%. If queue telemetry is available, the final queue depth must not exceed the first queue depth in that three-window streak. Record the end of the third window as time-to-steady-state.
6. After the 300-second exposure, measure a separate fixed **120-second post-warm-up window** in the same process and on a fresh, equivalent work slice. Label it steady-state only when warm-up convergence passed. Otherwise retain it as post-warm-up, not steady-state.
7. Save/shutdown and perform final state, work-count, and persistence validation.

A run that does not stabilize within 300 seconds is retained and reported as not stabilized. Missing queue data must be labelled throughput-only convergence; it must not be presented as a fully queue-verified steady state.

## Result schema

Each run may include:

- `warmup.schema_version = 1`
- `warmup.stable_windows_required` (default 3)
- `warmup.stability_tolerance_fraction` (default 0.05)
- `warmup.windows[]`, each containing:
  - `start_seconds`, `duration_seconds`
  - `completed_work` or `throughput_per_second`
  - optional `queue_depth_start`, `queue_depth_end`
  - optional `active_workers_peak`
- `warmup.steady_state_metrics` when the convergence rule passes
- `warmup.post_warmup_metrics` for the fixed 120-second window, whether or not convergence passes

The analyzer derives the first-60-second and first-300-second work totals, warm-up stabilization status/time, and stable-window throughput. These values join the standard paired-block comparison as per-run metrics. The Markdown report separately displays per-configuration warm-up counts and medians.

## Workload isolation

Warm-up must execute representative work, not an idle delay. It must also avoid making the later measured slice cheaper or different:

- **C2ME:** use disjoint, previously empty chunk coordinate batches for each 30-second window and for the post-warm-up slice. Keep seed, biome/structure settings, chunk status target, and coordinate difficulty matched. A direct completed-chunk counter plus coordinate/status manifest is required. A force-load acknowledgement or region-file slot delta is not generation throughput.
- **Async entity AI:** keep a stable population and behavior fixture across windows, with a direct completed AI-action/path-step counter. If entities evolve, reset them deterministically between windows or use balanced duplicate fixtures; summon acknowledgements alone are insufficient.
- **Async random ticks:** use independently resettable plots with known eligible block states and deterministic state-transition hashes. Do not reuse already-mutated plots without restoring the same snapshot.
- **Worldthreader/Fabrolia:** keep the same per-dimension/per-island fixture and concurrency-domain manifest throughout warm-up. Verify actual parallel task overlap and direct completed work.

A fresh process per observation preserves comparable cold-start/JIT behavior. Do not restart the process between warm-up and post-warm-up measurement; that would discard the state being measured.

## Interpretation

Report startup-to-world-ready, time-to-steady-state, work in the first 60 seconds, work in the first 300 seconds, and post-warm-up throughput separately. The first-minute/five-minute totals answer “how productive is the initial period?”; time-to-steady-state answers “how quickly does it settle?”; post-warm-up performance answers “what does it sustain after warming?”

The server adapter now collects the versioned `MCRT_TELEMETRY_V1` protocol: ten contiguous 30-second warm-up windows, a separately timed 120-second post-warm-up interval, runtime worker verification, required direct counters, correctness barriers, and SHA-256 manifests. It rejects missing or malformed records and records warm-up and post-warm-up process/cgroup/thread CPU separately. **This is an adapter-side collector, not a gameplay instrumentation implementation.** No checked-in in-server bridge currently emits the required events or performs the chunk/AI/random-tick/redstone correctness barriers. Full runtime campaigns remain blocked until a version-pinned bridge, exact-pack integration tests, and one-observation smoke tests prove those records are genuine.
