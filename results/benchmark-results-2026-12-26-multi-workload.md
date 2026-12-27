# Four-workload benchmark results — December 26, 2026

## Workload-correctness audit (post-hoc)

A subsequent inspection of the archived server logs found that the redstone setup did not succeed in these historical campaigns. Every redstone observation emitted 24 `That position is not loaded` messages, meaning none of the 24 observer blocks was placed. Those observations contain completed tick-sprint measurements but do not measure the intended redstone-clock workload; the redstone performance comparisons below are therefore not valid evidence and must be repeated after fixing chunk loading.

The entity-AI observations each logged 36 successful villager summons, but the final `/spreadplayers` command reported `No entity was found`. The villagers had already been summoned at fixed grid coordinates, so the intended population count was present; however, the spread command was ineffective and should not be credited as completed setup. The updated matrix drops the failing selector command and checks the 36 summon acknowledgements.

The chunk-generation logs confirmed that 225 chunks were marked for force loading. These historical artifacts predate persisted-region-chunk accounting, so the number of newly persisted terrain chunks cannot be reconstructed from the stored JSON; treat 225 as requested/force-loaded workload, not as an observed count of newly generated chunks. Tick-sprint completion was logged for each observation, but the old JSON schema did not store the newer explicit completion and work-check fields.

## Outcome and run integrity

Both comparisons completed successfully on separate GitHub-hosted runners. Each campaign had three configurations, four workloads, and three randomized blocks:

`3 configurations × 4 workloads × 3 blocks = 36 server runs per campaign`.

| Campaign | GitHub Actions run | Planned | Successful | Failed | Host CPU |
|---|---|---:|---:|---:|---|
| Baseline vs Lithium vs Gluon | [52021082895](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52021082895) | 36 | 36 | 0 | AMD EPYC 9V74 |
| Baseline vs server suite vs Gluon | [52021085575](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52021085575) | 36 | 36 | 0 | Intel Xeon Platinum 8573C |

Each workload has nine adapter-valid observations per campaign (three configurations × three blocks). The adapter's historical validity flag meant the sprint completion metric was captured; it did not verify workload setup. The post-hoc audit above shows that the redstone setup failed in all historical redstone observations, so those rows are not valid redstone-workload evidence.

The two Actions runners had different host CPU models. Therefore, **compare candidates only against their own campaign baseline**. Do not compare absolute MSPT, TPS, CPU, or RSS between the two campaigns.

## Workloads

1. **tick-sprint** — `/tick sprint 10000` on a clean generated server world.
2. **entity-ai** — 36 persistent villagers spawned at fixed grid coordinates, followed by a spread command that returned “No entity was found”; the population was present, but that selector command was ineffective.
3. **redstone-clock** — the 24 observer placements failed because their positions were not loaded; these were tick-sprint-only observations, not completed redstone workloads.
4. **chunk-generation** — force-load a 15×15 chunk square (225 chunks) around the origin, then perform the tick sprint while those chunks remain loaded. The forceload command is included in the measured command interval.

Each scheduled observation starts a fresh server process and copies its configuration pack/world snapshot. Setup from one run does not leak into the next. The schedule randomizes configuration order within each workload/block and workload order within each block.

## How to read the comparisons

The percentages below are paired per-block changes in derived MSPT. **Negative means lower MSPT (faster); positive means higher MSPT (slower).** The summary is the median of the three paired percentages, not a percentage calculated from separately pooled medians.

Derived MSPT is `1000 / integer ticks-per-second`. The original two-decimal MSPT text is retained for audit, but six displayed decimal places do not mean six-decimal instrument accuracy.

## Campaign 1 — baseline vs Lithium vs Gluon

The redstone row is omitted from interpretation because the circuit was not built; see the correctness audit above. Its prior numerical values are not redstone performance results.

| Workload | Lithium vs baseline | Gluon vs baseline | Gluon vs Lithium |
|---|---:|---:|---:|
| Tick-sprint | **-6.88%** | **-12.52%** | **-24.47%** |
| Entity AI | **-14.67%** | **+13.34%** | **+32.83%** |
| Redstone clock | n/a | n/a | n/a |
| Chunk generation | **-24.36%** | **-11.85%** | **+11.82%** |

