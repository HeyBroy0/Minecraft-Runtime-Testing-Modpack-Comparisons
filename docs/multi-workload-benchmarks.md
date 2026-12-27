# Multi-workload benchmark protocol

## Workload selection

The schedule generator accepts either every workload or a comma-separated selection:

- `--workloads all`
- `--workloads tick-sprint,entity-ai`
- `--workloads redstone-clock,chunk-generation`

A manually dispatched GitHub Actions run exposes the same selector as the `workloads` input. The selector is case-insensitive for `all`; workload IDs are exact and validated against the selected campaign's generated matrix.

The current matrix contains four workloads:

| ID | Workload | Setup and measured interval |
|---|---|---|
| `tick-sprint` | Empty-world tick throughput | Stabilize daytime and mob spawning, then `/tick sprint 10000`. |
| `entity-ai` | Villager/entity AI load | Spawn 36 persistent villagers on a fixed 6×6 grid; verify all 36 summon acknowledgements. |
| `redstone-clock` | Redstone update/tick load | Force-load the observer area, place 12 independent pairs of opposing observers, verify all 24 placements, then measure the selected synthetic tick count. |
| `chunk-generation` | Chunk load/generation | Force-load a 15×15 region (225 chunks) centered near the origin, then run the tick sprint while those chunks remain loaded. The forceload command is included in the measured command interval. |

Every run starts a new server process from a fresh copy of that configuration's same campaign world snapshot. Therefore villagers, observer clocks, and forced chunks from one observation cannot leak into the next observation.

## Randomized schedule

The scheduler randomizes configuration order independently for each workload within each block and randomizes workload order within each block. With three configurations, four workloads, and three blocks:

`3 configurations × 4 workloads × 3 blocks = 36 server runs per campaign`.

The analyzer pairs runs by both `scenario_id` (workload) and `block`. It never pools tick-sprint, entity, redstone, and chunk-generation results into one statistic.

The server runner continues to execute the 36 runs sequentially on one hosted runner. The two campaigns use separate hosted runners and can run concurrently with each other.

## Timing and timeout estimates

Each per-run record includes server startup time, workload setup time, benchmark-command measurement time, complete adapter elapsed time, and the outer scheduler's per-run wall time. The execution summary includes whole schedule-loop elapsed time and per-workload run-time distributions.

Before analysis, `scripts/runner-timing.py` records workflow elapsed time, the configured six-hour timeout, remaining time, mean and P90 per-server-run durations, and estimates how many additional complete blocks would fit. The estimate multiplies the observed per-run mean or P90 by configurations × selected workloads and adds a 10% safety margin. Treat this as planning guidance, not a guarantee.

## Scope boundary

These four workloads cover server tick throughput, entity AI, redstone block updates, and chunk generation. They do not measure real-client networking; that requires a separate, protocol-aware client harness and should not be represented by a server-only tick benchmark. They also do not test rendering/UI performance because this is a dedicated-server project.


## Work completed and process cost

A valid run records the synthetic tick count requested by the scenario and, when the sprint completion measurements arrive, the same count as completed. It reports synthetic ticks per benchmark wall-second and per measured server-process CPU-second. The ratio of CPU-seconds to wall-seconds is also recorded as average logical CPU cores consumed; it can exceed 1.0 when the server uses multiple cores.

The adapter takes process-counter snapshots around the benchmark command interval and samples process memory/thread count approximately every 200 ms. Available fields include:

- Aggregate CPU seconds, peak RSS, start/end RSS, and peak thread count for the server process tree (the launch script and its live descendants) during the measured interval.
- Minor/major page-fault deltas, voluntary/non-voluntary context-switch deltas, and process read/write byte deltas.
- The existing full-process CPU time and peak RSS, which include startup and shutdown and should not be confused with benchmark-interval costs.

Known workload volume is also exposed separately from measured work. The adapter validates that the sprint completion signal arrived, counts villager summon acknowledgements, counts observer block-placement acknowledgements, and parses the number of chunks confirmed as force-loaded. Expected counts are asserted against scenario parameters; a mismatch fails the observation instead of silently treating the run as valid. It also reports nominal entity-ticks (villager count × requested synthetic ticks) and observer-block-ticks (observer count × requested synthetic ticks), which are exposure proxies, not direct counts of AI decisions or redstone updates. Chunk generation reports requested/force-loaded chunks separately from the persisted terrain-chunk delta. The latter counts newly occupied chunk slots in Anvil region-file location tables after clean shutdown; it is a persisted-output proxy, not a live in-memory chunk counter or proof that every chunk was generated during the timed interval.

Every campaign now emits `results/work-equivalence.json` and `results/work-equivalence.md`. This audit compares the measured work signatures across configurations within each randomized block and flags missing counters, count mismatches, and differences in newly persisted chunk counts. A sprint-completion line plus the requested command is command-level evidence; it is not an independent tick-by-tick counter.

Process counters are available on Linux /proc; missing counters are omitted rather than fabricated. RSS and thread peaks are sampled, so brief spikes between samples can be missed.

## Optional Java Flight Recorder diagnostics

The dedicated-server benchmark and reliability-study workflows can opt into JFR with the enable_jfr dispatch input. It writes one .jfr recording per server process under results/raw/, using the JDK's profile settings by default. JFR is disabled by default because detailed profiling can add runtime overhead. Keep it off for the primary throughput/reliability measurements; use a separate diagnostic campaign with the same settings across configurations when investigating CPU samples, GC pauses, allocation, or thread contention. The recording is preserved as an artifact for inspection with JDK Mission Control or the JDK jfr command-line tool.

