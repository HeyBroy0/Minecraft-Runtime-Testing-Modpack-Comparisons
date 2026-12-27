# Runner drift, workload equivalence, and thread-scaling analysis — 2026-12-27

**Status:** post-hoc analysis of completed Actions artifacts. No new Minecraft benchmark was launched for this analysis.

## Executive conclusions

1. **50k ticks improves throughput.** Median paired TPS ratios are materially above 1.0 for all three completed workloads. It also lowers the median configuration CV for tick-sprint and entity-AI. The apparent lack of improvement comes from conflating throughput, variability, and chunk-generation setup cost.
2. **Chunk-generation volume was consistent at the level currently measured.** All 396 observations acknowledged 225 force-loaded chunks and persisted the same 1,152 newly occupied Anvil region-table entries. This argues against cross-run world-volume drift, but the region-table count is a coarse persistence proxy, not proof that exactly 225 target chunks completed generation inside the timed interval.
3. **Entity-AI equivalence is weaker than its 396 passing checks imply.** The harness verified 36 villager summon acknowledgements, not positions, movement, pathfinding, or AI decisions before and after the sprint.
4. **There is evidence of common-mode block/time drift.** After centering each configuration by its own mean, the pooled block trend is significant for 10k tick-sprint and 10k chunk-generation after correcting across nine workload/tick-level tests. It is not a clear configuration-specific trend and does not identify the cause.
5. **The hosted runner is not single-threaded.** All three completed jobs exposed four logical CPUs and about 16 GB RAM. The measured Java process tree averaged roughly 2.4–3.1 CPU-core equivalents in the timed phase, although the main Server thread was not individually measured.
6. **The second redstone failure was a capture-window race.** The one rejected record in the retry has all 24 placement-success messages in its server log; the adapter's five-second setup collector stopped before all 24 were available in its queue. A new acknowledgement-based wait and a force-load acknowledgement check are in this branch.

## Source artifacts

