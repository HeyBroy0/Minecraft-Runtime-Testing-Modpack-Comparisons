# Minecraft Runtime Testing & Modpack Comparisons

A reproducible benchmark laboratory for Minecraft mod configurations.

The project is designed to compare related mod combinations on the **same physical worker**, using randomized, interleaved repetitions rather than running all repetitions of one configuration consecutively.

## Status

**GitHub-hosted Fabric 26.3 benchmark harness implemented and exercised.** Four three-arm campaigns completed (two 9-run tick-sprint campaigns and two 36-run multi-workload campaigns). A later audit found that historical redstone setup failed because the observer area was not loaded; those rows are not valid redstone evidence and are marked accordingly in the results report. The current harness adds setup acknowledgements, expected work-count assertions, process-tree telemetry, per-run work-equivalence reports, and an authenticated GitHub CLI helper for the guarded reliability study. The 108-run reliability study remains pending.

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
- `.github/workflows/`: manual archive-based benchmark, automated Fabric pack build-and-benchmark, and validation.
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

## Gluon comparison campaigns
Completed four-workload (36-run per campaign) results and runner timeout estimates are documented in [benchmark-results-2026-12-26-multi-workload.md](docs/benchmark-results-2026-12-26-multi-workload.md), with links to both raw Actions artifacts.

Completed three-block results from both December 26 runs are summarized in [benchmark-results-2026-12-26.md](docs/benchmark-results-2026-12-26.md), with links to their raw GitHub Actions artifacts.


The working branch `codex/gluon-precision-suite` defines two independent randomized-block campaigns. Both default to three blocks and three configurations per block (nine server processes each), with separate GitHub-hosted runners so they can execute concurrently:

- `lithium-vs-gluon`: shared-dependency baseline, Lithium, and Gluon.
- `suite-vs-gluon`: an independently built baseline, the pinned server-side replacement suite, and Gluon.

The dedicated-server suite is limited to server-side replacements with a pinned Fabric 26.3 release. Rendering/UI replacements are excluded; Noisium is represented by the current Fast Noise 26.3 alternative (with its required ZConfig library); ModernFix is represented by the 26.3-compatible ModernFix-mVUS fork. See [Gluon comparison scope](docs/gluon-comparison-scope.md) for the included mods, exclusions, pins, and interpretation limits.

The baseline in both campaigns has the pinned Fabric API as a common dependency because Gluon requires it. Each campaign creates a separate seeded world. The benchmark arms are randomized within three blocks and execute sequentially on their own runner; the two campaigns can overlap on two different hosted runners.

The matrix now includes four selectable server workloads: tick-sprint, villager/entity AI, observer-clock redstone, and forced chunk generation. Select `all` or a comma-separated workload list; see [multi-workload benchmark protocol](docs/multi-workload-benchmarks.md). The batch deliberately excludes real-client networking until a protocol-aware client harness exists.

## Run a corrected workload campaign

