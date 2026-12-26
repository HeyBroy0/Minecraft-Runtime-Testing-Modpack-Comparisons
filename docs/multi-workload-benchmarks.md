# Multi-workload benchmark protocol

## Workload selection

The schedule generator accepts either every workload or a comma-separated selection:

- `--workloads all`
- `--workloads tick-sprint,entity-ai`
- `--workloads redstone-clock,chunk-generation`

A manually dispatched GitHub Actions run exposes the same selector as the `workloads` input. The selector is case-insensitive for `all`; workload IDs are exact and validated against the selected campaign's generated matrix.

The current matrix contains four workloads:

| ID | Workload | Setup and measured interval |
|---|---|---|
| `tick-sprint` | Empty-world tick throughput | Stabilize daytime and mob spawning, then `/tick sprint 10000`. |
| `entity-ai` | Villager/entity AI load | Spawn 36 persistent villagers, spread them over a fixed radius, then measure 10,000 synthetic ticks. |
| `redstone-clock` | Redstone update/tick load | Place 12 independent pairs of opposing observers and let the clocks settle, then measure 10,000 synthetic ticks. |
| `chunk-generation` | Chunk load/generation | Force-load a 15×15 region (225 chunks) centered near the origin, then run the tick sprint while those chunks remain loaded. The forceload command is included in the measured command interval. |

Every run starts a new server process from a fresh copy of that configuration's same campaign world snapshot. Therefore villagers, observer clocks, and forced chunks from one observation cannot leak into the next observation.

## Randomized schedule

The scheduler randomizes configuration order independently for each workload within each block and randomizes workload order within each block. With three configurations, four workloads, and three blocks:

`3 configurations × 4 workloads × 3 blocks = 36 server runs per campaign`.

The analyzer pairs runs by both `scenario_id` (workload) and `block`. It never pools tick-sprint, entity, redstone, and chunk-generation results into one statistic.

The server runner continues to execute the 36 runs sequentially on one hosted runner. The two campaigns use separate hosted runners and can run concurrently with each other.

## Timing and timeout estimates

Each per-run record includes server startup time, workload setup time, benchmark-command measurement time, complete adapter elapsed time, and the outer scheduler's per-run wall time. The execution summary includes whole schedule-loop elapsed time and per-workload run-time distributions.

Before analysis, `scripts/runner-timing.py` records workflow elapsed time, the configured six-hour timeout, remaining time, mean and P90 per-server-run durations, and estimates how many additional complete blocks would fit. The estimate multiplies the observed per-run mean or P90 by configurations × selected workloads and adds a 10% safety margin. Treat this as planning guidance, not a guarantee.

## Scope boundary

These four workloads cover server tick throughput, entity AI, redstone block updates, and chunk generation. They do not measure real-client networking; that requires a separate, protocol-aware client harness and should not be represented by a server-only tick benchmark. They also do not test rendering/UI performance because this is a dedicated-server project.
