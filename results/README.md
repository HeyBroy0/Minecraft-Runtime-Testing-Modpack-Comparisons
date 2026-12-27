# Benchmark results

This folder stores curated, versioned reports and measurement history. Detailed methods live in `docs/`; raw observations and logs remain in GitHub Actions artifacts.

## Latest analyses

- [Runner drift, workload equivalence, and thread-scaling analysis](runner-drift-and-workload-analysis-2026-12-27.md) — completed tick-sprint, entity-AI, and chunk-generation evidence; corrected redstone failure diagnosis; common-mode block trend; runner CPU utilization and thread-scaling design.
- [Mod variability screen](mod-variability-screen-2026-12-27.md) — detailed tick-sprint and entity-AI variability analysis. The separate runner/workload report contains the chunk-generation analysis.
- [Redstone setup failure diagnosis](redstone-setup-failure-2026-12-27.md) — historical matcher failure and later fixed-window acknowledgement race.

## Corrected redstone acknowledgement smoke test

[Run #52120432624](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52120432624) **completed successfully: 99/99 observations valid**. Every observation passed the declared 24-observer placement, 25-chunk force-load, and synthetic-tick acknowledgements. The persisted-region delta was constant at 432. This verifies setup and declared workload checks; it does **not** directly count redstone pulses or update throughput. The merged acknowledgement-driven collector is in [PR #6](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/6).

The earlier 396-run redstone retry [#52078729955](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078729955) had 395/396 valid observations because one run hit the old five-second acknowledgement collection race. Its failed observation is superseded for setup verification by the 99-run smoke retest; do not count it as valid redstone performance evidence.

## Completed 11-configuration reliability workloads

| Workload | Actions run | Runs | Declared work checks |
|---|---|---:|---:|
| Tick-sprint | [#52062417376](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062417376) | 396/396 | 396/396 |
| Entity-AI | [#52062419764](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062419764) | 396/396 | 396/396 |
| Chunk-generation | [#52062424986](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062424986) | 396/396 | 396/396 |

## Other four-workload comparisons

| Comparison | Actions run | Status | Interpretation |
|---|---|---|---|
| Lithium vs Gluon | [#52078735696](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078735696) | Partial/invalid | 27/36 valid; all nine redstone observations hit the old fixed-window acknowledgement race. |
| Server suite vs Gluon | [#52078739089](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078739089) | Succeeded | 36/36 valid, including redstone. |

## Earlier reports

| Report | Coverage | Integrity note |
|---|---|---|
| [2026-12-26 tick-sprint campaigns](benchmark-results-2026-12-26.md) | Two three-arm campaigns; 9 observations each | Preliminary, three blocks. |
| [2026-12-26 four-workload campaigns](benchmark-results-2026-12-26-multi-workload.md) | Two three-arm campaigns; 36 observations each | Historical redstone rows are invalid and excluded. |
| [2026-12-27 reliability study](reliability-study-2026-12-27.md) | 3 tick lengths × 12 paired blocks × 3 configurations; 108 runs | 108/108 succeeded; declared work-equivalence passed 108/108. |

## Artifact policy

Actions artifacts retain raw JSON, server logs, schedules, host fingerprints, analysis, work-equivalence reports, timing, and build metadata for 90 days. Server packs and generated worlds are not uploaded. Curated Markdown reports in this folder are committed.

## Interpretation rules

- Compare configurations within the same campaign and host.
- Treat paired blocks, not individual ticks or JFR samples, as independent repetitions.
- Keep workload-specific work-equivalence visible.
- A force-load acknowledgement and persisted-region-slot count are proxies, not direct chunk-completion counters.
- More blocks can reveal real time drift; do not suppress late observations to narrow confidence intervals.
