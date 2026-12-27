# Benchmark results — 2026-12-26

## Run status

Both three-arm campaigns completed successfully on separate GitHub-hosted runners. Each used three randomized blocks, one new server process per configuration per block, and the `tick-sprint` scenario (`/tick sprint 10000`).

| Campaign | Actions run | Attempts | Valid | Invalid | Host CPU |
|---|---|---:|---:|---:|---|
| Baseline vs Lithium vs Gluon | [52017690611](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52017690611) | 9 | 9 | 0 | AMD EPYC 7763 |
| Baseline vs server suite vs Gluon | [52017694546](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52017694546) | 9 | 9 | 0 | Intel Xeon 6975P-C |

Each runner reported 4 logical CPUs and Java 25. Do not compare absolute MSPT, CPU, or memory values between campaigns: the campaigns were run on different host CPU models. The valid comparisons are the randomized within-campaign block pairs.

## Measurement changes

- Capture the integer ticks-per-second field directly from the `/tick sprint` completion line.
- Derive `average_mspt` as `1000 / ticks_per_second`, retaining Minecraft's two-decimal MSPT text separately as `server_reported_mspt_rounded`.
- Record server startup seconds, benchmark-command measurement duration, child-process CPU seconds over the server process lifetime, and peak server-process RSS.
- Preserve the raw per-run JSON. The Markdown report displays numeric fields to six decimal places and includes median, mean, sample standard deviation, MAD, min/max, and per-block paired deltas.

Six displayed decimals are not six-decimal instrument accuracy. The source TPS value is an integer; derived MSPT is higher-resolution arithmetic on that integer, not a new high-resolution timer.

## Campaign 1 — baseline vs Lithium vs Gluon

The per-block results are relative MSPT change, where a negative value means the candidate's derived MSPT was lower (better) than its comparator.

| Comparison | Block 1 | Block 2 | Block 3 | Median paired change |
|---|---:|---:|---:|---:|
| Lithium vs baseline | -0.528% | +0.954% | -7.942% | **-0.528%** |
| Gluon vs baseline | -17.166% | -34.011% | -38.412% | **-34.011%** |
| Gluon vs Lithium | -16.726% | -34.635% | -33.099% | **-33.099%** |

Per-configuration median derived MSPT (n=3): baseline **0.043725 ms**, Lithium **0.042033 ms**, Gluon **0.027475 ms**.

Interpretation: in this tick-sprint workload, Lithium was effectively close to baseline: its paired median improvement was only about 0.53%, with one block slower and two faster. Gluon had lower derived MSPT than baseline in all three blocks and was about 33.1% lower than Lithium by the median of the three paired percentage changes. This is a strong signal for this particular microbenchmark, not proof that all Gluon features improve all real workloads.

Resource context (median paired percentage change vs baseline): Lithium used about **6.82% more child CPU time** and **1.41% more peak RSS**; Gluon used about **2.07% more child CPU time** and **1.35% more peak RSS**. CPU seconds cover the full Minecraft child-process lifetime (startup through stop), not only the brief sprint command.

### Consistency with the earlier smoke test

The earlier six-run smoke test recorded 31,845 TPS for its baseline and 25,926 TPS for Lithium, which implied about 22.83% higher derived MSPT for Lithium. The later randomized three-arm campaign did **not** reproduce that slowdown: its median paired Lithium change was -0.528%, and its three blocks ranged from -0.528% to +0.954% to -7.942%. Treat the initial smoke-test result as an unstable preliminary observation, not as the conclusion. The later campaign also pins Fabric API as a common dependency in every arm to satisfy Gluon's declared dependency, so the test baseline is not assumed to be identical to the earlier build.

## Campaign 2 — baseline vs server suite vs Gluon

| Comparison | Block 1 | Block 2 | Block 3 | Median paired change |
|---|---:|---:|---:|---:|
| Server suite vs baseline-suite | -0.487% | -19.115% | -37.043% | **-19.115%** |
| Gluon vs baseline-suite | -5.380% | +0.657% | -35.884% | **-5.380%** |
| Server suite vs Gluon | +5.171% | -19.642% | -1.807% | **-1.807%** |

Per-configuration median derived MSPT (n=3): baseline-suite **0.017498 ms**, server suite **0.014154 ms**, Gluon **0.016534 ms**.

Interpretation: the combined server-side suite had lower derived MSPT than Gluon in two of three paired blocks, with a median paired advantage of about 1.81%. That is a small gap relative to the spread across the three blocks; this run does not establish that the suite is generally faster than Gluon. Relative to its own baseline, the suite's median paired improvement was 19.11%, while Gluon's was 5.38%.

The suite campaign's baseline TPS was **57,228**, **57,148**, and **45,267** across its three blocks. The third baseline block is a substantial outlier. It materially affects the suite/Gluon-vs-baseline comparisons and is a reason not to overinterpret the 3-block summary.

Resource context (median paired percentage change vs baseline-suite): the suite used about **7.58% more child CPU time** and **6.90% more peak RSS**; Gluon used about **7.12% more child CPU time** and **6.72% more peak RSS**. CPU seconds cover the full server process lifetime, not only the sprint command.

## What these results do and do not show

The current scenario is an isolated tick-sprint microbenchmark on a generated server world. It is useful for comparing aggregate tick throughput under this specific test command. It does not exercise connected-client networking, populated-world entity/villager AI, redstone-heavy contraptions, sustained chunk generation, or memory-pressure workloads. It therefore cannot establish the overall value of every Gluon subsystem.

The server suite is the pinned dedicated-server subset, not every component listed by Gluon. The eight primary optimization replacements are Lithium, ServerCore, Alternate Current, Fast Noise, FerriteCore, ModernFix-mVUS, Krypton, and Clumps. ZConfig is included as Fast Noise's required helper dependency, not counted as a ninth optimization. Rendering/UI-only items are outside the scope of a dedicated-server benchmark; the documented version substitutions and other unavailable 26.3 standalone equivalents are listed in [gluon-comparison-scope.md](../docs/gluon-comparison-scope.md).

Fabric API 0.169.4+26.3 is installed in every arm because Gluon declares it as a required dependency. The controls are therefore matched against a common Fabric API baseline, rather than making Gluon carry an extra library that the controls lack.

## Recommended next test

Increase the number of randomized blocks substantially (at least 10, preferably 20+) and run multiple independent seeds. Add dedicated scenarios for entity/villager load, redstone, chunk generation, memory pressure, and real-client networking before drawing a broad conclusion about server optimization. Keep a baseline observation in every block and report raw per-block data, not only a global percentage.
