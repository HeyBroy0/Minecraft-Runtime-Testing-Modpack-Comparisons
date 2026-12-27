# Project Progress and Benchmark Design Summary

**Status date:** 2026-12-26  
**Canonical branch:** main  
**Integrated development:** PR #2, squash-merged as 57e9ad824accab0cd2239f9f7fe7528661cfc66e

## Executive summary

The repository has evolved from a narrow Minecraft server tick-speed comparison into a reproducible, multi-workload benchmark harness. The current design separates workload setup from timed execution, launches isolated server processes for observations, randomizes paired runs, reports run-to-run variation, and preserves raw measurements for later analysis.

The latest integration adds process-tree resource telemetry, work-throughput measures, optional Java Flight Recorder diagnostics, persisted terrain-chunk accounting, and a controlled experiment to compare longer sprint lengths with more independent randomized blocks.

The new reliability-study workflow and telemetry are implemented and validated by CI. **The 108-run tick-length/block-count study has not yet been executed.** Its results are pending.

## Progress and current capabilities

### 1. Benchmark workloads

Four dedicated-server workloads are supported:

- **Tick sprint:** a controlled synthetic tick workload.
- **Entity AI:** a persistent villager population intended to exercise entity behavior and AI.
- **Redstone clock:** observer-based redstone activity.
- **Chunk generation:** a force-loaded chunk area followed by the benchmark sprint.

Workloads can be selected individually, as a comma-separated set, or together. Each observation uses a fresh server process and isolated prepared server/world state. Workload and configuration order are randomized within blocks to reduce systematic order effects.

These are dedicated-server tests. They do not measure real-player client networking, latency, or bandwidth; that requires a separate protocol-aware client harness.

### 2. Measurement and reporting

The harness preserves integer TPS from server output, derives MSPT as 1000 / TPS, and retains the server's original rounded MSPT string separately. Displaying additional decimal places is a formatting choice, not evidence of equivalent instrument accuracy.

Per-run timing distinguishes server startup, workload setup, benchmark-command elapsed time, and full runner/process duration. Existing analysis reports per-configuration median, mean, sample standard deviation, median absolute deviation (MAD), minimum, maximum, and paired block-level comparisons. Runner timing reports mean and P90 duration estimates for planning workflow timeout headroom.

### 3. New process and work-volume telemetry

During the benchmark interval, the adapter captures Linux process-tree counters for the server process and its live descendants. Available measurements include:

- CPU-seconds and synthetic ticks per CPU-second;
- synthetic ticks per wall-second and approximate CPU utilization;
- peak RSS and thread count;
- minor and major page-fault deltas;
- voluntary and involuntary context-switch deltas;
- process read/write byte deltas.

Setup CPU cost is recorded separately from benchmark-interval CPU cost. The previous full-process measurements remain distinct from timed-interval measurements. Unsupported or unavailable operating-system counters are omitted rather than invented. Memory/thread peaks are sampled, so very brief spikes can be missed.

The benchmark also distinguishes measured work from workload-exposure proxies:

- Requested/completed synthetic ticks are the common comparable work unit for sprint-based runs.
- Entity-ticks (entity count × requested ticks) and observer-block-ticks (observer count × requested ticks) describe nominal workload exposure; they are **not** direct counts of AI decisions or redstone updates.
- Chunk-generation requests are reported separately from newly persisted terrain chunks. The persisted count is based on Anvil terrain-region location tables before the benchmark and after clean shutdown. It is a persisted-chunk delta, not a live in-memory chunk-generation event counter or a guarantee that every counted chunk was generated during the timed interval.

Therefore, “how much work was done in the same time” should be answered with the relevant work unit and throughput, while keeping proxy counts clearly labelled.

### 4. Optional profiling

The dedicated-server benchmark and reliability study support optional Java Flight Recorder (JFR) recordings. JFR is disabled by default. Use it in a separate diagnostic pass to investigate CPU samples, garbage collection, allocation, thread activity, and contention.

Detailed profiling can change runtime behavior. Do not mix profiled and unprofiled measurements in the primary performance comparison. If comparing profiles across configurations, use the same JFR settings and workload conditions for every configuration, and interpret the result as diagnostic rather than uninstrumented throughput.

A per-tick latency distribution (p50/p95/p99/maximum and long-tick counts) remains a future instrumentation improvement; process telemetry and JFR do not substitute for a dedicated tick-time histogram.

## Historical benchmark campaigns

Two earlier multi-workload campaigns each completed 36/36 valid observations (three configurations × four workloads × three blocks):

- [Baseline vs Lithium vs Gluon — Actions run 52021082895](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52021082895)
- [Baseline vs server optimization suite vs Gluon — Actions run 52021085575](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52021085575)

Paired derived-MSPT median percentage changes from those campaigns are recorded in [the detailed multi-workload results](docs/benchmark-results-2026-12-26-multi-workload.md). Negative values indicate lower derived MSPT (faster) relative to the named comparator.

