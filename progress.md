# Project Progress — 2026-12-27

Repository: [Minecraft Runtime Testing Modpack Comparisons](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons)  
Canonical branch: `main`  
Scope covered: benchmark analysis, redstone reliability, runner telemetry, multithreading test design, and candidate exclusions discussed in this chat.

> **Status convention:** “Merged” means present on `main`; “PR pending” means committed to a review branch and CI-validated, but not yet merged; “planned” means specified but not implemented or measured.

## Executive summary

The project now has a stronger reliability foundation for its Fabric 26.3 / Java 25 dedicated-server benchmark harness. The redstone setup acknowledgement race was fixed and the corrected 99-observation smoke campaign passed. Existing 11-configuration benchmark data was reanalysed: longer synthetic tick sprints did improve throughput, while some short-sprint and chunk-generation results showed common-mode temporal drift. The GitHub-hosted runner is a four-vCPU machine, not a single-thread host; process-tree counters already show aggregate use of multiple cores.

A conservative automated analysis suite and a more complete multithreaded workload matrix have been implemented on a review branch and passed the repository validation workflow. They are currently in [PR #9](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/9), which remains open and is **not yet part of `main`**. The persistent Krypton exclusion is also part of that PR and is therefore pending merge.

No multithreaded mod-scaling campaign has been launched yet.

## 1. Merged to main: redstone setup fix and runner telemetry

[PR #6](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/6) was merged. Its validation run [#52120408548](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52120408548) passed.

Changes include:

- Replaced the fixed-window setup-output collector with acknowledgement-driven waiting. The collector waits for required setup messages, has a timeout, and fails closed if the expected acknowledgements do not arrive.
- Added a redstone setup timeout of up to 60 seconds.
- Added explicit checks for 24 observer placements and acknowledgement that 25 chunks were force-loaded.
- Added cgroup-v2 interval telemetry for CPU quota, effective CPU set, CPU usage, throttled periods/time, CPU pressure, memory usage/limits and memory-event deltas.
- Added tests for delayed/missing setup acknowledgements and cgroup metric parsing.

### Corrected redstone smoke test

The follow-up reliability run [#52120432624](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52120432624) completed successfully.

- 99/99 observations valid.
- All 99 observations passed the declared 24-observer placement and 25-chunk force-load checks.
- All requested synthetic tick counts were acknowledged.
- The persisted-region delta was constant at 432 across the observations.
- The runner exposed four CPUs; the captured cgroup telemetry showed no CPU-throttled time during the observations.

This verifies that the setup acknowledgements and configured synthetic workloads completed consistently. It does **not** directly count redstone pulses or prove equivalent redstone update activity. A direct pulse/update counter is still required for a physical redstone-throughput claim.

The prior retry [#52078729955](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078729955) had 395/396 valid observations. The one failed row contained all 24 placement-success messages in its server log; the adapter's fixed five-second output-capture window expired before the full queue was consumed. The failure was an acknowledgement-collection race, not evidence that observer placement itself failed.

## 2. Completed benchmark evidence and analysis

The 11-configuration, three-tick-length, 12-block campaigns completed successfully:

| Workload | Actions run | Observations | Declared work checks |
|---|---|---:|---:|
| Tick sprint | [#52062417376](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062417376) | 396/396 | 396/396 |
| Entity AI | [#52062419764](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062419764) | 396/396 | 396/396 |
| Chunk generation | [#52062424986](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062424986) | 396/396 | 396/396 |

The four-workload comparisons also completed. Lithium vs Gluon [#52078735696](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078735696) had 27/36 valid observations because its nine redstone observations encountered the old acknowledgement race. Server suite vs Gluon [#52078739089](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078739089) completed 36/36.

### Tick-length findings

Mean TPS across the 11 configurations and 12 paired blocks:

| Workload | 10k ticks | 25k ticks | 50k ticks |
|---|---:|---:|---:|
| Tick sprint | 24,242 | 38,476 | 58,476 |
| Entity AI | 43,967 | 62,329 | 81,641 |
| Chunk generation | 1,206 | 1,745 | 2,063 |

Median paired throughput ratios over 132 matched configuration/block pairs:

| Workload | 25k / 10k | 50k / 25k | 50k / 10k |
|---|---:|---:|---:|
| Tick sprint | 1.601× | 1.561× | 2.427× |
| Entity AI | 1.386× | 1.313× | 1.811× |
| Chunk generation | 1.418× | 1.175× | 1.635× |

The 50k setting improved median throughput in all three workloads. Median within-configuration coefficient of variation was lower at 50k for tick sprint (22.23% at 10k to 13.02% at 50k) and entity AI (17.31% to 10.27%), but not chunk generation (3.38% to 3.77%). Chunk generation includes force-load/setup cost in the measured command group, so its tick-sprint TPS is not chunks per second.

A likely reason short sprints understate steady-state performance is that they are measured soon after JVM/server startup and are more exposed to JIT warm-up and fixed command overhead. That causal explanation remains unconfirmed; the primary runs did not isolate warm-up or profile JIT activity. The next protocol should use a discarded warm-up phase followed by a fixed measurement phase.

### Physical workload equivalence limitations

- **Chunk generation:** all 396 observations acknowledged 225 force-loaded chunks and the same 1,152 newly occupied Anvil region-table entries. These are consistent coarse proxies, not a direct count of target chunks reaching completed status inside the timed interval. Coordinate-set fingerprints and an explicit completion barrier are still needed.
- **Entity AI:** all 396 observations verified 36 villager summon acknowledgements, but did not verify final positions, AI decisions or pathfinding work. The current entity-work measure is nominal exposure, not direct AI work.
- **Redstone:** the corrected smoke verifies placement/force-load setup acknowledgements, not pulse counts or update completion.

### Time trends and variability

The prior post-hoc trend analysis centered log-MSPT within each configuration, then tested block order across the 12 randomized blocks. It found common-mode trends for 10k tick sprint (Kendall tau 0.576, BH q 0.039) and 10k chunk generation (tau 0.758, q 0.0022). The other workload/tick-length combinations did not pass the 5% FDR threshold; 50k chunk generation was suggestive (q 0.063), not significant at 0.05.

No configuration-specific trend survived the earlier multiple-testing correction, and no consistent within-block position effect was identified. This points more toward common campaign/time drift than a single mod's performance changing over time. It does not identify the cause. Possible mechanisms include host contention, CPU frequency/power state, JVM/GC behavior, filesystem caching or runner quota pressure.

Adding more blocks can widen confidence intervals when the additional observations reveal real between-block variability. This is not, by itself, evidence of a faulty estimator. The block/time structure should be tested and reported rather than dropping late observations.

Full report: [runner drift, workload equivalence and thread-scaling analysis](results/runner-drift-and-workload-analysis-2026-12-27.md). The [results index](results/README.md) links the source Actions artifacts.

## 3. Runner hardware observations

The three long campaigns exposed four logical CPUs and roughly 16 GB RAM, with different CPU models across jobs (AMD EPYC 7763, Intel Xeon Platinum 8573C and Intel Xeon 6975P-C). Process-tree CPU seconds divided by measured wall time corresponded to roughly 2.4–3.1 CPU-core equivalents across workloads/tick lengths.

This establishes aggregate multithreaded CPU execution by the Java process tree; it does not isolate the Minecraft Server thread or tell us how busy each worker was. Peak process-tree thread counts around 41–43 are created/live thread counts, not counts of simultaneously active workers.

For future scaling work, capture:
- Effective cgroup CPU quota and cpuset both before and after each measurement.
- Per-thread CPU time and thread identity/group, to separate Server thread, mod workers, GC and JIT/compiler work.
- Tick-duration percentiles, worker queue/backlog, completed tasks and useful-work throughput.
- CPU throttling/pressure, memory pressure, GC and I/O.

JFR can provide diagnostic CPU/method samples but is not exact accounting and can perturb measurements. Lightweight OS per-thread CPU counters are preferable for primary accounting where feasible.

## 4. Advanced analysis suite — PR pending

[PR #9](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/9) adds a diagnostics module to the analysis/report path and a documented false-discovery policy. Its exact head commit `68599288d6002bdab68817c37b5f012e50d90e13` passed the validation workflow [#52126981709](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52126981709). The PR is open and is not yet merged to `main`.

The proposed automatic report diagnostics include:

- Campaign-wide block-order drift and elapsed-time effect sizes.
- Within-block position effects.
- Block-level autocorrelation.
- Configuration-specific temporal trends.
- Host-resource summaries, temporal trends and exploratory resource/performance associations.
- Per-observation declared work-equivalence status (passed, failed or unverified) and comparison of work signatures across arms.

False-discovery safeguards specified in the PR:

- The randomized block is the independent statistical unit; ticks, JFR events and individual thread samples are not independent repetitions.
- A single primary metric is selected per workload before inspecting outcomes.
- Inferential testing requires at least eight complete randomized blocks; incomplete blocks are excluded from block-level inference and reported separately.
- Use deterministic permutation tests and block-level bootstrap intervals for effect sizes.
- Apply Benjamini–Hochberg corrections within workload families and campaign-wide within each named diagnostic family. Campaign-wide q-values are the headline multiplicity control.
- Resource/performance associations are exploratory and non-causal.
- Missing physical-work counters are unverified, not silently treated as passing.

The code/report integration is in PR #9, not on `main` yet. After merge, the diagnostics should be run against representative archived artifacts and their output reviewed before treating the new signals as validated.

## 5. Multithreaded test matrix — design recorded; campaigns not launched

The proposed worker settings are **1, 2, 4, 8 and 16**. The standard four-vCPU runner supports genuine CPU-backed scaling comparisons only through 1/2/4. Eight and sixteen workers on that runner are oversubscription/contention tests, not 8- or 16-vCPU scaling. A real 8/16-vCPU comparison requires a larger runner or controlled host and must verify both effective cpuset and CPU quota; do not silently accept a smaller allocation.

The PR #9 workload plan separates the target mod behaviors:

| Candidate | Workload design |
|---|---|
| C2ME | Cold chunk generation, save/persistence flush, and warm reload as distinct measured phases. Require per-coordinate chunk completion/status evidence and a coordinate-set fingerprint. |
| Async | Entity AI and asynchronous random ticks as separate scenarios; count AI/pathfinding work and deterministic random-tick state transitions. |
| Worldthreader | Mixed workloads across 1, 2 and 3 dimensions, with synchronization and cross-dimension correctness checks. |
| Fabrolia | Multiple separated islands within one dimension first, then a separate cross-dimension/coupling experiment. |
| ScalableLux | Lighting-update stress and lighting during chunk generation, with final light-state correctness checks. |

Worldthreader and Fabrolia are not equivalent concurrency models: Worldthreader parallelizes dimension ticks; Fabrolia schedules separate spatial islands/regions. The tests should remain separate.

Do not combine overlapping parallel-tick mods in the first pass. Establish standalone correctness and performance for each candidate before testing combinations. Use randomized paired blocks, with at least eight complete blocks for inferential analysis.

### Preconditions still outstanding

- Enforce CPU quota/cpuset preflight in the runner, not just in protocol documentation.
- Provide a genuine 8-vCPU and 16-vCPU runner for the corresponding scaling points.
- Implement direct workload counters and completion barriers for C2ME chunks, persistence, Async AI, random-tick changes and redstone pulses.
- Pin exact mod artifacts, dependencies and configuration; verify the effective worker-pool size at runtime.
- Add per-thread CPU accounting and queue/backlog measurements.
- Pilot each workload for long enough to saturate its worker pool before committing to the full matrix.

The protocol is documented in PR #9; no 1/2/4/8/16 mod campaign has run.

## 6. Krypton exclusion — PR pending

The user reported that Krypton causes problems in the target modpack and requested that it be remembered as problematic rather than removed in a way that allows rediscovery.

PR #9:
- Removes Krypton from the active server-suite candidate profile.
- Retains its pinned identity under an `excluded_candidates` list with status `blocked`.
- Records that it must not be scheduled or reintroduced unless the user explicitly re-enables it.

This is **pending merge**. The current `main` branch still has the earlier active profile until PR #9 is merged. Do not schedule Krypton in the meantime.

## 7. Immediate next steps

1. Review and merge [PR #9](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons) after confirming its analysis implementation and persistent Krypton exclusion are correct.
2. Run the merged diagnostic analyzer against the completed tick-sprint, entity-AI, chunk-generation and corrected-redstone artifacts; compare the automated output with the existing post-hoc findings.
3. Implement and validate effective cpuset/quota preflight and per-thread CPU accounting.
4. Add direct work-equivalence counters/barriers for chunk completion and persistence, AI/path steps, random-tick state changes and redstone pulses.
5. Start with a C2ME 1/2/4 worker-count pilot on a verified four-vCPU runner; expand to 8/16 only on appropriately sized verified runners.
6. Continue with separate Async, Worldthreader, Fabrolia and ScalableLux workload campaigns after their versions, configs and correctness checks are pinned.

## Key links

- [PR #6 — redstone acknowledgement fix and cgroup telemetry](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/6)
- [PR #9 — diagnostics, multithreading plan and Krypton exclusion (pending)](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/9)
- [PR #9 validation run #52126981709](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52126981709)
- [Redstone smoke run #52120432624](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52120432624)
- [Results index](results/README.md)
- [Runner drift and workload analysis](results/runner-drift-and-workload-analysis-2026-12-27.md)