Install [GitHub CLI](https://cli.github.com/), authenticate with `gh auth login` using an account with Actions write access, and from a clone of this repository run:

```bash
python scripts/dispatch-benchmark.py \
  --campaign lithium-vs-gluon \
  --workloads redstone-clock \
  --repetitions 6 \
  --seed 20261229 \
  --world-seed 20261229
```

This defaults to a six-block corrected redstone retest. The launcher dispatches the approved workflow, watches it, downloads artifacts (including failure diagnostics), and prints the report paths. For all workloads, pass `--workloads all`; for a subset, use comma-separated IDs. The repository's guardian EULA approval gate remains mandatory and is not changed by this tool.

## Run and audit the reliability study

From a local machine with GitHub CLI installed and authenticated for this repository, run:

```bash
python scripts/dispatch-reliability-study.py \
  --campaign lithium-vs-gluon \
  --scenario tick-sprint \
  --tick-counts 10000,25000,50000 \
  --repetitions 12 \
  --seed 20261228 \
  --world-seed 20261228
```

The helper dispatches `.github/workflows/reliability-study.yml`, watches the run, downloads its artifacts, and prints paths to the generated reliability and work-equivalence reports. JFR is disabled for primary measurements. The workflow's parent/legal-guardian EULA approval gate remains mandatory; the helper cannot set or bypass it.

Campaigns also produce `work-equivalence.md` / `work-equivalence.json`. These reports check that the requested synthetic ticks completed, all planned villagers were summoned, all planned observers were placed, and the expected chunk set was force-loaded. Newly persisted terrain chunks are reported separately as an output proxy, not a direct generation-event counter.

## Measurement depth and reliability study

The server adapter now records benchmark-interval CPU, memory, I/O, page-fault, context-switch, and thread telemetry, plus synthetic ticks per wall-second and CPU-second. Optional Java Flight Recorder files are available for separate diagnostic runs. The manual [tick-count vs block-count reliability study](.github/workflows/reliability-study.yml) varies sprint length and randomized block count independently; see the [measurement and reliability protocol](docs/multi-workload-benchmarks.md).

## GitHub-only readiness

The workflow and its Python harness are validated with automated tests and a synthetic console server. A real benchmark requires trusted baseline/candidate server archives and checksums; the default matrix is intentionally a template. See [the GitHub-only readiness guide](docs/github-only-readiness.md) for the remaining setup and prebuilt-tool evaluation.

## Automated Fabric build-and-benchmark

The recommended first campaign is the manual workflow `.github/workflows/build-and-benchmark-server.yml`. It downloads the pinned official Fabric server launcher and pinned Lithium release, creates one baseline server, boots it once to generate a seeded world, then clones that exact server/world into the candidate and adds only Lithium. Both configurations are then run sequentially through the existing randomized-block scheduler on the same GitHub-hosted runner.

The build pins Minecraft 26.3, Fabric Loader 0.20.1, Fabric Installer 2.0.1, and Lithium 0.26.6 for Fabric. The builder verifies Fabric metadata, checks Lithium's declared server compatibility, and verifies the mod JAR against Modrinth's SHA-512.

**Parent/legal-guardian approval is required.** Before any benchmark, a parent or legal guardian must review the [Minecraft EULA](https://www.minecraft.net/en-us/eula) and authorize acceptance on the minor's behalf. The guardian sets the repository Actions variable `MCRT_GUARDIAN_EULA_APPROVED` to the exact value `true` once. The workflow checks this standing approval before checkout or downloads; it is not asked on every run. The guardian can revoke it by deleting the variable or changing it to `false`.

**One-page instructions:** [Parent / Guardian Approval](docs/parent-guardian-approval.md). It includes the review checklist, exact GitHub Settings steps, how to run the workflow after merge, and how to revoke approval.

The server packs remain as local directories on the temporary runner. The workflow does not upload or publish Minecraft server files or modded server packs; only run results, logs, schedule, and build metadata/checksums are uploaded. The initial `tick-sprint` scenario is a smoke test, not a substitute for entity, villager, hopper/redstone, chunk, or networking workloads.

After PR #1 is merged into the default branch, open **Actions → Build and benchmark Fabric server packs**, then select the scenario, repetitions, schedule seed, and world seed. GitHub only exposes the manual workflow-dispatch control when the workflow file is on the default branch. Start with the default three randomized blocks and inspect the uploaded logs and raw observations before making performance claims.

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

## AI-accessible workflow dispatch

The multi-workload and reliability-study workflows support a repository-commit request path for AI integrations that can create branches and files but do not expose GitHub's `workflow_dispatch` API. Read [AI-accessible GitHub Actions workflows](docs/ai-workflow-access.md) before creating a dispatch request. A fresh `ai-dispatch/**` branch plus the single validated request file starts a real benchmark workflow; it is not a dry run. Both routes retain the standing guardian-approval gate.