### Per-block variation

| Workload | Lithium vs baseline, blocks 1 / 2 / 3 | Gluon vs baseline, blocks 1 / 2 / 3 |
|---|---|---|
| Tick-sprint | +23.63%, -19.00%, -6.88% | -6.62%, -39.55%, -12.52% |
| Entity AI | -14.67%, -20.99%, -5.10% | +13.34%, -30.15%, +70.06% |
| Redstone clock | n/a (invalid setup) | n/a (invalid setup) |
| Chunk generation | -24.36%, -26.55%, -20.51% | -11.85%, -17.87%, -11.71% |

**Interpretation:** Considering only the three workloads with confirmed setup (tick-sprint, entity AI, and chunk generation), Lithium had lower derived MSPT than its baseline by the paired median on all three, although tick-sprint varied by block. Gluon beat baseline on tick-sprint and chunk generation, but was slower on the entity-AI workload by the paired median. Directly against Lithium, Gluon was faster on tick-sprint, but slower on entity AI and chunk generation. The redstone figures are excluded because the observer circuit was not built. This remains preliminary, workload-specific evidence.

Entity AI is especially noisy: Gluon’s paired changes against baseline ranged from 30.15% faster to 70.06% slower. Three blocks are insufficient to settle that result.

## Campaign 2 — baseline vs server optimization suite vs Gluon

The redstone row is omitted from interpretation because the circuit was not built; see the correctness audit above. Its prior numerical values are not redstone performance results.

The suite arm contains the eight pinned primary server-side replacements (Lithium, ServerCore, Alternate Current, Fast Noise, FerriteCore, ModernFix-mVUS, Krypton, and Clumps), plus Fast Noise’s required ZConfig library. Rendering/UI-only replacements are excluded from a dedicated-server test. See [the scope and version notes](../docs/gluon-comparison-scope.md).

| Workload | Server suite vs baseline-suite | Gluon vs baseline-suite | Gluon vs server suite |
|---|---:|---:|---:|
| Tick-sprint | **-38.48%** | **-18.96%** | **+31.73%** |
| Entity AI | **-35.22%** | **-20.38%** | **+13.52%** |
| Redstone clock | n/a | n/a | n/a |
| Chunk generation | **-19.86%** | **-13.22%** | **+8.29%** |

### Per-block variation

| Workload | Server suite vs baseline-suite, blocks 1 / 2 / 3 | Gluon vs baseline-suite, blocks 1 / 2 / 3 |
|---|---|---|
| Tick-sprint | -62.47%, -38.48%, -15.71% | -48.70%, -18.96%, -5.65% |
| Entity AI | -37.66%, +1.79%, -35.22% | -29.23%, +13.65%, -20.38% |
| Redstone clock | n/a (invalid setup) | n/a (invalid setup) |
| Chunk generation | -19.86%, -15.75%, -28.97% | -13.22%, -9.89%, -19.22% |

**Interpretation:** Considering only the three workloads with confirmed setup (tick-sprint, entity AI, and chunk generation), the server optimization suite had lower derived MSPT than its baseline and Gluon by the median of paired blocks. The direct gap was largest on tick-sprint (31.73% higher derived MSPT for Gluon than for the suite); the suite was also ahead on entity AI and chunk generation. The redstone comparison is excluded because none of the observer blocks was placed. Three blocks per workload are preliminary; keep this as an initial result rather than a final ranking.

The suite campaign’s tick-sprint baseline was notably unstable: block 1 had 16,813 TPS, compared with 29,109 and about 31,160 TPS in the later blocks. That helps explain the large block-to-block spread in baseline-relative comparisons.

## Median derived MSPT by configuration

Values below are per-configuration medians across three observations, shown for descriptive context. Paired percentages above are the better basis for comparisons because configurations are paired within each block.

### Campaign 1

| Workload | Baseline | Lithium | Gluon |
|---|---:|---:|---:|
| Tick-sprint | 0.033187 ms | 0.030974 ms | 0.023396 ms |
| Entity AI | 0.020771 ms | 0.017725 ms | 0.023543 ms |
| Redstone clock | n/a | n/a | n/a |
| Chunk generation | 0.861326 ms | 0.651466 ms | 0.729395 ms |

