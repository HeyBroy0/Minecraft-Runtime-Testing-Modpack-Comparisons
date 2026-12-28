# Multithreaded workload and CPU-scaling protocol

> This defines the next benchmark family. It is a design and candidate matrix, not evidence that these campaigns have run.

## CPU allocation: distinguish worker count from vCPU count

The standard GitHub-hosted `ubuntu-24.04` runner exposes four vCPUs, 16 GB RAM, and 14 GB SSD. It is not a one-thread VM, but it is not a genuine 8- or 16-vCPU machine either. On this runner, settings 1, 2, and 4 are valid CPU-backed scaling points; 8 and 16 are explicitly labelled oversubscription tests.

Use the requested worker settings **1, 2, 4, 8, and 16**. Prefer 16 over 12 so the matrix is easy to compare with a 16-vCPU host. Each benchmark campaign must pin an exact runner label / image and record the hardware fingerprint. Before each observation, require both the effective cgroup cpuset count and CPU quota to be at least the intended vCPU allocation. Capture them at benchmark start and end; fail the observation and quarantine the block if they change. Do not silently fall back to a smaller runner. One job uses one runner at a time, and all arms in a paired block use the same runner class.

For a true 8- or 16-vCPU allocation, use an appropriately sized GitHub larger runner and enforce the preflight gate. A 4-vCPU runner with a 16-thread pool is useful as a contention/oversubscription stress test, but it is not evidence of 16-core scaling. Record pool size, effective pool threads, cpuset, quota, CPU pressure, throttled periods/time, and process/thread CPU separately. A pool setting is not the same as an OS CPU allocation, and peak thread count is not active worker count.

## Candidate workloads and factors

### 1. C2ME — chunk generation, persistence, and reload

Pin the exact Minecraft 26.3 C2ME build and its complete config. The current 26.3 candidate is an alpha build, so treat it as experimental and require clean correctness/crash checks before performance interpretation.

Do not combine generation and persistence into one number. Use three separate phases with identical seeded world snapshots per observation:

1. **Cold generation:** restore a clean snapshot with a fixed set of empty target coordinates. Generate each target exactly once. Wait for an explicit completion barrier that verifies every target chunk reaches the required completed status and records the complete coordinate set/hash. Report completed chunks/second, CPU-seconds per completed chunk, queue wait/backlog, and tick impact. A force-load acknowledgement alone is not chunk completion.
2. **Persistence:** start only after the generation barrier. Issue a save/flush and wait for a positive save-completion / I/O-quiescence barrier. Report persistence wall time, bytes written, dirty chunks flushed, and CPU-seconds per persisted chunk. No new generation should occur during this phase.
3. **Warm reload/read:** restart from the persisted snapshot and measure load/deserialization separately, with the same coordinate/status checks.

A continuous-generation stress test may be added separately, but it must use fresh disjoint coordinates or a fresh restored snapshot for each observation. Reusing already-generated regions mostly measures cached access and changes the work. Set C2ME's worker parallelism to 1/2/4/8/16 where the pinned build exposes a supported setting; verify the effective pool size at runtime. A direct completed-chunk counter and coordinate manifest are release blockers for a throughput claim.

### 2. Async — entity AI and random ticks (separate scenarios)

Pin the target Async build/config and record its `maxThreads` setting and effective worker count.

- **Entity AI:** spawn the same entity count/types at deterministic coordinates, use the same AI goals/pathfinding environment, and measure AI decision/path-step completion plus per-tick CPU. Verify entity count, initial state, and a defined end-state or action count; summon acknowledgements alone are insufficient.
- **Random ticks:** use a fixed seed, fixed chunk/section area, explicit randomTickSpeed, and identical eligible block states. Toggle only Async's random-tick feature. Verify expected state transitions or a deterministic count/hash of changed eligible blocks. Treat this mode as experimental and correctness-sensitive.

Do not combine entity AI and random ticks into one headline metric; they have different scheduling and correctness properties.

### 3. Worldthreader — mixed work across dimensions

Worldthreader parallelizes dimension ticks and synchronizes dimension progression at a barrier. Use 1, 2, and 3 loaded dimensions (Overworld, Nether, End), with matched per-dimension workloads combining entities/AI, block entities, scheduled ticks/redstone, and random ticks. Keep each dimension's work calibrated and report both aggregate server tick duration and per-dimension work/time where telemetry permits. Add explicit cross-dimension portal/teleport and shared command/scoreboard correctness checks. Inter-dimensional command ordering can differ from same-dimension ordering; include correctness assertions rather than assuming vanilla cross-dimension ordering.

