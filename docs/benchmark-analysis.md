# Automated benchmark diagnostics and false-discovery policy

This protocol governs the extra analysis emitted into every benchmark analysis artifact. It is deliberately conservative: descriptive summaries are always retained, while inferential tests are suppressed when the randomized-block sample is too small.

## Experimental unit and pre-registration

- The randomized block is the independent unit. Runs within a block are paired observations; ticks, profiler samples, JFR events, thread samples, and repeated measurements inside one run are not independent repetitions.
- Select one primary metric per workload before examining outcomes. Use a direct completed-work throughput counter where available. For chunk generation, prefer completed chunks/second; a region-file persistence proxy must be labelled as persistence, never generation throughput. If no defensible direct metric is available, the report says so and does not invent a substitute.
- At least eight complete randomized blocks are required before inferential trend, order, autocorrelation, or resource-association tests are reported. Any incomplete block missing one or more configuration arms is excluded from block-level inference and reported separately. Below eight, show descriptive statistics and slopes only.
- Randomized block order is reproducible from a recorded seed. The same worker runs all arms sequentially within a block.

## Diagnostic families

1. **Block-order drift and elapsed-time slope.** Center log-cost within each configuration to separate a campaign-wide host trend from a persistent mod/configuration offset. Report Kendall tau-b, a deterministic permutation p-value, Theil-Sen effect size, and a block-bootstrap 95% interval. Also report a descriptive slope per elapsed hour using timestamps; it is not counted as a second independent hypothesis test.
2. **Within-block position.** Calculate a Spearman association between run position and configuration-centered cost inside each block, then randomize position labels within blocks. Blocks—not individual observations—remain the repetition unit.
3. **Configuration-specific trends.** Test each configuration's monotonic block trend, then correct q-values across configurations within this family.
4. **Autocorrelation.** Report lag-1 through lag-3 autocorrelation and a Ljung-Box diagnostic on the ordered block-level series. The sample is the block sequence, never per-tick or per-thread observations.
5. **Host-resource change.** Summarize cpuset, CPU quota, CPU usage, throttling, CPU pressure, RSS, memory events, context switches, page faults, and peak thread count. With enough blocks, test monotonic resource changes across blocks.
6. **Resource/performance association.** Correlate block-aggregated resource values with block-aggregated, configuration-centered performance cost. This is exploratory and non-causal; it is not allowed to turn per-run telemetry into pseudo-replicated sample size.

## False-discovery control

Benjamini-Hochberg q-values are retained within each workload/family for diagnosis and are also corrected across the entire campaign within each named diagnostic family; the campaign-wide q-value is the headline multiplicity control. This controls the expected false-discovery proportion within the tested family under its assumptions, not across future runs, alternative metrics, changed test definitions, or unplanned subgroup searches. Treat q < 0.05 as a screening flag, not proof. Report effect size, interval, sample size, p, q, and test status together. Do not narrate isolated p-values when the corresponding q-value does not pass the predeclared threshold.

Permutation seeds are deterministic. Exact permutations are used for small block counts where practical; otherwise a fixed 9,999-permutation Monte Carlo test with a +1 correction is used. Bootstrap resampling is at the block level.

## Work-equivalence audit

The artifact reports, for every attempted observation, whether all declared work checks passed, failed, or were missing. It compares expected/actual signatures across configurations inside each block. Missing counters are unverified, not passing. A command acknowledgement (such as placing 24 observers or marking 25 chunks for force-load) does not prove that the intended simulation occurred repeatedly. Instrument direct counters for redstone pulses, AI decisions/path steps, random-tick state changes, generated chunk coordinates/status, and persistence completion before describing these physical operations as equivalent.

## Interpretation rules

- A temporal pattern shared by configurations can indicate runner/JIT/resource drift; it is not evidence that a particular mod changed over time.
- A configuration-specific trend can reflect a real interaction or a confounder; the report does not infer cause.
- Resource correlations may be mathematically coupled to MSPT/throughput or share the same block trend. Treat them as diagnostics, not causal attribution.
- More blocks can widen a confidence interval when they reveal true between-block variation. That is not by itself a broken benchmark.
- The cgroup quota and effective cpuset must be read during the benchmark interval. A requested pool size is not proof of CPU allocation.

## Implementation status

This analysis is automatically added to the generated JSON and Markdown analysis artifacts by `scripts/analyze.py` and `scripts/report.py`. Unit tests cover tied ranks, deterministic permutations, BH correction, work-check failures/missing checks, small-sample suppression, and primary-metric selection.

## Machine-readable report interface

The analyzer writes diagnostic results under `diagnostics.workloads[workload_id]` in `analysis.json`. Consumers should use the named fields for block-order drift, elapsed-time slope, within-block position, block autocorrelation, configuration trends, host-resource summaries/trends, exploratory resource/performance associations, work-equivalence, false-discovery families, and caveats. The Markdown report renders these same fields; keep the renderer and its regression tests aligned with the JSON schema when changing diagnostic output.