### Campaign 2

| Workload | Baseline-suite | Server suite | Gluon |
|---|---:|---:|---:|
| Tick-sprint | 0.034354 ms | 0.022320 ms | 0.030278 ms |
| Entity AI | 0.032156 ms | 0.022680 ms | 0.025685 ms |
| Redstone clock | n/a | n/a | n/a |
| Chunk generation | 0.964320 ms | 0.772798 ms | 0.836820 ms |

## Runner time and timeout headroom

The workflow records three different durations:

- **Execution-loop time** — the time to run all 36 server observations sequentially.
- **Runner timing capture** — measured from the first workflow clock step through the timing report, before artifact upload and cleanup.
- **GitHub Actions wall time** — from the Actions run start timestamp to job completion, including setup and post-run cleanup.

| Timing | Baseline/Lithium/Gluon | Baseline/suite/Gluon |
|---|---:|---:|
| Execution-loop time | **618.1 s** (10m 18s) | **699.6 s** (11m 40s) |
| Runner time at timing capture | **644.8 s** (10m 45s) | **727.3 s** (12m 07s) |
| Full Actions wall time | **652 s** (10m 52s) | **739 s** (12m 19s) |
| Mean per-server-run wall time | 17.17 s | 19.43 s |
| P90 per-server-run wall time | 29.04 s | 33.42 s |
| Slowest workload (mean per run) | Chunk generation: 28.82 s | Chunk generation: 33.32 s |

### Estimated additional blocks before the six-hour timeout

Each additional full block needs 12 server runs (3 configurations × 4 workloads). The timing estimator applies a 10% safety margin to the observed mean or P90 per-run time and divides the time remaining at capture by that estimated block duration.

| Estimate | Baseline/Lithium/Gluon | Baseline/suite/Gluon |
|---|---:|---:|
| Time remaining at timing capture | 5h 49m 15s | 5h 47m 53s |
| Estimated seconds per full block, mean-based + 10% | 226.6 s | 256.5 s |
| Estimated additional blocks, mean-based | **92** | **81** |
| Estimated seconds per full block, P90-based + 10% | 383.3 s | 441.1 s |
| Estimated additional blocks, P90-based | **54** | **47** |
| Estimated total blocks including the 3 already run, P90-based | **57** | **50** |

For planning, use the lower, P90-based estimate: roughly **47 additional full blocks** on the slower suite runner, or 54 on the Lithium runner, if future workloads resemble this batch. The mean-based estimate is more optimistic. These are not guarantees: future chunk-generation jobs, runner contention, startup failures, or a different workload mix can alter the distribution. The estimate also uses measured server-run durations and a 10% margin; a new Actions run incurs fixed setup/build overhead again.

## Resource measurements

The raw JSON contains per-run server startup, workload setup, benchmark-command time, child-process CPU time, and peak resident memory. Child CPU time spans the whole Minecraft server process (startup through stop), not only the benchmark command. Per-workload CPU/RSS paired comparisons are available in each run’s `results/analysis.json`.

## Limitations and next steps

- Each workload has only three randomized blocks. Increase to 10–20+ blocks before drawing firm conclusions, especially for entity AI and the tick-sprint baseline outlier.
- MSPT is derived from the integer TPS field; additional decimal places are useful for calculation and display but do not add timer resolution.
- The workloads isolate four dedicated-server domains. They do not cover real-client networking, player interaction, rendering/UI performance, or every Gluon subsystem. Real-client networking needs a separate protocol-aware client harness.
- The two campaigns ran on different CPU models. Their absolute times are not directly comparable; only within-campaign paired comparisons are appropriate.
- The existing parent/legal-guardian EULA approval gate remained enabled and was passed for both Actions runs.

## Raw runs and artifacts

- [Baseline vs Lithium vs Gluon — 36 runs](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52021082895) · [artifact](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52021082895/artifacts/17940449935)
- [Baseline vs server suite vs Gluon — 36 runs](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52021085575) · [artifact](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52021085575/artifacts/17940458777)

Each artifact includes the randomized schedule, host information, 36 raw JSON observations, per-run server logs, execution summary, runner-timing report, and workload-separated analysis.