This candidate's primary concurrency factor is the number of concurrently ticking dimensions; do not fabricate a worker-count setting if the selected build does not expose one. Use the same verified vCPU allocations for the 1/2/4/8/16 resource envelope and record whether available dimension tasks actually saturate it.

### 4. Fabrolia — multiple islands in one dimension, then cross-dimension

Fabrolia's concurrency unit is a spatially separated island/region, not an entire dimension. First test 1, 2, 4, and 8 independently loaded islands in the same dimension; keep islands far enough apart that region grouping cannot merge them. Give each island an identical mixed workload and report per-island TPS/MSPT, worker CPU, queue delay, and total completed useful work. Then run a separate cross-dimension experiment with matched island counts per dimension and the cross-dimension coupling option recorded. This distinguishes intra-dimension region scheduling from dimension-level parallelism.

Where the mod exposes `regionWorkerCount` / helper-pool settings, pin and report each separately; do not assume a single thread-count knob controls every pool. Include redstone/item-order and entity-interaction correctness checks because parallel islands can alter scheduling boundaries.

### 5. Adjacent candidates

- **ScalableLux:** a lighting-engine candidate, not a general entity/world tick scheduler. Test dense light changes and concurrent chunk-generation/lighting as separate workloads; verify light propagation completes and final light-state hashes match.
- **Threadcore:** watchlist only until a current 26.3 Fabric server build is verified. Do not add it to a main campaign based on older release compatibility.
- **Folia:** a separate Paper-derived server platform, not a Fabric mod to be inserted into these modpack matrices. Consider only as a separately versioned platform comparison after the Fabric matrix is stable.

Do not stack Async, Worldthreader, Fabrolia, Threadcore, or other overlapping parallel-tick systems in the first pass. Compare each candidate standalone against the same baseline; test combinations only after independent correctness and performance results show a justified interaction.

## Measurements common to every case

- Main server thread CPU time and p50/p95/p99 tick duration.
- Per-worker/thread CPU seconds, worker pool active/queued counts, queue wait and completed tasks.
- Total process-tree CPU time / effective cores; cgroup cpuset and quota; throttling and CPU pressure.
- Memory current/peak, GC pauses/allocation, JIT compilation, context switches, page faults, I/O and RSS.
- Direct completed-work throughput and work-equivalence signatures, not just setup acknowledgements.
- Record every configured thread cap and the observed number of active workers; peak thread count alone does not measure parallel utilization.

Use lightweight OS per-thread CPU counters as the primary accounting where available, and JFR thread CPU/method samples for a diagnostic subset only. JFR sampling is not exact CPU accounting and can perturb timings; keep it out of the primary comparison run.

## Schedule and interpretation

For each candidate/workload, run randomized paired blocks with one observation per setting. Use at least eight blocks for inferential reporting; more are preferable for stable p95 and correlation estimates. Analyze a preselected primary outcome, block-order drift, run position, block autocorrelation, work equivalence and host-resource telemetry using the rules in [benchmark-analysis.md](benchmark-analysis.md). The randomized block is the statistical unit.

Report speedup against the one-worker baseline, parallel efficiency (speedup divided by worker count), main-thread CPU share, total useful throughput, and oversubscription cost. The target is more completed useful work with lower main-thread pressure—not the largest worker count.

## Status

The CPU matrix and candidate designs are recorded. PR #11 implements cgroup quota/effective-cpuset/process-affinity preflight, Linux per-thread CPU accounting, exact mod/version checks, C2ME/Async overlays for 1–4 workers, and effective worker-count verification. These are adapter/config/CI capabilities, not a completed campaign. No 1/2/4/8/16 multithreaded mod campaign has been dispatched. The standard runner has four vCPUs; 8/16 settings are oversubscription tests unless a larger runner is provisioned and verified. Direct chunk completion/persistence, AI action, random-tick transition, and redstone pulse counters still need exact-version in-server emitters and correctness hashes.


The follow-on [parallel campaign plan](../configs/parallel-mod-campaign-plan.json) adds vanilla comparison arms and the requested C2ME, Async, Worldthreader, and ScalableLux workload families. It remains blocked pending exact-version in-server instrumentation and live smoke tests. See [campaign rollout](parallel-campaign-rollout.md).
