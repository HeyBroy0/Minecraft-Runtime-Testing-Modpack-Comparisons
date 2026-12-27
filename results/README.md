# Benchmark results

This folder stores curated, versioned reports. Detailed methods live in docs/; raw observations and logs remain in GitHub Actions artifacts.

## Latest analyses

- [Runner drift, workload equivalence, and thread-scaling analysis](runner-drift-and-workload-analysis-2026-12-27.md) — completed 396-run tick-sprint, entity-AI, and chunk-generation artifacts; corrected redstone failure diagnosis; common-mode block trend; runner CPU utilization and thread-scaling design.
- [Mod variability screen](mod-variability-screen-2026-12-27.md) — 396/396 tick-sprint and 396/396 entity-AI observations passed.
- [Redstone setup failure diagnosis](redstone-setup-failure-2026-12-27.md) — first 396-run attempt failed due to the obsolete success-message matcher; the subsequent retry exposed a separate fixed-window queue race.

## Redstone acknowledgement fix smoke test

[Run #52120432624](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52120432624) is testing the merged acknowledgement-driven setup collector across all 11 configurations, 3 tick lengths, and 3 paired blocks (99 observations). At the last check, approval, pack construction, matrix validation and schedule generation passed; sequential measurement was running. Do not treat the fix as verified until all 99 setup acknowledgements and work-equivalence checks pass.

## Completed 11-configuration reliability workloads

| Workload | Actions run | Runs | Work-equivalence |
|---|---|---:|---:|
| Tick-sprint | [#52062417376](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062417376) | 396/396 | 396/396 |
| Entity-AI | [#52062419764](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062419764) | 396/396 | 396/396 |
| Chunk-generation | [#52062424986](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062424986) | 396/396 | 396/396 |
| Redstone retry | [#52078729955](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078729955) | 395/396 | 395 passed; 1 setup acknowledgement timeout |

## Other four-workload comparisons

| Comparison | Actions run | Status | Interpretation |
|---|---|---|---|
| Lithium vs Gluon | [#52078735696](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078735696) | Failed | 27/36 valid; all nine redstone setup observations hit the old fixed-window acknowledgement race. |
| Server suite vs Gluon | [#52078739089](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078739089) | Succeeded | 36/36 observations valid, including redstone. |

## Earlier reports

| Report | Coverage | Integrity note |
|---|---|---|
| [2026-12-26 tick-sprint campaigns](benchmark-results-2026-12-26.md) | Two three-arm campaigns; 9 processes each | Preliminary, 3 blocks. |
| [2026-12-26 four-workload campaigns](benchmark-results-2026-12-26-multi-workload.md) | Two three-arm campaigns; 36 processes each | Historical redstone rows are invalid and excluded. |
| [2026-12-27 reliability study](reliability-study-2026-12-27.md) | 3 tick lengths × 12 paired blocks × 3 configurations; 108 runs | 108/108 succeeded; work-equivalence passed 108/108. |

## Artifact policy

Actions artifacts retain raw JSON, server logs, schedules, host fingerprints, analysis, work-equivalence reports, timing, and build metadata for 90 days. Server packs and generated worlds are not uploaded.

## Interpretation rules

- Compare configurations within the same campaign and host.
- Treat paired blocks, not individual ticks or JFR samples, as independent repetitions.
- Keep workload-specific work-equivalence visible.
- A force-load acknowledgement and persisted-region-slot count are proxies, not direct chunk-completion counters.
- More blocks can reveal real time drift; do not suppress late observations to narrow confidence intervals.
