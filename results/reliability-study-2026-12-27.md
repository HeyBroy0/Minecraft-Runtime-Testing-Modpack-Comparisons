# Reliability study — 2026-12-27

**Purpose:** estimate repeatability/precision as sprint length and independent paired-block count change. This is not an accuracy study or a general mod ranking.

- **GitHub Actions run:** [52058007471](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52058007471) — completed successfully.
- **Artifact:** [raw observations, logs, reports, schedule, and build metadata](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52058007471/artifacts/17956586017) (retained until 2027-03-27).
- **Campaign:** baseline, Gluon, Lithium; 10,000 / 25,000 / 50,000 synthetic ticks per sprint; 12 randomized paired blocks per tick length; seed 20261228.
- **Runner:** AMD EPYC 7763, 4 logical CPUs, Linux, Temurin Java 25.0.5.

## Run integrity

| Measure | Result |
|---|---:|
| Planned / successful / failed observations | 108 / 108 / 0 |
| Workloads | 3 sprint lengths × 36 runs |
| Configurations per block | 3 |
| Randomized blocks per sprint length | 12 |
| Work-equivalence audit | 108 passed / 0 failed / 0 unverified |
| Sequential execution-loop time | 1,666.7 s (27m 47s) |
| Full workflow clock at report capture | 1,695.7 s (28m 16s) |
| Mean / P90 server-run duration | 15.43 s / 16.20 s |

The artifact includes 108 raw JSON observations and server logs, the schedule, host fingerprint, build manifest, runner timing, reliability analysis, and work-equivalence report. The audit confirmed equal work signatures across the three configurations for every block. The report's setup counters are workload-exposure checks, not direct counts of AI decisions or redstone updates.

## Fixed paired-block count: change sprint length

All rows use 12 paired blocks; only sprint length changes. Median change is paired derived-MSPT change versus baseline (negative means lower derived MSPT). SD/MAD and interval width are percentage points (pp).

| Ticks/run | Candidate | Median change | Paired SD | Paired MAD | Bootstrap 95% CI width |
|---:|---|---:|---:|---:|---:|
| 10,000 | Gluon | -18.21% | 55.59 pp | 21.23 pp | 43.69 pp |
| 25,000 | Gluon | -10.26% | 27.12 pp | 12.43 pp | 25.94 pp |
| 50,000 | Gluon | -3.34% | 16.26 pp | 8.27 pp | 18.57 pp |
| 10,000 | Lithium | -8.41% | 20.58 pp | 13.97 pp | 28.89 pp |
| 25,000 | Lithium | -7.62% | 28.78 pp | 4.30 pp | 9.14 pp |
| 50,000 | Lithium | -11.59% | 17.28 pp | 8.95 pp | 19.94 pp |

Longer sprints reduced Gluon's paired-effect SD and MAD across these three settings. Lithium's SD was lower at 50k than at 10k, but higher at 25k; its bootstrap interval was narrowest at 25k, not 50k. Larger workloads therefore did not produce a uniform precision improvement across candidates.

## Fixed sprint length: change paired-block count

At 10,000 ticks/run, the full report evaluates prefixes from 2 through 12 paired blocks. The final 12-block estimates were:

| Candidate | Median paired change | Paired SD | Paired MAD | Bootstrap 95% CI width |
|---|---:|---:|---:|---:|
| Gluon | -18.21% | 55.59 pp | 21.23 pp | 43.69 pp |
| Lithium | -8.41% | 20.58 pp | 13.97 pp | 28.89 pp |

The bootstrap interval widths did not contract monotonically as blocks were added. At 3 blocks, widths were 27.99 pp (Gluon) and 25.13 pp (Lithium); at 12 they were 43.69 pp and 28.89 pp. More independent blocks remain valuable for detecting variability, but this one sample does not demonstrate a smooth reduction in interval width.

## Interpretation and limitations

- The block—not the ticks within a sprint—is the independent repetition unit.
- Bootstrap intervals are approximate with small samples; intervals are omitted below three paired blocks.
- Sprint length also changes measurement duration and can change GC/thermal state. It is not a pure timing-noise control.
- Lower paired-effect spread means better repeatability in this sample, not greater accuracy against an unknown true value.
- The median effect changes are workload- and campaign-specific. Do not turn them into a general ranking of Gluon and Lithium.
- The experiment covers tick-sprint only; it does not retest the historical redstone workload.

The complete generated analysis, including every block-count prefix, all metric fields, and machine-readable JSON, is preserved in the linked Actions artifact.
