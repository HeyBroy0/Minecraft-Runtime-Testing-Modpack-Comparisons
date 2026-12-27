# Benchmark results

This folder stores curated, versioned campaign reports. Detailed instructions and protocols remain in [docs/](../docs/README.md); raw observations and logs remain in GitHub Actions artifacts rather than being committed here.

## In progress

The expanded individual-mod reliability sweep is running. Each workload compares the Fabric API baseline against eight individual mods, the combined server suite, and Gluon; it uses 10k/25k/50k ticks and 12 paired blocks (396 planned runs per workload).

| Workload | Actions run | Planned runs | Status |
|---|---|---:|---|
| Tick-sprint | [52062417376](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062417376) | 396 | Sequential measurement in progress |
| Entity AI | [52062419764](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062419764) | 396 | Sequential measurement in progress |
| Redstone clock | [52062422427](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062422427) | 396 | Sequential measurement in progress |
| Chunk generation | [52062424986](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062424986) | 396 | Sequential measurement in progress |

## Completed multi-workload screen

The first two completed workloads in the 11-configuration sweep each passed all 396 work-equivalence checks. See the [quantitative comparison](mod-variability-screen-2026-12-27.md). Redstone's first campaign failed before measurement due to an outdated success-message matcher; see the [diagnosis](redstone-setup-failure-2026-12-27.md).

## Active campaigns

| Workload / comparison | Actions run | Planned runs | Last checked state |
|---|---|---:|---|
| Chunk-generation mod reliability sweep | [52062424986](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062424986) | 396 | In progress |
| Corrected redstone mod reliability sweep | [52078729955](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078729955) | 396 | In progress |
| Lithium vs Gluon, all workloads | [52078735696](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078735696) | 36 | In progress |
| Server suite vs Gluon, all workloads | [52078739089](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078739089) | 36 | In progress |

## Reports

| Report | Coverage | Integrity note |
|---|---|---|
| [2026-12-26 tick-sprint campaigns](benchmark-results-2026-12-26.md) | Two three-arm campaigns; 9 server processes each | Preliminary, 3 blocks; compare only within each campaign. |
| [2026-12-26 four-workload campaigns](benchmark-results-2026-12-26-multi-workload.md) | Two three-arm campaigns; 36 server processes each; tick-sprint, entity AI, redstone, chunk generation | Historical redstone setup failed; redstone rows are invalid and excluded from interpretation. |
| [2026-12-27 reliability study](reliability-study-2026-12-27.md) | 3 sprint lengths × 12 paired blocks × 3 configurations; 108 runs | 108/108 succeeded; work-equivalence audit passed 108/108. |
| [2026-12-27 mod variability screen](mod-variability-screen-2026-12-27.md) | Tick-sprint and entity-AI; 11 configs × 3 tick lengths × 12 blocks each | 792/792 succeeded; 792/792 work-equivalence checks passed. |
| [2026-12-27 redstone setup diagnosis](redstone-setup-failure-2026-12-27.md) | Diagnosis of first corrected-sweep attempt | Parser expected obsolete Minecraft placement message; no valid redstone performance data. |

The reliability study's [Actions artifact](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52058007471/artifacts/17956586017) contains all raw observations and logs plus machine-readable reliability/work-equivalence analyses.

## Source artifacts

- [Baseline vs Lithium vs Gluon — tick-sprint](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52017690611)
- [Baseline vs server suite vs Gluon — tick-sprint](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52017694546)
- [Baseline vs Lithium vs Gluon — four workloads](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52021082895)
- [Baseline vs server suite vs Gluon — four workloads](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52021085575)

The reports link directly to available Actions artifacts. Workflow artifacts retain raw JSON, logs, schedules, host fingerprints, analysis, and build metadata for the configured retention period. Server packs and generated worlds are not uploaded.

## Interpretation rules

- Three blocks are preliminary evidence, not a final ranking.
- Compare configurations only within the same campaign and host; the campaigns used different CPU models.
- Historical redstone measurements do not represent a completed redstone workload.
- Keep workload-level paired changes, invalid counts, raw observations, and limitations visible in every future report.
- Add future reports here using a date/campaign-specific filename. Do not put result reports under docs/.
