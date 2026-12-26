# Minecraft Runtime Testing & Modpack Comparisons

A reproducible benchmark laboratory for Minecraft mod configurations.

The project is designed to compare related mod combinations on the **same physical worker**, using randomized, interleaved repetitions rather than running all repetitions of one configuration consecutively.

## Status

**Scaffolding / protocol design.** This repository does not yet contain a Minecraft launcher adapter or verified benchmark integration. The scheduler creates reproducible run plans; actual measurements must be supplied by a validated adapter before results can be treated as benchmarks.

## Design goals

- Compare configurations on the same worker and same test world.
- Randomize configuration order within repetition blocks.
- Avoid adjacent identical configurations across block boundaries when possible.
- Record seed, run order, configuration hashes, timestamps, host metadata and raw measurements.
- Keep client rendering, integrated-server simulation, dedicated-server and functional tests as distinct test classes.
- Preserve raw results; reports must never replace source measurements.
- Compare only meaningful combinations. Use test-domain tags to avoid a full Cartesian product of unrelated mods.

## Repository layout

- `configs/`: configuration and scenario definitions.
- `scripts/schedule.py`: deterministic randomized-block schedule generator.
- `scripts/run-schedule.py`: sequential adapter runner; fails closed if no adapter is configured.
- `.github/workflows/`: manual self-hosted benchmark entry point and lightweight validation.
- `results/`: generated locally or uploaded as workflow artifacts; do not commit raw run output by default.

## Quick start: generate a schedule

Requires Python 3.11+ and no third-party packages.

```bash
python scripts/schedule.py \
  --matrix configs/example-matrix.json \
  --repetitions 5 \
  --seed 20261226 \
  --output schedule.json
```

The same matrix, repetition count and seed produce the same order. Each block contains one run of every selected configuration.

## Benchmark adapter contract

The runner expects an adapter executable supplied with `--adapter`. It invokes the adapter once per scheduled run and passes these environment variables:

- `MCRT_RUN_ID`
- `MCRT_CONFIG_ID`
- `MCRT_SCENARIO_ID`
- `MCRT_REPETITION`
- `MCRT_BLOCK`
- `MCRT_SEED`
- `MCRT_OUTPUT_DIR`

The adapter must write one JSON file to:

`$MCRT_OUTPUT_DIR/$MCRT_RUN_ID.json`

Minimum result schema:

```json
{
  "run_id": "r0001",
  "config_id": "baseline",
  "scenario_id": "static-terrain",
  "metrics": {
    "average_fps": 120.0,
    "frame_time_p95_ms": 12.5,
    "average_mspt": 18.4
  }
}
```

Metrics that do not apply to a scenario should be omitted, not fabricated. The adapter should also record warmup duration, measurement duration, Minecraft/loader/Java versions, mod list and hashes, world identifier, video settings, host telemetry and validity flags.

## Experimental protocol

1. Pin Minecraft, loader, Java, mod files, configs, world snapshot and benchmark scenario.
2. Warm the host and game using the same procedure before measurement.
3. Run configurations serially on the same worker. Do not run competing benchmark jobs concurrently.
4. Use randomized blocks: every selected configuration appears once per block.
5. Use a fixed seed for reproducibility; use a different seed for a later independent campaign.
6. Record host telemetry throughout every run. Flag thermal throttling, background load, crashes, incomplete chunk loading and other invalidating events.
7. Preserve raw observations and report medians, spread and paired/block-level differences. Do not claim significance from a handful of repetitions.
8. Repeat the campaign if the host state or test conditions changed materially.

Interleaving reduces time-order confounding; it does not magically remove thermal effects. Cooldown should be scenario-specific and recorded. For sustained-load tests, measure thermal steady state rather than cooling between every run.

## Configuration comparison strategy

Avoid testing every possible mod combination. Define domains such as:

- rendering / frame-time
- chunk generation and loading
- lighting
- entity simulation / AI
- block entities / inventories
- redstone updates
- networking
- memory / garbage collection

Compare mods within a domain first. Test cross-domain combinations only when there is a plausible interaction or a useful real-world combined profile. Always retain a baseline and, where useful, single-mod runs before testing combinations.

## Safety and runner trust

The self-hosted runner should only execute trusted branches and manually approved benchmark jobs. Do not run arbitrary pull-request code on a personal machine. Keep the runner dedicated while a benchmark is active and avoid concurrent jobs on the same host.
