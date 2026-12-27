# Multi-workload individual-mod variability screen — 2026-12-27

**Scope:** first two completed workloads from the 11-configuration, three-tick-length, 12-block mod-variability sweep. This report covers tick-sprint and entity-AI only. Chunk generation and the corrected redstone rerun are separate active campaigns and are not included.

## Campaigns and integrity

| Workload | Actions run | Planned / successful / failed | Work-equivalence | Scheduler elapsed |
|---|---|---:|---:|---:|
| Tick-sprint | [#52062417376](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062417376) | 396 / 396 / 0 | 396 passed / 0 failed / 0 unverified | 100.4 min |
| Entity AI | [#52062419764](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062419764) | 396 / 396 / 0 | 396 passed / 0 failed / 0 unverified | 120.1 min |

Each workload has 11 configurations (Fabric API baseline plus ten candidate profiles), 3 sprint lengths (10k, 25k, 50k synthetic ticks), and 12 randomized paired blocks. Each observation starts a fresh server process. JFR was disabled. The runs used Ubuntu-hosted workers; analyze absolute values within each campaign, not across unrelated runner sessions.

Artifacts: [tick-sprint raw results](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062417376/artifacts/17960858092) · [entity-AI raw results](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062419764/artifacts/17960999252).

## Tick length at a fixed 12 blocks

CV is sample standard deviation divided by the mean (percent). “Median configuration CV” is the median CV across the baseline and ten candidates at that tick length. “Median paired-effect SD” is the median, across candidate profiles, of the standard deviation of their 12 block-level percentage changes versus baseline (percentage points).

| Workload | Ticks/run | Baseline CV | Median configuration CV | Median paired-effect SD |
|---|---:|---:|---:|---:|
| Tick-sprint | 10,000 | 26.89% | 22.23% | 33.32 pp |
| Tick-sprint | 25,000 | 12.86% | 14.29% | 16.39 pp |
| Tick-sprint | 50,000 | 13.02% | 13.02% | 20.14 pp |
| Entity AI | 10,000 | 21.51% | 17.31% | 25.68 pp |
| Entity AI | 25,000 | 10.07% | 10.66% | 17.45 pp |
| Entity AI | 50,000 | 12.85% | 10.27% | 16.04 pp |

**Finding:** moving from 10k to 25k ticks materially reduced the typical run-to-run dispersion in both workloads at the same block count. Moving from 25k to 50k produced no consistent additional benefit: tick-sprint's median paired-effect SD rose from 16.39 to 20.14 pp, while entity-AI improved only slightly. The baseline CV at 50k was also higher than at 25k in both workloads. For these two test types, 25k is a more efficient next-stage default than 50k; it is not a universal optimum for every workload.

## Which configurations were more or less variable?

The following is the median within-configuration CV across the three tick lengths. Lower means the configuration's measured average-MSPT varied less between its 12 fresh-process observations. The paired-effect SD is a different statistic: it measures consistency of the candidate-minus-baseline change between matched blocks.

| Configuration | Tick-sprint CV | Tick paired SD | Entity-AI CV | Entity paired SD |
|---|---:|---:|---:|---:|
| Baseline | 13.02% | — | 12.85% | — |
| Lithium | 13.95% | 24.12 pp | 11.49% | 16.91 pp |
| ServerCore | 20.74% | 22.15 pp | 10.40% | 14.64 pp |
| Alternate Current | 11.44% | 17.47 pp | 13.28% | 17.98 pp |
| Fast Noise + ZConfig | 18.36% | 21.65 pp | 14.82% | 17.25 pp |
| FerriteCore | 10.40% | 17.35 pp | 10.44% | 17.23 pp |
| ModernFix-mVUS | 14.29% | 18.99 pp | 10.66% | 13.93 pp |
| Krypton | 15.13% | 15.80 pp | 12.87% | 18.49 pp |
| Clumps | 16.81% | 21.29 pp | 14.50% | 20.67 pp |
| Combined server suite | 8.63% | 14.13 pp | 9.16% | 16.61 pp |
| Gluon | 19.07% | 25.82 pp | 9.93% | 18.72 pp |

**Observations:**

- The combined server suite had the lowest median within-configuration CV in both completed workloads (8.63% tick-sprint; 9.16% entity-AI). That is a stability result for this tested bundle, not proof that the bundle is universally fastest or that each component causes the same effect.
- FerriteCore also had comparatively low CV in both workloads (10.40% and 10.44%).
- ServerCore had comparatively high tick-sprint CV (20.74%) but low entity-AI CV (10.40%). The relative variability depends on workload.
- Fast Noise + ZConfig and Clumps were among the higher-CV candidates in both workloads. Their effect dispersion was also relatively high for entity-AI.
- A candidate can have low within-configuration CV but still have uncertain paired benefit. Keep the two measures separate.

## Tick length versus number of blocks

The earlier 108-run tick-sprint-only reliability experiment [#52058007471](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52058007471) supplies the block-count comparison. At fixed 10k ticks/run, adding blocks did not make bootstrap interval width decrease monotonically:

- Gluon: CI width was 27.99 pp at 3 blocks and 43.69 pp at 12; its paired-effect SD was 14.42 pp at 3 blocks and 55.59 pp at 12, due to real dispersion/outliers in later blocks.
- Lithium: CI width was 25.13 pp at 3 blocks and 28.89 pp at 12; paired-effect SD rose from 12.91 pp to 20.58 pp.
- Yet the estimate generally moved closer to the final 12-block median as additional blocks accumulated. At 3 blocks, median distance from the final estimate was 20.95 pp for Gluon and 14.64 pp for Lithium; at 11 blocks it was 0.94 pp and 4.20 pp.

More blocks do not guarantee a narrower observed interval at every step. They expose run-to-run dispersion and make the estimate less dependent on a small early subset. More ticks reduce the influence of per-observation noise only when the workload and metric behave that way; 50k was not consistently better than 25k here.

## Recommended next-stage design

For these measured server workloads, use **25k ticks/run and 12 randomized blocks** as the default follow-up setting. Keep 10k as a lower-cost screening tier and 50k as a diagnostic tier for workloads that still show a strong duration effect. Do not substitute one long run for independent blocks: the block is the independent unit. Keep each workload separate and report CV, MAD, paired-effect SD/MAD, confidence intervals, work-equivalence failures, and worker timing.

## Scope and limitations

- These are synthetic dedicated-server workloads, not a full client-rendering test or the user's exact Voxy pack.
- The configurations are pinned as follows: Lithium 0.26.6; ServerCore 1.5.21; Alternate Current 1.9.0; Fast Noise 1.1.3+26.3 with ZConfig 1.0.0+26.x; FerriteCore 9.0.0; ModernFix-mVUS 5.27.20-build.2; Krypton 0.3.2; Clumps 26.3.2; combined suite of the listed server replacements; Gluon 3.0.1.
- ModernFix-mVUS is the specific tested build/fork in this matrix; do not assume its behavior equals a differently versioned ModernFix in another pack.
- These results describe variability within the campaign and do not establish general causal rankings across versions, workloads, or host types.
- Historical redstone measurements remain excluded due to a validator-message mismatch; a corrected redstone reliability rerun is tracked separately.