| Data set | Actions run | Raw artifact |
|---|---|---|
| Tick-sprint, 11 configurations × 3 tick lengths × 12 blocks | [#52062417376](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062417376) | [artifact 17960858092](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062417376/artifacts/17960858092) |
| Entity-AI, same design | [#52062419764](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062419764) | [artifact 17960999252](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062419764/artifacts/17960999252) |
| Chunk-generation, same design | [#52062424986](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062424986) | [artifact 17966188666](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062424986/artifacts/17966188666) |
| Tick/block reliability study | [#52058007471](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52058007471) | [artifact 17956586017](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52058007471/artifacts/17956586017) |
| Corrected redstone retry (one invalid) | [#52078729955](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078729955) | [artifact 17969061982](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078729955/artifacts/17969061982) |
| Lithium vs Gluon four-workload screen | [#52078735696](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078735696) | [artifact 17964362040](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078735696/artifacts/17964362040) |
| Server suite vs Gluon four-workload screen | [#52078739089](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078739089) | [artifact 17964251237](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078739089/artifacts/17964251237) |

## 1. Tick length: throughput and variability are different questions

Mean TPS across the 11 configurations and 12 paired blocks:

| Workload | 10k ticks | 25k ticks | 50k ticks |
|---|---:|---:|---:|
| Tick-sprint | 24,242 | 38,476 | 58,476 |
| Entity-AI | 43,967 | 62,329 | 81,641 |
| Chunk-generation | 1,206 | 1,745 | 2,063 |

Median paired throughput ratios (132 matched configuration/block pairs):

| Workload | 25k / 10k | 50k / 25k | 50k / 10k |
|---|---:|---:|---:|
| Tick-sprint | 1.601× | 1.561× | 2.427× |
| Entity-AI | 1.386× | 1.313× | 1.811× |
| Chunk-generation | 1.418× | 1.175× | 1.635× |

For example, tick-sprint 50k/10k has a median ratio of 2.427× (bootstrap 95% interval 2.297–2.557, resampling the 132 matched pairs). Longer sprints are measurably faster per synthetic tick in these tests.

Median within-configuration coefficient of variation (CV) across the 11 configurations:

| Workload | 10k | 25k | 50k |
|---|---:|---:|---:|
| Tick-sprint | 22.23% | 14.29% | 13.02% |
| Entity-AI | 17.31% | 10.66% | 10.27% |
| Chunk-generation | 3.38% | 3.07% | 3.77% |

So 50k lowered the median CV for tick-sprint and entity-AI, but did not improve chunk-generation CV. Chunk-generation has a different profile because its measured command group contains a fixed force-load/setup cost as well as the tick sprint.

### Why short sprints likely understate steady-state throughput

For tick-sprint and entity-AI the measured sprints lasted only a fraction of a second to around a second. A fresh JVM has just started and loaded the world. The measured sprint therefore includes transient execution, JIT compilation/tiering, and fixed command overhead. A longer sprint amortizes those costs and gives hot code more opportunity to reach optimized compilation tiers.

This is plausible, not a measured causal attribution: JFR was disabled in the primary campaigns, and the experiments did not separate warm-up from measured work.

**Method change:** use a fixed discarded warm-up stage followed by a fixed measurement stage. Keep 10k/25k/50k as an explicit warm-up/length sensitivity experiment, not as interchangeable measures of a single steady-state workload.

### Chunk-generation needs its own throughput definition

The chunk scenario sends both a force-load command and a tick sprint. The logged TPS comes from the tick-sprint completion message, while benchmark wall time covers the whole command group. The TPS field is therefore not chunks per second and is not the full command-group rate.

The companion synthetic-ticks-per-total-wall-second metric had these median values:

| Tick count | Median synthetic ticks / total command-group second |
|---|---:|
| 10k | 576 |
| 25k | 1,024 |
| 50k | 1,393 |

This still rises with tick length, but remains a synthetic-tick throughput proxy—not chunk generation throughput. The C2ME experiment should measure the number of target chunks reaching a defined completed status divided by elapsed time.

## 2. Did the physical world drift?

### Chunk-generation: no count-level drift detected

Across all 396 valid observations:
- The force-load command acknowledged exactly 225 chunks each time.
- The saved Anvil region-table delta was exactly 1,152 entries each time.
- Requested synthetic ticks completed in every valid observation.
- Work-equivalence passed 396/396.

The 1,152 value is the delta in occupied chunk entries in saved Anvil region-file tables. It is not the same thing as the 225 target chunks and is not a direct counter of generation tasks completed during the timed interval. The current metric does not fingerprint the exact set of chunk coordinates or compare chunk contents.

Thus the current evidence does **not** show variable persisted world volume between runs, but a stronger future check should hash the exact newly occupied chunk-coordinate set and include an explicit barrier confirming every target chunk reached the required status before stopping the timer.

### Tick-sprint: no persistent world changes detected

All 396 observations had a persisted-region-chunk delta of zero. This is consistent with an unchanged persistent world, though it does not cover transient in-memory state.

### Entity-AI: spawn count is not enough

All 396 observations confirmed 36 villager summons, and all had zero persisted-chunk delta. However, the test does not record entity positions or AI behavior at the end. A villager can move, fall, settle, or change goals while still satisfying the summon-count assertion.

The 36 × synthetic-ticks metric is therefore a nominal exposure proxy, not a direct count of AI decisions or pathfinding work. Before strong conclusions, add a stable physical setup, record all 36 positions before and after the sprint, and verify that the intended movement/AI scenario occurred.

## 3. Block-order trend versus short-term noise

Each run's log(average MSPT) was centered by that configuration's own campaign mean. The 11 configuration residuals were then averaged within each of the 12 blocks. Kendall's tau tests monotonic association with block order. Benjamini–Hochberg correction covers the nine workload × tick-length tests.

| Workload | Tick length | Kendall tau | Raw p | BH q | Descriptive log-MSPT slope |
|---|---:|---:|---:|---:|---:|
| Tick-sprint | 10k | +0.576 | 0.0088 | **0.039** | +1.09% per block |
| Tick-sprint | 25k | +0.212 | 0.381 | 0.489 | −0.17% per block |
| Tick-sprint | 50k | +0.212 | 0.381 | 0.489 | +0.35% per block |
| Entity-AI | 10k | +0.212 | 0.381 | 0.489 | +0.51% per block |
| Entity-AI | 25k | −0.030 | 0.947 | 0.947 | +0.08% per block |
| Entity-AI | 50k | −0.061 | 0.841 | 0.946 | −0.04% per block |
| Chunk-generation | 10k | +0.758 | 0.00024 | **0.0022** | +0.35% per block |
| Chunk-generation | 25k | +0.242 | 0.311 | 0.489 | +0.12% per block |
| Chunk-generation | 50k | +0.515 | 0.0210 | 0.063 | +0.27% per block |

The 10k tick-sprint and 10k chunk-generation effects survive the 5% FDR threshold. The 50k chunk-generation pattern is suggestive but does not survive the 5% threshold.

No within-block randomized-position effect survived multiple-testing correction across the nine corresponding tests (minimum adjusted q about 0.39). This weakens the idea that a particular arm systematically loses because it runs later within each block.

A separate set of 99 configuration × tick-length Kendall tests did not find a configuration-specific block trend at q < 0.10 (minimum adjusted q about 0.43). The trend is more consistent with a common-mode time effect than one particular mod becoming worse.

There are only 12 blocks, and block number is tied to elapsed time on one long-lived VM. This is evidence of non-stationarity, not proof of thermal throttling or a specific host problem. Potential causes include CPU frequency/power states, host contention, quota throttling, memory/GC behavior, and filesystem caching.

### Why adding blocks can widen an interval

More blocks do not mechanically shrink an observed confidence interval. New blocks can expose outliers or time periods with different system performance. In the earlier tick/block reliability study, Gluon's bootstrap CI width increased from 27.99 percentage points at three blocks to 43.69 at twelve; Lithium increased from 25.13 to 28.89.

This is not sufficient evidence that the estimator is broken. It shows that the assumption of identically distributed blocks needs checking. Keep blocks as the independent unit, include block/time effects, and report both paired effects and temporal stability. Do not suppress late blocks to force a narrower interval.

## 4. What hardware did the GitHub runners expose?

All three completed campaigns captured four logical CPUs and approximately 16 GB RAM, consistent with the standard public ubuntu-24.04 GitHub-hosted VM specification.

| Campaign | Captured CPU model | Logical CPUs | RAM |
|---|---|---:|---:|
| Tick-sprint | AMD EPYC 7763 | 4 | 16.76 GB |
| Entity-AI | Intel Xeon Platinum 8573C | 4 | 16.76 GB |
| Chunk-generation | Intel Xeon 6975P-C | 4 | 16.46 GB |

The host CPU model varied between jobs, so compare a candidate only against the baseline in the same campaign.

The existing process-tree CPU counter averaged:

| Workload | 10k | 25k | 50k |
|---|---:|---:|---:|
| Tick-sprint | 2.80 cores | 2.93 cores | 2.95 cores |
| Entity-AI | 2.40 cores | 2.63 cores | 2.76 cores |
| Chunk-generation | 3.10 cores | 2.57 cores | 2.11 cores |

This is CPU-seconds divided by wall-seconds across the server process tree. Values above 1 show aggregate CPU execution across multiple threads/processes; the runner is not behaving like a single-CPU host. It does **not** tell us how much CPU the main Server thread used.

The observed peak thread count was around 41 for tick-sprint/entity-AI and 43 for chunk-generation. Those are created threads, not 41/43 simultaneously busy workers; many JVM threads sleep or wait.

### Correlations that should not be interpreted as causes

benchmark_cpu_cores_used is defined as process CPU seconds divided by wall seconds. It is not an independent host-load sensor. Its correlation with MSPT/throughput is mechanically related to the workload and measurement interval; chunk-generation also has a large variable I/O/load component. We need independent cgroup throttling and CPU-pressure counters before attributing slow blocks to host contention.

This branch adds cgroup-v2 snapshots around each measured interval: CPU quota, effective CPU set, CPU usage, CFS throttled periods/time, CPU pressure, memory limit/current, and memory pressure/oom event deltas. These were not available in the historical artifacts; the next run will be the first to measure them.

## 5. Redstone: why the retry still failed

The retry #52078729955 had **395 successful observations and one invalid observation**.

The only invalid row was r0357, block 11, position 5, candidate Lithium, 50k ticks. Its JSON record says the adapter observed zero acknowledgements. However, its archived server log contains all 24 successful “Changed the block at” messages, immediately before shutdown.

The first fix corrected the message matcher but retained a fixed setup_wait_seconds: 5 window. The 24 command acknowledgements arrived at the edge of that five-second window; the server log writer received them, but the adapter's setup-collection loop reached its deadline before all were consumed from the queue. The same race caused all nine redstone observations in the ordinary Lithium-vs-Gluon run #52078735696 to be rejected; the server-suite comparison #52078739089 happened to complete all nine redstone observations.

The branch now:
- waits for required acknowledgements instead of relying on a fixed five-second capture window;
- allows up to 60 seconds for redstone setup;
- requires acknowledgement that 25 chunks were force-loaded;
- still requires exactly 24 observer placement acknowledgements;
- tests delayed and missing acknowledgement behavior.

This is a setup synchronization defect, not evidence that Lithium or the observer placement itself failed. The failed record is excluded from performance comparisons.

## 6. Multithreaded benchmark design

The current 4-vCPU runner is useful for testing worker counts of 1, 2, and 4. Values 8 and 16 are oversubscription tests on this host, not 8- or 16-core scaling tests. To measure real 8–16 CPU scaling, use a larger runner or a controlled 16-vCPU machine.

The proposed controlled experiment uses C2ME's chunk-management/world-generation workload and the exact 26.3 Fabric build 0.4.2-alpha.0.134+26.3 (an alpha build, so it must be pinned and treated as such). Change only C2ME's globalExecutorParallelism across **1, 2, 4, 8, 16**; keep the mod JAR, dependencies, heap, world snapshot, seed, region, and command fixed. Verify the active value from startup output rather than assuming the config file was applied.

Use randomized paired blocks (initially eight blocks × five settings = 40 fresh server observations) on one runner. Keep JFR off for primary throughput, then make a separate diagnostic subset with JFR CPU events. Use a warm-up phase, an explicit chunk-completion barrier, and a fixed measurement phase.

Report:
- completed chunks/second and CPU-seconds per completed chunk;
- total process-tree CPU and cgroup CPU/throttle/pressure deltas;
- Server thread CPU load separately from C2ME worker-pool load;
- per-thread CPU load and thread names;
- GC/JIT time and allocation/GC pauses;
- p50/p95/p99 tick duration or task latency;
- work-equivalence counts and generated-chunk-coordinate fingerprints.

For the thread report, separate main-thread CPU share from worker CPU share. A high worker count is not inherently good: the objective is more completed useful work without worsening main-thread scheduling, tick latency, memory pressure, or CPU throttling.

## 7. Recommended changes to benchmark assumptions

1. Make warm-up and measured work separate phases; do not infer steady-state performance from one sub-second fresh-JVM sprint.
2. Keep 12 paired blocks, and include block/time effects in the analysis. Report the time trend and within-block position effect rather than treating every run as i.i.d.
3. For chunk generation, add a completion barrier and exact target chunk-coordinate fingerprint; do not call the current 1,152 region-table delta a direct completed-chunk count.
4. For entity-AI, constrain and record entity positions and add a real behavior/work proxy; a summon counter alone is insufficient.
5. Use cgroup telemetry for host quota/throttling/pressure and JFR jdk.ThreadCPULoad to attribute CPU to named Java threads. Keep the profiler diagnostic and separate from primary timing.

## Sources and implementation notes

- [GitHub-hosted runner specifications](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
- [GitHub larger runners](https://docs.github.com/en/actions/concepts/runners/larger-runners)
- [C2ME Fabric 26.3 build 0.4.2-alpha.0.134](https://modrinth.com/mod/c2me-fabric/version/0.4.2-alpha.0.134%2B26.3)
- [C2ME maintainer discussion of globalExecutorParallelism](https://github.com/RelativityMC/C2ME-fabric/discussions/292)
- [JFR CPU and thread-CPU load troubleshooting](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html)
- [JFR configuration tool](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html)

The cgroup telemetry and acknowledgement-wait implementation in this analysis branch has not yet been merged or used for a new measurement at the time this report was prepared.