## Tick-count versus block-count reliability experiment

Use `python scripts/dispatch-benchmark.py --workloads redstone-clock --repetitions 6` to rerun a corrected individual workload. Use `python scripts/dispatch-reliability-study.py` to dispatch and collect the sprint-length/block-count experiment. Both tools require a locally authenticated GitHub CLI session and preserve the standing parent/legal-guardian approval gate.

Use the manual workflow .github/workflows/reliability-study.yml to vary sprint length and independent repetitions in one randomized factorial schedule. It builds either the baseline/Lithium/Gluon campaign or the baseline/server-suite/Gluon campaign from the same pinned Fabric packs used by the existing build workflow. The workflow retains the standing parent/legal-guardian EULA approval gate. The default design creates three tick-length levels (10,000, 25,000, and 50,000 synthetic ticks) and 12 randomized blocks. Every block contains every selected tick-length scenario and all three configurations; run order is randomized within each workload and block. The default therefore creates 3 configurations × 3 tick levels × 12 blocks = 108 isolated server-process runs.

This design permits two comparisons without changing both factors at once:

1. **Tick length effect:** compare 10k, 25k, and 50k runs at the same paired-block count.
2. **Block-count effect:** at the shortest tick length, compare the first 2, 3, …, 12 paired blocks.

The reliability report includes paired effect median, sample standard deviation and MAD in percentage points, a bootstrap 95% interval for the median effect when at least three pairs exist, within-configuration MSPT coefficient of variation, and distance from each prefix estimate to the campaign's final median. It also reports cumulative worker wall time and process CPU for every configuration in the selected workload and included blocks, so precision can be compared against the actual all-arm run cost. This duration excludes checkout/pack-build and other workloads; the workflow's `runner-timing.json` records total job wall time and timeout headroom. The last measure is a convergence diagnostic against this campaign's own final estimate—not an independent ground truth. Bootstrap intervals with few blocks are approximate and should not be treated as a significance test.


### Cross-workload and individual-mod reliability sweep

The mod-variability-sweep campaign uses a Fabric API-only baseline and ten candidates: eight individually pinned server-side mods (Lithium, ServerCore, Alternate Current, Fast Noise plus its required ZConfig helper, FerriteCore, ModernFix-mVUS, Krypton, and Clumps), the combined server suite, and Gluon. This separates each single-mod profile from the suite-level bundle; it does not imply that all candidates are interchangeable or cover identical subsystems.

The reliability workflow accepts one workload scenario per request. Run the four workload IDs separately to keep each comparison paired and interpretable. A useful screening design is 10k/25k/50k synthetic ticks, 12 paired blocks, and 11 total configurations (baseline plus ten candidates): 396 fresh server-process observations per workload, 1,584 total across four workloads. Use identical world seed across workloads, a distinct randomization seed per workflow, and leave JFR disabled. The per-workload reports should rank variability separately using within-pack MSPT CV/MAD and candidate-vs-baseline paired-effect SD/MAD/interval width. Do not pool unlike workloads. Eight blocks are a screening sample; rerun high-variability or high-uncertainty candidates with 12+ blocks before drawing firm conclusions.


**The block is the independent repetition unit.** Thousands of ticks inside one sprint are correlated observations within one server process; they are not thousands of independent samples. Longer sprints can reduce timer-resolution and fixed-overhead effects, but they also change run duration and the chance of GC/thermal state changes. More randomized blocks provide more independent repetitions and are generally the stronger way to estimate between-run variability. The experiment measures the size of each effect on this specific server/workload rather than assuming either method always wins.

For a fair primary run, leave JFR disabled. Run the workload with at least two tick lengths and enough blocks to expose run-to-run variation, then use the reliability markdown and raw JSON/telemetry artifacts to inspect the precision curves. Use `python scripts/dispatch-reliability-study.py` from an authenticated local GitHub CLI session to dispatch, watch, and download the guarded workflow. The script does not set or bypass the parent/legal-guardian approval variable.

## Workload setup audit findings

A post-hoc audit of the earlier four-workload campaign artifacts found that all 36 redstone observations (18 per campaign) logged 24 `That position is not loaded` responses; no observer placements were confirmed. Their server sprint measurements completed, but they did **not** execute the intended observer-clock workload and must not be used as redstone performance evidence. The older villager runs logged all 36 successful summon acknowledgements, but the subsequent `/spreadplayers` selector reported `No entity was found`; the villagers were already placed at fixed grid coordinates, so the population count is confirmed but the spread command itself was a no-op. The revised matrix removes that command and validates the 36 summons explicitly.

The legacy adapter marked a run valid when the expected benchmark metric line arrived; it did not validate scenario setup. The current adapter adds setup acknowledgement checks and exact expected-work assertions. Re-run the affected workloads before drawing conclusions about redstone performance. Historical chunk runs did confirm 225 force-loaded chunks in the logs, but did not retain the newer persisted-terrain-chunk delta metric.

## AI-connected workflow dispatch

An AI agent with repository Contents write access can start this existing workflow without the Actions UI by creating a fresh `ai-dispatch/multi-workload/<unique-id>` branch from `main` and committing only `benchmarks/ai-dispatch-request.json`. The request schema, validated parameter ranges, and agent procedure are documented in [AI-accessible GitHub Actions workflows](ai-workflow-access.md). This is a real benchmark trigger, not a configuration-only edit, and it retains the standing guardian-approval check.
