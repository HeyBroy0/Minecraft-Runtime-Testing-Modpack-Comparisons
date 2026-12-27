# Benchmark protocol and analysis notes

## Why randomized blocks?

A campaign with five configurations and five repetitions should run one observation of each configuration in every block, with a randomized order. This distributes each configuration across the duration of the campaign and reduces confounding from gradual clock, temperature and background-load changes.

The scheduler also attempts to avoid the same configuration appearing at the end of one block and the start of the next. The seed is stored with the plan so the exact order can be reproduced.

## Pairing and statistical treatment

The block is the natural comparison unit: compare candidate and baseline observations from the same block, then summarize the block-level differences. Report:
- per-run raw values;
- per-configuration median and median absolute deviation;
- paired candidate-minus-baseline differences by block;
- confidence intervals when there are enough independent blocks;
- invalid and missing runs.

Do not treat repeated samples within one Minecraft process as independent process-level repetitions. Prefer a fresh game process for each configuration-run when measuring startup-sensitive or client performance, while keeping world, cache and warmup policy controlled. For steady-state tests, explicitly define whether process restarts are part of the scenario.

## Worker controls

Capture, where available:
- CPU package temperature, effective clocks, utilization and power;
- GPU utilization, clock, temperature and shared-memory pressure;
- system memory and commit pressure;
- Minecraft heap, GC pauses and process CPU;
- OS power mode, AC/battery state and background process load.

Keep a benchmark campaign exclusive to one worker. Record all telemetry with timestamps so measurements can be aligned with each run. Flag thermal throttling and major background activity rather than silently deleting inconvenient observations.

## Test matrix discipline

Use a baseline plus single-mod additions to estimate main effects. Add pairwise combinations only where:
- the mods operate in the same subsystem;
- one mod changes the workload seen by another;
- a real modpack configuration uses both; or
- earlier results suggest an interaction.

Avoid a full power-set of all installed mods. It grows exponentially and spends most of the test budget on combinations with little explanatory value.

## Cross-domain interactions

Configurations marked `requires_explicit_interaction: true` are excluded by default. They may be included only with the scheduler's explicit `--include-interactions` flag. Use that flag only when the selected domains plausibly interact (shared subsystem, changed workload exposure, a real pack combination, or prior evidence). This is an opt-in to schedule the marked configuration, not a substitute for a stated hypothesis or correctness/work-equivalence checks. Standard GitHub campaign requests do not enable it implicitly.