The campaigns used different host CPU models (AMD EPYC 9V74 and Intel Xeon Platinum 8573C). Compare candidates against their own campaign baseline; do not compare absolute performance numbers across those different hosts. Three blocks per workload are preliminary evidence, not a definitive ranking. Entity-AI results showed notable variability.

## Reliability design: sprint length versus independent blocks

The manual workflow is .github/workflows/reliability-study.yml. It builds matched server packs using the repository's pinned build configurations and retains the parent/legal-guardian EULA approval gate.

Default design:

- Three sprint lengths: 10,000, 25,000, and 50,000 synthetic ticks.
- Twelve randomized paired blocks.
- Three configurations per block: baseline and two candidates.
- **108 isolated server-process runs** in total (3 sprint lengths × 12 blocks × 3 configurations).

The experiment separates two questions:

1. **Effect of longer sprints:** compare tick lengths while holding paired-block count fixed.
2. **Effect of more independent blocks:** hold sprint length fixed and compare progressively larger prefixes of randomized blocks.

The analysis reports paired-effect median, sample standard deviation and MAD, bootstrap 95% interval width, percentage change in interval width against the designated reference, within-configuration MSPT coefficient of variation, estimate convergence, run wall time, and synthetic ticks per CPU-second. Bootstrap intervals are omitted below three paired observations and are approximate at small sample sizes; they are not, by themselves, a significance test.

### Statistical principles

- **The block is the independent repetition unit.** Thousands of ticks within one server process are correlated observations, not thousands of independent samples.
- **Longer runs and more blocks solve different problems.** Longer sprints can reduce fixed setup/timer overhead as a fraction of measured time and can improve per-run throughput estimates. More randomized blocks provide more independent observations of run-to-run variability and are generally the stronger way to estimate repeatability.
- **Pair within blocks.** Candidate and baseline observations should share workload conditions and block pairing; compute paired effects before summarizing differences.
- **Randomize execution order.** This reduces systematic bias from host load, thermal state, cache state, and time-dependent runner conditions.
- **Keep workloads separate.** Do not pool unlike workloads into one performance score unless a justified weighting model is explicitly defined.
- **Report distributions, not just averages.** Include median, mean, sample SD, MAD, min/max, paired effects, and per-block observations.
- **Separate precision from accuracy.** Narrow intervals and low variability indicate repeatability under the tested setup; they do not prove that the workload represents every real server.
- **Preserve raw data and provenance.** Keep raw observations, schedules, configuration/build manifests, host context, and analysis outputs so results can be audited and recomputed.
- **Control instrumentation overhead.** Keep JFR off for primary comparisons; apply identical diagnostic settings in separate profiling passes.
- **Do not overclaim workload work counts.** Distinguish actual counters from nominal exposure proxies and persisted-state deltas.

### How to interpret the experiment

The experiment is designed to measure how much each method improves repeatability on these specific workloads and runners. It does not assume in advance that a longer sprint is equivalent to additional blocks, or that either always wins.

For each comparison, inspect paired-effect interval width and SD/MAD alongside wall time and CPU throughput. A longer sprint that barely narrows uncertainty but takes substantially longer may be a poor use of benchmark budget. Additional blocks that materially narrow uncertainty provide stronger evidence about between-run variation, but cost more full server launches. Choose the preferred design from the observed precision-versus-cost curve.

## Reproducibility, safety, and execution constraints

- The build workflow pins Minecraft/server/mod inputs and records build provenance.
- The parent/legal-guardian EULA approval gate remains required for server-pack builds.
- Benchmark observations use isolated server processes and randomized schedules.
- Artifacts preserve measurements and diagnostics; do not publish server packs/worlds as benchmark artifacts.
- GitHub-hosted runners are shared infrastructure. Host model and runner conditions must be recorded, and cross-host absolute comparisons require caution.
- Workflow duration projections are planning estimates, not guarantees.

## Next steps

1. Run the default 108-observation reliability study with JFR disabled.
2. Inspect reliability-analysis.md and raw JSON for uncertainty-versus-cost curves at each sprint length and block count.
3. Repeat the study for the other comparison campaign if the first results show configuration-dependent repeatability.
4. Add direct tick-duration instrumentation (p50/p95/p99/maximum and threshold exceedance counts) with identical instrumentation across configurations.
5. Validate whether workload-specific counters can be collected directly (AI/pathfinding work, redstone update counts, chunks newly generated during the timed interval) before treating proxy metrics as actual completed work.
6. Add a real-client network benchmark only as a separate harness with explicit player/client count, packet rate, bandwidth, and latency measurement.

## Source-of-truth documents

- [Multi-workload benchmark design](docs/multi-workload-benchmarks.md)
- [Multi-workload results](docs/benchmark-results-2026-12-26-multi-workload.md)
- [Gluon comparison scope](docs/gluon-comparison-scope.md)
- [Network benchmark harness design](docs/network-benchmark-harness.md)
- [Reliability study workflow](.github/workflows/reliability-study.yml)
