# Minecraft Runtime Testing & Modpack Comparisons

A reproducible benchmark laboratory for Minecraft mod configurations.

The project is designed to compare related mod combinations on the **same physical worker**, using randomized, interleaved repetitions rather than running all repetitions of one configuration consecutively.

## Status

**GitHub Actions harness implemented; first real campaign pending.** The repository includes a sequential dedicated-server workflow, archive-based Fabric server adapter, randomized schedules, host metadata, paired analysis, and automated tests. The checked-in server matrix still contains placeholder archives, so no real Minecraft benchmark has been completed. See [GitHub-only readiness](docs/github-only-readiness.md) before dispatching a campaign.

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

## GitHub-only readiness

The workflow and its Python harness are validated with automated tests and a synthetic console server. A real benchmark requires trusted baseline/candidate server archives and checksums; the default matrix is intentionally a template. See [the GitHub-only readiness guide](docs/github-only-readiness.md) for the remaining setup and prebuilt-tool evaluation.

## Dedicated-server workflow (GitHub-hosted)

The manual workflow `.github/workflows/benchmark-server.yml` runs **all selected configurations sequentially in one Ubuntu 24.04 job**. It does not fan configurations out into separate jobs. One job is one experimental session; later workflow runs may receive different runner hardware.

The server adapter is archive-based rather than guessing mod versions or downloading unpinned mods. Each configuration in the matrix must provide a complete dedicated-server ZIP or tar archive, including its Fabric server, mods, configs, and a clean pre-generated world snapshot. Pin the archive with its SHA-256. The archive must be trusted: the workflow executes its declared startup command on an ephemeral GitHub-hosted runner.

A minimal configuration has this shape:

```json
{
  "id": "baseline",
  "domains": ["server-tick"],
  "server_pack": {
    "url": "https://your-release-host/server-baseline.zip",
    "sha256": "64-character-hex-sha256",
    "server_root": ".",
    "start_command": ["bash", "start.sh"],
    "ready_regex": "Done \\(",
    "startup_timeout_seconds": 300
  }
}
```

Each scenario defines setup commands, a benchmark command, and regexes with a capture group (prefer a named `value` group):

```json
{
  "id": "tick-sprint",
  "domain": "server-tick",
  "setup_commands": [],
  "setup_wait_seconds": 5,
  "benchmark_command": "/tick sprint 10000",
  "measurement_timeout_seconds": 1800,
  "metric_patterns": {
    "average_mspt": "Average time: (?P<value>[0-9.]+) ms per tick"
  }
}
```

Regexes must be checked against the actual server log for the exact Minecraft version and server distribution. This is an adapter interface, not a claim that every Minecraft version emits identical text. A scenario is only scientifically useful when its world snapshot and setup commands create a controlled workload. An empty-world tick sprint is a smoke test, not a substitute for entity, block-entity, redstone, chunk-generation, or networking workloads.

For each run the adapter verifies the downloaded archive against its SHA-256, extracts a fresh copy so world mutations do not carry into the next repetition, starts one server process, waits for readiness, executes setup and benchmark commands, and saves the server log plus a JSON result.

The workflow stores raw observations, server logs, host fingerprint, schedule, and analysis as a 90-day Actions artifact. Configure a matrix file in the repository and select it in the manual workflow. Do not put credentials in matrix files or archive URLs; use public release assets or a separately designed authenticated download mechanism.
